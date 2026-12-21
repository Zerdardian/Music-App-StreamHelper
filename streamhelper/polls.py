"""Polls and predictions of Twitch: the tool Polls (polltool.py), !poll, !endpoll and !predict (see ours.py for their texts), the actions poll_start and
predict_start, what's said in chat about them, and their source in OBS (the plugin OBS overlay draws it). One that somebody starts or ends on Twitch itself
is found too, also when it was busy before the player was open. What one looks like is in the Twitch plugin's polls.py.

In the settings: "polls", the saved ones ({"id", "kind", "title", "answers": [texts], "seconds", "points": for an extra vote, 0: none}), "poll_rules" (what's
different from RULES), and "poll_items": {kind: an item (see actions.py)} with what else happens once it's known how it ended.
"""

import time
import uuid

from .actions import Run, new_item
from .words import fill

SCOPE = {"poll": "channel:manage:polls", "prediction": "channel:manage:predictions"}        # (what Twitch has to allow)
LONGEST = {"poll": 60, "prediction": 45}        # letters in a question
LONGEST_ANSWER = 25
MOST = {"poll": 5, "prediction": 10}            # answers
FINAL = ("over", "gone", "won", "back")
RULES = {"tell": True, "text": "“{poll}”: {winner} wins with {percent}% of {votes} votes!", "keep": 15, "wait": True,
         "open_on": True, "open": "{poll} Choose with your channel points, you have {minutes}!",
         "closed_on": True, "closed": "It's closed: {percent}% says “{winner}”.",
         "won_on": True, "won": "“{winner}” it is! {viewers} share {points} points.",
         "look": "card", "side": "left", "show_poll": True, "show_prediction": True, "votes": True}
MOST_SAVED = 50
TYPED = 120                     # seconds that one from chat takes
LATE, AGAIN = 5, 15             # seconds after the end before we ask Twitch how it ended, and between asking
WHY = {"permission": "Twitch has to allow it first.", "refused": "Twitch doesn't allow that. Polls and predictions are for Affiliates and Partners, one at a time.",
       "off": "Twitch isn't connected."}
FAILED = "Twitch didn't answer. Try it again in a moment."


def long(seconds):
    n, word = (seconds // 60, "minute") if seconds >= 60 and seconds % 60 == 0 else (seconds, "second")
    return f"{n} {word}{'s' * (n != 1)}"


def total(one):
    return sum(answer["votes"] for answer in one["answers"])


def percent(one, answer):
    votes = total(one)
    return round(100 * answer["votes"] / votes) if votes else 0


def problem(kind, title, answers):
    """Why Twitch wouldn't take this, or ""."""
    if not title:
        return "Type the question."
    if len(title) > LONGEST[kind]:
        return f"The question can have {LONGEST[kind]} letters at most, and this has {len(title)}."
    if len(answers) < 2:
        return "Type two answers or more."
    if len(answers) > MOST[kind]:
        return f"There can be {MOST[kind]} answers at most."
    longest = max(answers, key=len)
    if len(longest) > LONGEST_ANSWER:
        return f"“{longest}” is too long: an answer can have {LONGEST_ANSWER} letters."
    if len({answer.casefold() for answer in answers}) < len(answers):
        return "Two answers are the same."
    return ""


class Polls:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self.tool = None                # what shows them, while it's there
        self.now = {"poll": None, "prediction": None}       # the last ones, also after they're over
        self._ended = {}                # id -> when we heard how it ended (time.time())
        self._asked = {}                # kind -> when we asked Twitch about it
        self._shown = None              # what OBS has
        self.starting = set()           # the kinds that Twitch is asked to start now

    # ------------------------------------------------------------ the settings
    def rule(self, name):
        return self.plugin.settings["poll_rules"].get(name, RULES[name])

    def change_rule(self, name, value):
        self.plugin.settings["poll_rules"][name] = value
        self.plugin.save_soon()
        self.changed()

    @property
    def saved(self):
        return self.plugin.settings["polls"]

    def of(self, kind):
        return [one for one in self.saved if one["kind"] == kind]

    def save(self, kind, title, answers, seconds, points=0):
        """Keep one for later; one with the same question is replaced."""
        kept = {"id": uuid.uuid4().hex[:12], "kind": kind, "title": title, "answers": list(answers), "seconds": seconds, "points": points}
        same = next((one for one in self.of(kind) if one["title"].casefold() == title.casefold()), None)
        if same is not None:
            same.update({**kept, "id": same["id"]})
        else:
            self.saved.append(kept)
            del self.saved[:-MOST_SAVED]
        self.plugin.save_soon()
        self.changed()

    def forget(self, one):
        self.plugin.settings["polls"] = [other for other in self.saved if other["id"] != one["id"]]
        self.plugin.save_soon()
        self.changed()

    def item(self, kind):
        """What else happens once it's known how it ended."""
        items = self.plugin.settings["poll_items"]
        if kind not in items:
            items[kind] = new_item(on=False)
        items[kind]["name"] = f"the end of a {kind}"
        return items[kind]

    @property
    def items(self):
        return list(self.plugin.settings["poll_items"].values())

    # ------------------------------------------------------------ Twitch
    @property
    def channel(self):
        channel = getattr(self.plugin.twitch, "channel", None)
        return channel if hasattr(channel, "start_poll") else None

    def can(self, kind):
        return self.channel is not None and self.plugin.twitch.can(SCOPE[kind])

    def needs(self):
        return set(SCOPE.values())

    def wanted(self):
        return ["poll", "prediction"]

    def running(self, kind):
        """The one that isn't over yet, or None."""
        now = self.now[kind]
        return now if now is not None and now["state"] not in FINAL else None

    def heard(self, one):
        """Twitch tells how one is now (or it answers us)."""
        kind, old, found = one["kind"], self.now[one["kind"]], one.get("found")
        same = old is not None and old["id"] == one["id"]
        if same and (old["state"] in FINAL and (one["state"] not in FINAL or one["state"] == old["state"] and not total(one)) or
                     old["state"] == "closed" and one["state"] == "open"):
            return                      # (it comes late)
        if found and not same and one["state"] in FINAL:
            if self.running(kind) is not None:          # (that one isn't there any more)
                self.now[kind] = None
                self.changed()
            return
        self.now[kind] = one
        if not same or old["state"] != one["state"]:
            if one["state"] in FINAL:
                self._ended = {**dict(list(self._ended.items())[-20:]), one["id"]: time.time()}
            self._happened(one, same, bool(found))
        self.changed()

    def _happened(self, one, known, found):
        state, kind = one["state"], one["kind"]
        self.api.log(f"a {kind} is {state}" + (" (found on Twitch)" if found else ""))
        if found and not known:
            return                      # (it was there before us)
        if state == "open" and kind == "prediction":
            self._say("open", one)
        elif state == "closed" and total(one):
            self._say("closed", one)
        elif state == "over" and total(one):
            self._say("text", one, "tell")
        elif state == "won":
            self._say("won", one)
        item = self.plugin.settings["poll_items"].get(kind)
        if (state == "won" or state == "over" and total(one)) and item and item["on"] and item["do"] and not self.plugin.paused:
            Run(self.plugin, item, values=self.values(one)).start()

    def values(self, one):
        """The {words} about one."""
        votes = total(one)
        wins = [answer for answer in one["answers"] if answer["id"] in one["wins"]]
        if not wins and votes:          # (the one that's ahead)
            most = max(answer["votes"] for answer in one["answers"])
            wins = [answer for answer in one["answers"] if answer["votes"] == most]
        names = [answer["title"] for answer in wins]
        viewers = sum(answer["viewers"] for answer in wins)
        return {"poll": one["title"], "winner": ", ".join(names[:-1]) + " and " * (len(names) > 1) + "".join(names[-1:]),
                "percent": percent(one, wins[0]) if wins else 0, "votes": f"{votes:,}", "points": f"{votes:,}",
                "viewers": f"{viewers:,} viewer{'s' * (viewers != 1)}", "minutes": long(max(10, round((one["ends"] - time.time()) / 10) * 10))}

    def _say(self, name, one, tick=""):
        if self.rule(tick or name + "_on") and self.rule(name) and self.plugin.connected and not self.plugin.paused:
            self.plugin.twitch.say(fill(self.rule(name), self.values(one)), self.plugin.streamer)

    def start(self, kind, title, answers, seconds, points=0, done=lambda why: None):
        """done(""), or why it can't."""
        title, answers = " ".join(title.split()), [text for text in (" ".join(answer.split()) for answer in answers) if text]
        why = problem(kind, title, answers) or (WHY["off"] if self.channel is None else WHY["permission"] if not self.can(kind) else
                                                f"There's a {kind} already." if self.running(kind) is not None or kind in self.starting else "")
        if why:
            done(why)
            return
        self.starting.add(kind)

        def started(one, problem):
            self.starting.discard(kind)
            if one is not None:
                self.heard(one)
            else:
                self.changed()
            done("" if one is not None else WHY.get(problem, FAILED))
        if kind == "poll":
            self.channel.start_poll(title, answers, seconds, points, started)
        else:
            self.channel.start_prediction(title, answers, seconds, started)
        self.changed()

    def start_saved(self, one, done=lambda why: None):
        self.start(one["kind"], one["title"], one["answers"], one["seconds"], one["points"], done)

    def end(self, kind, how, winner="", done=lambda why: None):
        """how: a poll: "stop" or "gone" (thrown away); a prediction: "close", "won" (winner: the id of the answer) or "back"."""
        one = self.running(kind)
        if one is None or self.channel is None:
            done(f"There's no {kind} now." if one is None else WHY["off"])
            return

        def ended(now, problem):
            if now is not None:
                self.heard(now)
            done("" if now is not None else WHY.get(problem, FAILED))
        if kind == "poll":
            self.channel.end_poll(one["id"], how == "gone", ended)
        else:
            self.channel.end_prediction(one["id"], how, ended, winner)

    # ------------------------------------------------------------ as time passes
    def look(self):
        """(Each second.)"""
        for kind in self.now:
            one = self.running(kind)
            if one is not None and one["state"] == "open" and time.time() > one["ends"] + LATE and time.time() - self._asked.get(kind, 0) > AGAIN and self.can(kind):
                self._asked[kind] = time.time()         # (Twitch didn't tell how it ended)
                self.channel.look_for(kind, lambda one, problem: one is not None and self.heard({**one, "found": True}))
        self.to_obs()
        if self.tool is not None:
            self.tool.time_passed()

    def live_changed(self, live):
        one = self.running("prediction")
        if not live and one is not None:
            self.api.flash("A prediction isn't finished yet: see the tool Polls")
            self.api.notify("A prediction isn't finished yet",
                            f"“{one['title']}”: tell who won in the tool Polls, or give the points back. After 24 hours Twitch gives them back.")

    def changed(self):
        host, waits = self.api.tool("polls"), self.now["prediction"]
        if host is not None:
            host.set_count(1 if waits is not None and waits["state"] == "closed" else 0)
        self.to_obs()
        if self.tool is not None:
            self.tool.refresh()

    # ------------------------------------------------------------ in OBS
    @property
    def obs(self):
        found = self.api.shared("obs", "polls")
        return found if hasattr(found, "set") else None

    def on_stream(self):
        """The one that's shown in OBS now, or None: one that's open goes first, then one that just ended."""
        best = None
        for kind, one in self.now.items():
            if one is None or not self.rule("show_" + kind) or one["state"] == "gone":
                continue
            if one["state"] in FINAL:
                rank = 2 if time.time() - self._ended.get(one["id"], 0) < self.rule("keep") else 0
            else:
                rank = 3 if one["state"] == "open" else 1 if self.rule("wait") else 0
            if rank and (best is None or rank > best[0]):
                best = rank, one
        return best[1] if best else None

    def to_obs(self):
        obs = self.obs
        if obs is None:
            return
        one, look = self.on_stream(), {"look": self.rule("look"), "side": self.rule("side")}
        now = None
        if one is not None:
            wins = [n for n, answer in enumerate(one["answers"]) if answer["id"] in one["wins"]]
            top = max((top for n in wins for top in one["answers"][n]["top"]), key=lambda top: max(top[1:]), default=("",)) if one["state"] == "won" else ("",)
            now = {"id": one["id"], "kind": one["kind"], "title": one["title"], "state": one["state"], "ends": one["ends"], "wins": wins, "top": top[0],
                   "secret": not self.rule("votes"), "answers": [{key: answer[key] for key in ("title", "votes", "viewers")} for answer in one["answers"]]}
        shown = id(obs), now, look
        if shown != self._shown:
            self._shown = shown
            obs.set(now, look)

    def add_to_obs(self, done):
        """done("") or why it can't."""
        effects = self.plugin.effects
        if self.obs is None:
            done("Turn on the plugin OBS overlay first.")
        elif effects is None or not effects.connected:
            done("The player isn't connected with OBS: see the plugin OBS overlay, the page Scenes. Copying the link works without that.")
        else:
            self.obs.add(lambda problem: done(problem and f"OBS says: {problem}."))

    # ------------------------------------------------------------ in chat, and in a command or reward
    def _start_typed(self, kind, rest, reply):
        title, *answers = [" ".join(part.split()) for part in rest.split("|")]
        answers = [answer for answer in answers if answer]
        why = problem(kind, title, answers)
        if not title or len(answers) < 2:
            reply("how")
        elif why:
            reply("wrong", why=why)
        elif self.running(kind) is not None or kind in self.starting:
            reply("already")
        elif not self.can(kind):
            reply("allow")
        else:
            self.start(kind, title, answers, TYPED, 0, self._told(reply))

    @staticmethod
    def _told(reply):
        return lambda why: reply("failed", why=why) if why else reply("", True)

    def typed_poll(self, rest, message, reply):
        self._start_typed("poll", rest, reply)

    def typed_end(self, rest, message, reply):
        if self.running("poll") is None:
            reply("none")
        else:
            self.end("poll", "stop", done=self._told(reply))

    def typed_predict(self, rest, message, reply):
        words, one, winner = rest.casefold().split(), self.running("prediction"), ""
        what = words[0] if words and "|" not in rest else ""
        if what not in ("close", "won", "back"):
            self._start_typed("prediction", rest, reply)
            return
        if one is None:
            reply("none")
            return
        if what == "won":
            typed, answers = " ".join(words[1:]), one["answers"]
            by_number = {str(n): answer["id"] for n, answer in enumerate(answers, 1)}
            winner = by_number.get(typed) or next((answer["id"] for answer in answers if answer["title"].casefold() == typed), "")
            if not winner:
                reply("which", answers=", ".join(f"{n} {answer['title']}" for n, answer in enumerate(answers, 1)))
                return
        elif what == "close" and one["state"] == "closed":
            reply("closed")
            return
        self.end("prediction", what, winner, self._told(reply))

    def act(self, action, run, done):
        """The actions poll_start and predict_start of a Run. done(why it can't, or "")."""
        kind = "poll" if action["do"] == "poll_start" else "prediction"
        one = next((one for one in self.of(kind) if one["id"] == action["saved"]), None)
        if one is None:
            run.told(f"That {kind} isn't there any more: see the tool Polls.")
            done(f"That {kind} isn't there any more.")
        elif run.test:
            run.told(f"It would start the {kind} “{one['title']}”." if self.can(kind) else f"It can't start: {WHY['permission']}")
            done("")
        else:
            self.start_saved(one, done)
