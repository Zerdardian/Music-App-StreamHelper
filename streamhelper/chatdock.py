"""The Chat dock: the chat inside OBS (the OBS overlay's /dock/chat, in OBS's Docks › Custom Browser Docks).

The page asks the player's remote control (as the Stream Deck does) and the player hands these over (see plugin.remote_read and
remote_act, with dock=chat):
  read(params)     everything the dock shows, about once a second: the messages as the tool Chat shows them (with its "Show"
                   choices), what's on top (an ad that's coming, what's read aloud, the message that's large on stream) and the
                   buttons of each message. v: the version the dock has; the same: only {"same": True}.
  act(params)      a button: do=send (text, reply: the n of a message, announce), delete, timeout (seconds), allow, answer (yes),
                   large, small, snooze, skip, stopall, show (name, on)
"""

import json
import time
import zlib

from .chatlog import readable
from .chattool import LONGEST, SHOW, SHOW_AD
from .chatview import TIMEOUTS
from .moderation import SECONDS

ROWS = 80                       # the newest ones that the dock gets
EVENT_COLORS = {"follow": "#57c98a", "sub": "#f2b84b", "gift": "#b07cff", "raid": "#ff8a5b", "bits": "#5bc8ff", "goal": "#f2b84b",
                "hype": "#ff7a45"}
TOLD_FOR = 6                    # seconds that a problem stays in the dock


class ChatDock:
    def __init__(self, plugin):
        self.plugin, self.log = plugin, plugin.chat_log
        self._told = ("", 0.0)

    def _tell(self, text):
        self._told = (text or "", time.time())

    # ------------------------------------------------------------ what's shown
    def _shown(self, row):
        """As in the tool Chat (chatview.shown)."""
        rule = self.log.rule
        if row["event"]:
            return rule("events")
        if row["gone"] and row["gone"] not in ("allowed", "not allowed") and not rule("gone"):
            return False
        return rule("bot") or not (row["ours"] or row["text"].startswith("!"))

    def _buttons(self, row):
        """As does() in the tool Chat."""
        if row["event"] or row["gone"]:
            return []
        if row["ask"] is not None:
            return ["yes", "no"]
        moderation, found = self.plugin.moderation, []
        person = moderation.people.get(row["user_id"]) or {"id": row["user_id"], "name": row["user"], "roles": row["roles"], "said": ()}
        if row["id"] and not row["from"]:
            if not row["ours"]:
                found.append("reply")
            if row["user_id"] and not moderation.never(person):
                found += ["delete", "timeout"]
        if self.log.rule("no_first") and row["first"] and not row["allowed"]:
            found.append("allow")
        found.append("small" if self.log.one is row else "large")
        return found

    def _row(self, row):
        rule, event = self.log.rule, row["event"]
        parts = [{"t": row["text"]}] if event else [{key: value for key, value in part.items() if key != "m"}
                                                   for part in self.log.emotes.parts(row["pieces"])[0]]
        badges = [self.log.badge(row, one) for one in row["badges"]] if not event and rule("tool_badges") else []
        asked = row["ask"] is not None or row["gone"] in ("allowed", "not allowed")
        found = {"n": row["n"], "user": row["user"], "color": "#dfe1e8" if event else readable(row["color"], True), "parts": parts,
                 "badges": [link for link in badges if link], "buttons": self._buttons(row)}
        if rule("time"):
            found["time"] = time.strftime("%H:%M", time.localtime(row["at"]))
        if event:
            found["event"] = EVENT_COLORS.get(event, "#9aa3b2")
        if row["from"]:
            found["from"] = row["from"]
        if row["gone"] and not asked:
            found["gone"] = True
        if asked:
            found["asks"] = "large on stream" if row.get("large") else "highlighted"
        if row["first"] and not row["allowed"]:
            found["first"] = True
        if self.log.is_mine(row) or row["mark"]:
            found["mark"] = "#ffbf3f" if self.log.is_mine(row) else row["mark"]
        if row.get("reply"):
            found["reply"] = {"user": row["reply"]["user"], "text": row["reply"]["text"][:120]}
        return found

    def read(self, params):
        plugin, log = self.plugin, self.log
        rows = [self._row(row) for row in [row for row in log.rows if self._shown(row)][-ROWS:]]
        top = {}
        left = plugin.ads.left()
        if left is not None and left <= SHOW_AD:
            top["ad"] = {"left": round(left), "seconds": plugin.ads.seconds, "snoozes": plugin.ads.snoozes}
        reader = plugin.read_aloud
        if reader.now is not None or reader.waiting:
            now = reader.now
            top["reading"] = {"now": f"{now['user'] + ': ' if now['user'] else ''}{now['message'][:140]}" if now else "Soon: the next one",
                              "waiting": len(reader.waiting)}
        if log.one is not None:
            top["one"] = {"user": log.one["user"], "text": log.one["text"][:100]}
        told, at = self._told
        found = {"connected": bool(plugin.connected), "rows": rows, "top": top, "told": told if time.time() - at < TOLD_FOR else "",
                 "show": [[name, text, bool(log.rule(name))] for name, text in SHOW],
                 "timeouts": [[seconds, SECONDS.get(seconds, f"{seconds} seconds")] for seconds in TIMEOUTS]}
        version = f"{zlib.crc32(json.dumps(found, sort_keys=True).encode()):08x}"
        if params.get("v") == version:
            return {"same": True, "v": version}
        return {**found, "v": version}

    # ------------------------------------------------------------ a button
    def _find(self, params):
        n = str(params.get("n") or "")
        return next((row for row in self.log.rows if str(row["n"]) == n), None) if n.isdecimal() else None

    def act(self, params):
        plugin, log, do = self.plugin, self.log, params.get("do") or ""
        if do == "send":
            text, twitch = " ".join(str(params.get("text") or "").split())[:LONGEST], plugin.twitch
            reply = self._find({"n": params.get("reply")}) if params.get("reply") else None
            if not text:
                return {"ok": False, "error": "nothing to send"}
            if twitch is None or not hasattr(twitch, "type") or \
                    not twitch.type(text, reply["id"] if reply else "", str(params.get("announce")) in ("1", "true")):
                return {"ok": False, "error": "It isn't sent: the plugin Twitch isn't connected."}
            return {"ok": True}
        if do == "snooze":
            plugin.ads.snooze(self._tell)
            return {"ok": True}
        if do == "skip":
            plugin.read_aloud.skip()
            return {"ok": True}
        if do == "stopall":
            plugin.read_aloud.stop_all()
            return {"ok": True}
        if do == "small":
            log.show_one(None)
            return {"ok": True}
        if do == "show":
            name = params.get("name")
            if name not in dict(SHOW):
                return {"ok": False, "error": "name: " + ", ".join(dict(SHOW))}
            log.change_rule(name, str(params.get("on")) in ("1", "true"))
            return {"ok": True}
        row = self._find(params)
        if row is None:
            return {"ok": False, "error": "that message isn't there any more"}
        if do not in self._buttons(row):
            return {"ok": False, "error": "that can't be done with this message"}
        moderation = plugin.moderation
        person = moderation.people.get(row["user_id"]) or {"id": row["user_id"], "name": row["user"], "roles": row["roles"], "said": ()}
        if do == "delete":
            moderation.delete(person, row["id"], "you, in the chat dock", self._tell)
        elif do == "timeout":
            seconds = int(params.get("seconds") or 0) if str(params.get("seconds") or "").isdecimal() else 0
            if seconds not in TIMEOUTS:
                return {"ok": False, "error": "seconds: " + ", ".join(map(str, TIMEOUTS))}
            moderation.timeout(person, seconds, "", "you, in the chat dock", self._tell)
        elif do == "allow":
            log.allow(row)
        elif do in ("yes", "no"):
            log.answer(row, do == "yes")
        elif do == "large":
            log.show_one(row)
        return {"ok": True}
