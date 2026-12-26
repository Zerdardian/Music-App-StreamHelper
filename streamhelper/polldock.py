"""The Polls & predictions dock inside OBS (the OBS overlay's /dock/polls, in OBS's Docks › Custom Browser Docks): the tool Polls in short.

The page asks the player's remote control (as the Stream Deck does) and the player hands these over (see plugin.remote_read and
remote_act, with dock=polls):
  read(params)     about once a second: for "poll" and "prediction" each, the saved ones, the one that runs or ran last (now), whether
                   it shows in OBS (show) and whether it can be started (can; why not: why). v: the version the dock has; the same:
                   only {"same": True}.
  act(params)      do=start (kind, title, answers: one on each line, seconds, save: 1 keeps it too), saved (id), again (kind: the last
                   one once more), save (as start, without starting), end (kind, how: stop or gone for a poll; close, won with
                   winner: the id of an answer, or back for a prediction), show (kind, on), allow (Twitch has to allow it).
"""

import json
import time
import zlib

from .polls import FINAL, WHY, long, percent, problem, total

KINDS = ("poll", "prediction")
TAKES = {"poll": [30, 60, 120, 180, 300, 600], "prediction": [60, 120, 300, 600, 900, 1800]}
AGAIN = {"poll": 60, "prediction": 120}         # seconds, when the last one isn't saved
TOLD_FOR = 6                    # seconds that what happened stays in the dock


class PollsDock:
    def __init__(self, plugin):
        self.plugin, self.polls = plugin, plugin.polls
        self._told = ("", 0.0)

    def _tell(self, text):
        self._told = (text or "", time.time())

    def _done(self, happened=""):
        return lambda why: self._tell(why or happened)

    @staticmethod
    def _view(one):
        if one is None:
            return None
        answers = [{"id": answer["id"], "title": answer["title"], "votes": answer["votes"], "viewers": answer["viewers"],
                    "percent": percent(one, answer), "top": list(answer["top"][0]) if answer["top"] else None} for answer in one["answers"]]
        return {"id": one["id"], "title": one["title"], "state": one["state"], "ends": one["ends"], "over": one["state"] in FINAL,
                "left": max(0, round(one["ends"] - time.time())), "total": total(one), "wins": list(one["wins"]), "answers": answers}

    def _why(self, kind):
        polls = self.polls
        if polls.channel is None:
            return WHY["off"]
        if not polls.can(kind):
            return WHY["permission"]
        return ""

    def read(self, params):
        polls, found = self.polls, {}
        for kind in KINDS:
            found[kind] = {"saved": [{"id": one["id"], "title": one["title"], "answers": len(one["answers"]), "seconds": one["seconds"],
                                      "takes": long(one["seconds"])} for one in polls.of(kind)],
                           "now": self._view(polls.now[kind]), "show": bool(polls.rule("show_" + kind)),
                           "starting": kind in polls.starting, "why": self._why(kind),
                           "takes": [[seconds, long(seconds)] for seconds in TAKES[kind]]}
        told, at = self._told
        found["told"] = told if time.time() - at < TOLD_FOR else ""
        found["allow"] = polls.channel is not None and any(not polls.can(kind) for kind in KINDS)
        steady = {**found, **{kind: {**found[kind], "now": found[kind]["now"] and {**found[kind]["now"], "left": 0}} for kind in KINDS}}
        version = f"{zlib.crc32(json.dumps(steady, sort_keys=True).encode()):08x}"
        if params.get("v") == version:
            return {"same": True, "v": version}
        return {**found, "v": version}

    def act(self, params):
        polls, do = self.polls, params.get("do") or ""
        kind = params.get("kind") or ""
        if do in ("start", "save", "again", "end", "show") and kind not in KINDS:
            return {"ok": False, "error": "poll or prediction?"}
        if do in ("start", "save"):
            title = " ".join(str(params.get("title") or "").split())
            answers = [text for text in (" ".join(line.split()) for line in str(params.get("answers") or "").split("\n")) if text]
            try:
                seconds = int(params.get("seconds") or AGAIN[kind])
            except ValueError:
                return {"ok": False, "error": "how long?"}
            why = problem(kind, title, answers)
            if why:
                return {"ok": False, "error": why}
            if do == "save" or str(params.get("save")) in ("1", "true"):
                polls.save(kind, title, answers, seconds)
            if do == "save":
                self._tell("Saved for later.")
                return {"ok": True}
            polls.start(kind, title, answers, seconds, 0, self._done())
            return {"ok": True}
        if do == "saved":
            one = next((one for one in polls.saved if one["id"] == params.get("id")), None)
            if one is None:
                return {"ok": False, "error": "That one isn't saved any more."}
            polls.start_saved(one, self._done())
            return {"ok": True}
        if do == "again":
            last = polls.now[kind]
            if last is None:
                return {"ok": False, "error": f"There was no {kind} yet."}
            same = next((one for one in polls.of(kind) if one["title"].casefold() == last["title"].casefold()), None)
            if same is not None:
                polls.start_saved(same, self._done())
            else:
                polls.start(kind, last["title"], [answer["title"] for answer in last["answers"]], AGAIN[kind], 0, self._done())
            return {"ok": True}
        if do == "end":
            how = params.get("how") or ""
            if how not in (("stop", "gone") if kind == "poll" else ("close", "won", "back")):
                return {"ok": False, "error": "how does it end?"}
            winner = str(params.get("winner") or "")
            now = polls.running(kind)
            if how == "won" and (now is None or winner not in [answer["id"] for answer in now["answers"]]):
                return {"ok": False, "error": "Which answer won?"}
            polls.end(kind, how, winner, self._done())
            return {"ok": True}
        if do == "show":
            polls.change_rule("show_" + kind, str(params.get("on")) in ("1", "true"))
            return {"ok": True}
        if do == "allow":
            twitch = self.plugin.twitch
            if twitch is None or not hasattr(twitch, "ask_permission"):
                return {"ok": False, "error": WHY["off"]}
            twitch.ask_permission()
            self._tell("Allow it in the browser that opened.")
            return {"ok": True}
        return {"ok": False, "error": "unknown button"}
