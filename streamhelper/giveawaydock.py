"""The Giveaway dock inside OBS (the OBS overlay's /dock/giveaway, in OBS's Docks › Custom Browser Docks): the giveaway with more room than
the tab Giveaway of the Stream helper dock (that one stays). The same giveaway as the page Giveaways (giveaway.py).

The page asks the player's remote control (as the Stream Deck does) and the player hands these over (see plugin.remote_read and
remote_act, with dock=giveaway):
  read(params)     about once a second: now (giveaway.summary(), with "rules": this one's, "chat": what the winner said since they were
                   drawn, "drawn": who that is), the standard rules and their choices (for the next one), the last giveaways. v: the
                   version the dock has; the same: only {"same": True}.
  act(params)      do=start (prize, winners, and what's different this time: who, closes, minutes, people), close, draw, answered,
                   again (draw again), done, stop, remove (login), roll (the roll on stream again), given (index, on).
"""

import json
import time
import zlib

from .giveaway import CLOSES, MOST_WINNERS, NO_ANSWER, WHO, chances_word

PAST = 5                        # the last giveaways that the dock gets
CHAT = 6                        # messages of the winner
TOLD_FOR = 6                    # seconds that what happened stays in the dock


class GiveawayDock:
    def __init__(self, plugin):
        self.plugin = plugin

    @property
    def giveaways(self):
        return self.plugin.giveaways

    @staticmethod
    def _rules(rules):
        return {"who": rules["who"], "closes": rules["closes"], "minutes": rules["minutes"], "people": rules["people"],
                "word": rules["word"], "reward": bool(rules["reward"]), "sub_times": rules["sub_times"], "vip_times": rules["vip_times"],
                "answer": rules["answer"], "no_answer": rules["no_answer"]}

    def _chat(self, now):
        """(who, [their messages since they were drawn]): the one drawn now, or the one who won last."""
        login = now["winner"] or (now["won"][-1] if now["won"] and now["state"] == "closed" else "")
        since = (now.get("drawn") or {}).get(login)
        if not login or not since:
            return "", []
        rows = [row for row in self.plugin.chat_log.rows if row.get("login") == login and row.get("at", 0) >= since and not row.get("event")]
        return now["people"].get(login, {}).get("name", now["names"].get(login, login)), [row["text"][:200] for row in rows[-CHAT:]]

    def read(self, params):
        giveaways = self.giveaways
        now, summary = giveaways.now, giveaways.summary()
        if summary is not None:
            who, chat = self._chat(now)
            summary = {**summary, "rules": self._rules(giveaways.use), "drawn": who, "chat": chat,
                       "people": [{**one, "chances": one["chances"], "label": chances_word(one["chances"])} for one in summary["people"]]}
        told, at = giveaways.told
        found = {"now": summary, "prize": giveaways.rules["prize"], "winners": giveaways.rules["winners"], "most": MOST_WINNERS,
                 "rules": self._rules(giveaways.rules), "who": list(WHO.items()), "closes": list(CLOSES.items()),
                 "no_answer": dict(NO_ANSWER), "told": told if time.time() - at < TOLD_FOR else "",
                 "past": [{"prize": one["prize"], "winners": one["winners"], "given": one["given"]} for one in giveaways.past[:PAST]]}
        steady = {**found, "now": summary and {**summary, "left": 0, "open_for": 0}}
        version = f"{zlib.crc32(json.dumps(steady, sort_keys=True).encode()):08x}"
        if params.get("v") == version:
            return {"same": True, "v": version}
        return {**found, "v": version}

    def act(self, params):
        giveaways, do = self.giveaways, params.get("do") or ""
        if do == "start":
            own, problem = giveaways.own_rules({key: str(params.get(key) or "") for key in ("who", "closes", "minutes", "people")})
            standard = giveaways.rules
            own = {key: value for key, value in own.items() if value != standard[key]}
            winners = str(params.get("winners") or "")
            problem = problem or giveaways.start(str(params.get("prize") or ""), int(winners) if winners.isdigit() else None, own)
        elif do == "remove":
            problem = giveaways.remove(str(params.get("login") or "").casefold())
        elif do == "given":
            try:
                index = int(params.get("index"))
            except (TypeError, ValueError):
                return {"ok": False, "error": "which one?"}
            if not 0 <= index < len(giveaways.past):
                return {"ok": False, "error": "That one is gone."}
            giveaways.given(index, str(params.get("on")) in ("1", "true"))
            problem = ""
        elif do in ("close", "draw", "answered", "again", "done", "stop", "roll"):
            problem = getattr(giveaways, {"again": "draw_again", "roll": "roll_again"}.get(do, do))()
        else:
            return {"ok": False, "error": "unknown button"}
        return {"ok": False, "error": problem} if problem else {"ok": True}
