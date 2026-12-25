"""The Stream helper dock inside OBS (the OBS overlay's /dock/helper, in OBS's Docks › Custom Browser Docks). Its tab Events.

The page asks the player's remote control (as the Stream Deck does) and the player hands these over (see plugin.remote_read and
remote_act, with dock=helper):
  read(params)     the events as the page Events has them (events.shown, the newest first), each with its buttons; the thank
                   text. v: the version the dock has; the same: only {"same": True}.
                   kinds: [kind, name, shown] for Show ▾.
  act(params)      do=hide (kind, on: 1 hides it) for Show ▾. Or a button on event id: do=again (its alert once more), shoutout (a raid), thank (a sub, gift or Bits: the thank
                   text in chat), done (a reward: ticked off here, again to untick); do=thanktext (text) changes the thank text.
"""

import json
import time
import zlib

from .events import COLORS, label_of
from .eventpage import TAB_OF

ROWS = 60                       # the newest ones that the dock gets
THANK = "Thank you {user}!"
THANKS = ("sub", "gift", "bits")
KINDS = (("follow", "Follows"), ("sub", "Subs and gifts"), ("bits", "Bits"), ("raid", "Raids"), ("reward", "Rewards"),
         ("sound", "Sounds (Sound effects)"), ("command", "Commands"), ("hype", "Hype trains"), ("goal", "Goals"),
         ("lol", "League"))          # for Show ▾: what the dock hides is in the settings ("dock_hide"), the page Events keeps all
SAME_AS = {"gift": "sub"}
TOLD_FOR = 6                    # seconds that what happened stays in the dock


class HelperDock:
    def __init__(self, plugin):
        self.plugin, self.events = plugin, plugin.event_log
        self._told = ("", 0.0)

    def _tell(self, text):
        self._told = (text or "", time.time())

    @property
    def thank_text(self):
        return self.plugin.settings.get("dock_thank") or THANK

    def _buttons(self, one):
        found = []
        if one["kind"] == "raid" and one.get("user_id"):
            found.append("shoutout")
        if one["kind"] in THANKS:
            found.append("thank")
        if one["kind"] == "reward":
            found.append("done")
        if one["kind"] != "command":
            found.append("again")
        return found

    def _row(self, one):
        found = {"id": one["id"], "time": time.strftime("%H:%M", time.localtime(one["at"])), "kind": one["kind"],
                 "tab": TAB_OF.get(one["kind"], ""), "label": label_of(one), "color": COLORS.get(one["kind"], "#9aa3b2"),
                 "user": one["user"], "text": one["text"], "buttons": self._buttons(one)}
        for mark in ("done", "thanked"):
            if one.get(mark):
                found[mark] = True
        return found

    @property
    def hidden(self):
        return set(self.plugin.settings.get("dock_hide") or ())

    def read(self, params):
        told, at = self._told
        hidden = self.hidden
        shown = [one for one in self.events.shown if SAME_AS.get(one["kind"], one["kind"]) not in hidden]
        found = {"connected": bool(self.plugin.connected), "events": [self._row(one) for one in shown[:ROWS]],
                 "kinds": [[kind, name, kind not in hidden] for kind, name in KINDS],
                 "thank": self.thank_text, "told": told if time.time() - at < TOLD_FOR else ""}
        version = f"{zlib.crc32(json.dumps(found, sort_keys=True).encode()):08x}"
        if params.get("v") == version:
            return {"same": True, "v": version}
        return {**found, "v": version}

    def act(self, params):
        plugin, do = self.plugin, params.get("do") or ""
        if do == "thanktext":
            text = " ".join(str(params.get("text") or "").split())[:400]
            plugin.settings["dock_thank"] = "" if text == THANK else text
            plugin.save_soon()
            return {"ok": True}
        if do == "hide":
            kind = str(params.get("kind") or "")
            if kind not in dict(KINDS):
                return {"ok": False, "error": "no such kind of event"}
            hidden = self.hidden
            (hidden.add if str(params.get("on")) in ("1", "true") else hidden.discard)(kind)
            self.plugin.settings["dock_hide"] = sorted(hidden)
            self.plugin.save_soon()
            return {"ok": True}
        one = next((one for one in self.events.all if str(one["id"]) == str(params.get("id"))), None)
        if one is None:
            return {"ok": False, "error": "That event is gone."}
        if do not in self._buttons(one):
            return {"ok": False, "error": "that can't be done with this event"}
        if do == "again":
            self.events.show_again(one)
            self._tell(f"Shown again: {label_of(one)} of {one['user']}.")
        elif do == "shoutout":
            self._tell(f"A shoutout for {one['user']}…")
            self.events.shoutout(one, lambda problem: self._tell(problem or f"A shoutout for {one['user']}."))
        elif do == "thank":
            twitch = plugin.twitch
            if not plugin.connected or not hasattr(twitch, "say"):
                return {"ok": False, "error": "It isn't sent: the plugin Twitch isn't connected."}
            twitch.say(self.thank_text.replace("{user}", one["user"]), plugin.streamer, "message")
            one["thanked"] = True
            self._tell(f"Thanked {one['user']} in chat.")
            self.events.changed()
        elif do == "done":
            if one.get("done"):
                one.pop("done")
            else:
                one["done"] = True
            self.events.changed()
        return {"ok": True}
