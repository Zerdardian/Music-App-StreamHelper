"""The Stream helper dock inside OBS (the OBS overlay's /dock/helper, in OBS's Docks › Custom Browser Docks). Its tab Events.

The page asks the player's remote control (as the Stream Deck does) and the player hands these over (see plugin.remote_read and
remote_act, with dock=helper):
  read(params)     the events as the page Events has them (events.shown, the newest first), each with its buttons; the thank
                   text. v: the version the dock has; the same: only {"same": True}.
                   kinds: [kind, name, shown] for Show ▾.
                   quick: the tab Quick, [{id, name, on (None: not something that's on or off)}], and all: what can be on it, by
                   group, for its “Change…”. A reward of Sound effects also has "sound": True, and "pic" (a version: ask
                   picture=its id for it) when the sound it plays has a picture, or else "img" (a link to its picture on Twitch).
                   picture: {"picture": a small picture of it, as a data: link}.
  act(params)      do=hide (kind, on: 1 hides it) for Show ▾. do=quick (id): a quick button, as the key of the Stream Deck does it
                   (deck.py); do=quickset (ids, with commas): which quick buttons, in this order. Or a button on event id: do=again (its alert once more), shoutout (a raid), thank (a sub, gift or Bits: the thank
                   text in chat), done (a reward: ticked off here, again to untick); do=thanktext (text) changes the thank text.
"""

import base64
import io
import json
import time
import zlib

from .deck import AD_SECONDS
from .events import COLORS, label_of
from .rewardpics import RewardPictures
from .eventpage import TAB_OF

ROWS = 60                       # the newest ones that the dock gets
THANK = "Thank you {user}!"
THANKS = ("sub", "gift", "bits")
KINDS = (("follow", "Follows"), ("sub", "Subs and gifts"), ("bits", "Bits"), ("raid", "Raids"), ("reward", "Rewards"),
         ("sound", "Sounds (Sound effects)"), ("command", "Commands"), ("hype", "Hype trains"), ("goal", "Goals"),
         ("lol", "League"))          # for Show ▾: what the dock hides is in the settings ("dock_hide"), the page Events keeps all
SAME_AS = {"gift": "sub"}
QUICK = ["ad:90", "snooze", "marker", "shield", "pause", "chatobs"]       # the first time
STREAM_HELPER = [("snooze", "Snooze the ad"), ("marker", "Marker"), ("shield", "Shield mode"), ("pause", "Pause everything"),
                 ("chatobs", "Chat in OBS"), ("skipread", "Skip what's read"), ("stopread", "Stop all reading"),
                 ("replay", "Last alert again"), ("credits", "Roll the credits"), ("requests", "Song requests"),
                 ("screenshot", "Screenshot"), ("vcam", "Virtual camera"), ("ready", "Ready to go live?"), ("nextclip", "Next clip"),
                 ("patchnotes", "Post patch notes"), ("giveaway", "Giveaway: next step")]
PICTURE = 160                   # pixels, the most of a picture on a button
TOLD_FOR = 6                    # seconds that what happened stays in the dock


class HelperDock:
    def __init__(self, plugin):
        self.plugin, self.events = plugin, plugin.event_log
        self._told = ("", 0.0)
        self._pictures = {}             # version -> a data: link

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

    # ------------------------------------------------------------ the tab Quick
    @property
    def quick_ids(self):
        settings = self.plugin.settings
        if settings.get("dock_quick") is None:          # (from now on deck.needs() asks Twitch for what these need)
            settings["dock_quick"] = list(QUICK)
            self.plugin.save_soon()
            self.plugin.changed()
        return settings["dock_quick"]

    def _twins(self):
        """{the id of a reward: the ids of it and its twins}: a reward and a Power-up of Sound effects with the same name that play
        the same are one quick button (the first is its id), that turns them on and off together."""
        found, of = {}, {}
        for one in self.plugin.deck._rewards():
            if one.get("owner") in ("soundeffects", "linked") and one.get("plays"):
                twins = of.setdefault((one["name"].casefold(), one["plays"]), [])
                twins.append(one["id"])
                found[one["id"]] = twins
        return found

    def _same(self, key, twins):
        """The id of the quick button that does this (that of the first twin)."""
        kind, _, rid = key.partition(":")
        return "reward:" + twins[rid][0] if kind == "reward" and rid in twins else key

    def _all(self):
        """{id: (group, name)} of everything that can be a quick button."""
        plugin, deck = self.plugin, self.plugin.deck
        found = {f"ad:{seconds}": ("Ads", f"Ad {seconds // 60}:{seconds % 60:02d}") for seconds in AD_SECONDS}
        found.update({key: ("Stream helper", name) for key, name in STREAM_HELPER})
        commands = dict.fromkeys([one["name"] for one in plugin.settings["commands"] if one.get("name")] + plugin.ours.words())
        found.update({"cmd:" + name: ("Commands", name) for name in sorted(commands, key=str.casefold)})
        twins = self._twins()
        found.update({"reward:" + one["id"]: ("Rewards", one["name"]) for one in deck._rewards()
                      if one["id"] not in twins or twins[one["id"]][0] == one["id"]})
        found.update({"timer:" + one["id"]: ("Timers", one["name"]) for one in plugin.settings["timers"] if one.get("name")})
        return found

    def _on(self, key, state):
        """Is it on (True or False), or isn't it something that's on or off (None)?"""
        kind, _, rest = key.partition(":")
        if kind == "reward":
            ons = [(state["rewards"].get(rid) or [None])[0] for rid in self._twins().get(rest, [rest])]
            ons = [on for on in ons if on is not None]
            return any(ons) if ons else None
        if kind == "timer":
            return (state["timers"].get(rest) or [None])[0]
        return {"shield": state["shield"], "pause": state["paused"], "chatobs": state["chat_shown"],
                "requests": state["requests"], "vcam": state["vcam"]}.get(key)

    def _sound(self, key):
        """(the reward of Sound effects, the id of the sound it plays or "") of a quick button, or (None, "")."""
        if not key.startswith("reward:"):
            return None, ""
        one = self.plugin.rewards_list.get(key[7:])
        if one is None or one.get("owner") not in ("soundeffects", "linked"):
            return None, ""
        kind, _, sid = str(one.get("plays") or "").partition(":")
        return one, sid if kind == "sound" else ""

    def _token(self, key):
        """What the picture of the sound of this button is now ("": none)."""
        player, (one, sid) = self.plugin.player, self._sound(key)
        token = player.picture_token(sid) if one is not None and sid and hasattr(player, "picture_token") else ""
        return f"{zlib.crc32(f'{key}|{token}'.encode()):08x}" if token else ""

    def _with_picture(self, button):
        one, _ = self._sound(button["id"])
        if one is None:
            return button
        button["sound"] = True
        token = self._token(button["id"])
        if token:
            button["pic"] = token
        else:
            twitch, key = self.plugin.twitch, RewardPictures.key_of(one)
            about = twitch.picture(key) if key and hasattr(twitch, "picture") else None
            link = about and (about.get("image") or about.get("standard"))
            if link and str(link).startswith("https://"):
                button["img"] = link
        return button

    def picture(self, key):
        """A small picture of the sound of a quick button, as a data: link."""
        token = self._token(key)
        if not token:
            return {"ok": False, "error": "it has no picture"}
        if token not in self._pictures:
            found = self.plugin.player.picture(self._sound(key)[1])
            if not found:
                return {"ok": False, "error": "it has no picture"}
            data, kind = found
            try:
                from PIL import Image
                image = Image.open(io.BytesIO(data))
                image.seek(0)
                image = image.convert("RGBA")
                image.thumbnail((PICTURE, PICTURE))
                out = io.BytesIO()
                image.save(out, "PNG")
                data, kind = out.getvalue(), "image/png"
            except Exception:           # (not a picture that can be made smaller: as it is)
                pass
            mime = kind if str(kind).startswith("image/") else "image/png"
            if len(self._pictures) > 50:
                self._pictures.clear()
            self._pictures[token] = f"data:{mime};base64," + base64.b64encode(data).decode()
        return {"picture": self._pictures[token]}

    def _quick(self, state):
        known, twins = self._all(), self._twins()
        ids = dict.fromkeys(self._same(key, twins) for key in self.quick_ids)
        quick = [self._with_picture({"id": key, "name": known[key][1], "on": self._on(key, state)}) for key in ids if key in known]
        groups = {}
        for key, (group, name) in known.items():
            groups.setdefault(group, []).append([key, name])
        return quick, [[group, keys] for group, keys in groups.items()]

    def _press(self, key):
        deck, kind = self.plugin.deck, key.partition(":")[0]
        twins = self._twins()
        if key not in {self._same(one, twins) for one in self.quick_ids} or key not in self._all():
            return {"ok": False, "error": "That button isn't there any more."}
        if kind == "ad":
            answer = deck.act({"do": "ad", "how": "run", "seconds": key[3:]})
        elif kind == "reward":           # (with its twins: all on, or all off)
            rid = key.partition(":")[2]
            on = not self._on(key, deck.state())
            for one in twins.get(rid, [rid]):
                answer = deck.act({"do": "reward", "id": one, "on": "1" if on else "0"})
        elif kind == "timer":
            answer = deck.act({"do": kind, "id": key.partition(":")[2]})
        elif key == "snooze":
            answer = deck.act({"do": "ad", "how": "snooze"})
        elif key in ("marker", "credits", "requests", "replay", "chatobs"):
            answer = deck.act({"do": key})
            if key == "marker" and answer.get("ok"):
                self._tell("Marker made.")
        else:
            answer = deck.act({"do": "key", "key": key})
        return answer

    def _giveaway(self, step, params):
        """The tab Giveaway: start (prize, winners), close, draw, answered, again, done, stop, remove (login)."""
        giveaways = self.plugin.giveaways
        if step == "start":
            winners = str(params.get("winners") or "")
            problem = giveaways.start(str(params.get("prize") or ""), int(winners) if winners.isdigit() else None)
        elif step == "remove":
            problem = giveaways.remove(str(params.get("login") or "").casefold())
        elif step in ("close", "draw", "answered", "again", "done", "stop"):
            problem = getattr(giveaways, "draw_again" if step == "again" else step)()
        else:
            return {"ok": False, "error": "do: gw_start, gw_close, gw_draw, gw_answered, gw_again, gw_done, gw_stop, gw_remove"}
        return {"ok": False, "error": problem} if problem else {"ok": True}

    def read(self, params):
        if params.get("picture"):
            return self.picture(str(params["picture"]))
        told, at = self._told
        hidden = self.hidden
        shown = [one for one in self.events.shown if SAME_AS.get(one["kind"], one["kind"]) not in hidden]
        found = {"connected": bool(self.plugin.connected), "events": [self._row(one) for one in shown[:ROWS]],
                 "kinds": [[kind, name, kind not in hidden] for kind, name in KINDS],
                 "thank": self.thank_text, "told": told if time.time() - at < TOLD_FOR else ""}
        giveaways = self.plugin.giveaways
        gw_told, gw_at = giveaways.told
        now = giveaways.summary()
        if now is not None:
            now["people"] = now["people"][:40]
        found["giveaway"] = {"now": now, "prize": giveaways.rules["prize"], "winners": giveaways.rules["winners"],
                             "word": giveaways.rules["word"], "told": gw_told if time.time() - gw_at < TOLD_FOR else "",
                             "past": [{"prize": one["prize"], "winners": one["winners"], "given": one["given"]} for one in giveaways.past[:5]]}
        state = self.plugin.deck.state()
        found["quick"], found["all"] = self._quick(state)
        if state["told"] and not found["told"]:         # (what went wrong later, such as an ad that didn't run)
            found["told"] = state["told"]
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
        if do.startswith("gw_"):
            return self._giveaway(do[3:], params)
        if do == "quick":
            return self._press(str(params.get("id") or ""))
        if do == "quickset":
            known = self._all()
            ids = [key for key in dict.fromkeys(str(params.get("ids") or "").split(",")) if key in known]
            self.plugin.settings["dock_quick"] = ids
            self.plugin.save_soon()
            self.plugin.changed()           # (what Twitch has to allow can change)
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
