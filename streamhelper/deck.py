"""The Stream Deck: what the keys and dials of the plugin “Stream helper” for the Stream Deck do and show.

The Stream Deck plugin talks to the player (its local server, see the player's control/remote.py), and the player
hands these over:
  state()          in every state the Stream Deck asks for (about once a second): small, the keys draw from it
  read(params)     the lists for the settings of a key, and for the dials: what=keys, rewards, timers, events, chat
  act(params)      a key or dial was used: params["do"] says what (see ACTS)

The plugin for the Stream Deck comes with Stream helper (streamdeck/), and Settings › General installs it.
"""

import time

from .moderation import SHIELD

ACTS = ("key", "command", "shield", "skipread", "stopread", "pause", "snooze", "ad", "marker", "reward", "timer", "replay",
        "chatobs", "highlight", "unhighlight", "thank", "readvolume", "credits", "requests", "here", "screenshot", "vcam", "ready", "nextclip")
REMOTE_KEYS = {"skipread": "Skip what is read", "stopread": "Stop all reading", "pause": "Pause everything (commands, timers, rewards)",
               "snooze": "Snooze the next ad", "shield": "Shield", "patchnotes": "Post patch notes", "screenshot": "Take a screenshot",
              "vcam": "Virtual camera on or off", "ready": "Ready to go live?",
               "nextclip": "Next clip (during a break)", "giveaway": "Giveaway: the next step"}
HERE = 15 * 60          # seconds: a key the Stream Deck showed this long ago still counts (see wants())
CHAT, EVENTS = 40, 30   # how many the dials can turn through
AD_SECONDS = (30, 60, 90, 120, 150, 180)
ADS, SNOOZE, COMMERCIAL, TITLE = "channel:read:ads", "channel:manage:ads", "channel:edit:commercial", "channel:manage:broadcast"


class Deck:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self.marked = None              # (when, seconds into the stream) of the last marker
        self.told = ("", 0.0)           # (a short text for a key, until when): what just went wrong

    # ------------------------------------------------------------ which keys there are
    @property
    def _here(self):
        return self.plugin.settings.setdefault("deck", {})

    def wants(self, kind):
        """Is a key or dial of this kind on a Stream Deck (shown in the last 15 minutes)?"""
        return time.time() - self._here.get(kind, 0) < HERE

    def needs(self):
        """Permissions of Twitch for the keys that are there."""
        found = set()
        quick = self.plugin.settings.get("dock_quick") or ()     # (the tab Quick of the Stream helper dock in OBS, helperdock.py)
        run = self.wants("ads:run") or any(key.startswith("ad:") for key in quick)
        if self.wants("ads") or run or "snooze" in quick:
            found |= {ADS, SNOOZE}
        if run:
            found.add(COMMERCIAL)
        if self.wants("marker") or "marker" in quick:
            found.add(TITLE)
        return found

    def _seen(self, kinds):
        before = self.needs()
        now = time.time()
        for kind in kinds:
            if isinstance(kind, str) and len(kind) < 40:
                self._here[kind] = now
        for kind in [k for k, at in self._here.items() if now - at > 30 * 24 * 3600]:
            del self._here[kind]
        self.plugin.save_soon()
        if self.needs() != before:
            self.plugin.changed()           # (asks Twitch for what's new)

    # ------------------------------------------------------------ what the keys show
    def state(self):
        plugin = self.plugin
        now, left, ads = plugin.read_aloud.now, plugin.ads.left(), plugin.ads
        log, events = plugin.chat_log, plugin.event_log.all
        last = events[0] if events else None
        twitch = getattr(plugin.twitch, "channel", None)
        told, until = self.told
        return {
            "keys": True, "connected": bool(plugin.connected), "live": bool(plugin.live),
            "shield": bool(plugin.moderation.shield), "can_shield": bool(plugin.connected and plugin.moderation.can(SHIELD)),
            "held": len(plugin.moderation.held), "paused": bool(plugin.settings["paused"]),
            "reading": {"user": now["user"] if now else "", "waiting": len(plugin.read_aloud.waiting), "on": now is not None,
                        "volume": int(plugin.read_aloud.rule("volume"))},
            "ad": int(left) if left is not None else None, "ad_seconds": ads.seconds, "snoozes": ads.snoozes,
            "ad_problem": ads.problem, "ads_known": twitch is not None and hasattr(twitch, "ads"),
            "marked": [round(self.marked[0]), self.marked[1]] if self.marked else None,
            "rewards": {one["id"]: [bool(one["on"]), one["name"], bool(one.get("bits"))] for one in self._rewards()},
            "timers": {one["id"]: [bool(one["on"]), one["name"], plugin.timers.next(one)] for one in plugin.settings["timers"]},
            "event": {"id": last["id"], "kind": last["kind"], "user": last["user"], "short": last["short"]} if last else None,
            "chat_n": log.rows[-1]["n"] if log.rows else 0, "one": log.one["n"] if log.one is not None else 0,
            "chat_shown": not log.rule("hidden"), "chat_why": log.why_hidden(),
            "told": told if time.time() < until else "", "credits": plugin.credits.obs is not None,
            "requests": bool(self._twitch().settings.get("requests")) if self._twitch() is not None else None,
            "vcam": self._vcam(), "shots": plugin.screenshots.count(),
            "ready": list(plugin.ready.summary()) if plugin.ready.results else None,
            "clip": plugin.break_clips.now["title"] if plugin.break_clips.now else None,
        }

    def _vcam(self):
        """Is the virtual camera of OBS on? None: not known (OBS isn't connected)."""
        effects = self.plugin.effects
        return getattr(effects, "vcam_on", None) if effects is not None and effects.connected else None

    def _rewards(self):
        rewards = self.plugin.rewards_list
        return [one for one in [*rewards.own, *rewards.standard] if one.get("name")]

    # ------------------------------------------------------------ the lists
    def read(self, params):
        """Everything at once: it's small, and the settings of a key and the dials want most of it."""
        plugin = self.plugin
        commands = sorted(dict.fromkeys([one["name"] for one in plugin.settings["commands"] if one.get("name")] + plugin.ours.words()),
                          key=str.casefold)
        keys = [{"id": "cmd:" + name, "name": name, "group": "Commands"} for name in commands]
        keys += [{"id": key, "name": name, "group": "Stream helper"} for key, name in REMOTE_KEYS.items()]
        kinds = list(dict.fromkeys(one["kind"] for one in plugin.event_log.all))
        return {
            "keys": keys, "commands": commands,
            "rewards": [{"id": one["id"], "name": one["name"], "bits": bool(one.get("bits")), "price": one.get("price", 0)}
                        for one in self._rewards()],
            "timers": [{"id": one["id"], "name": one["name"]} for one in plugin.settings["timers"] if one.get("name")],
            "kinds": kinds,
            "events": [{"id": one["id"], "kind": one["kind"], "user": one["user"], "short": one["short"], "text": one["text"],
                        "at": round(one["at"])} for one in plugin.event_log.all[:EVENTS]],
            "chat": [{"n": row["n"], "user": row["user"], "color": row["color"], "text": row["text"][:300]}
                     for row in list(plugin.chat_log.rows)[-CHAT:] if not row["gone"] and row["kind"] == "text"][::-1],
        }

    # ------------------------------------------------------------ doing it
    def act(self, params):
        do = params.get("do")
        if do not in ACTS:
            return {"ok": False, "error": "do: " + ", ".join(ACTS)}
        if do == "here":
            self._seen(str(params.get("kinds") or "").split(","))
            return {"ok": True}
        if do == "key":
            return self._key(str(params.get("key") or ""))
        if do in REMOTE_KEYS:
            return self._key(do)
        return getattr(self, "_" + do)(params)

    def _no(self, error, short=""):
        if short:
            self.told = (short, time.time() + 4)
        return {"ok": False, "error": error}

    def _key(self, key):
        """A key of “Plugin action” (Music Player 1.8), and the keys here that do one thing."""
        plugin = self.plugin
        if key.startswith("cmd:"):
            return self._command({"name": key[4:]})
        elif key == "skipread":
            plugin.read_aloud.skip()
        elif key == "stopread":
            plugin.read_aloud.stop_all()
        elif key == "pause":
            plugin.change(paused=not plugin.settings["paused"])
        elif key == "snooze":
            return self._ad({"how": "snooze"})
        elif key == "shield":
            return self._shield({})
        elif key == "screenshot":
            return self._screenshot({})
        elif key == "vcam":
            return self._vcam_key({})
        elif key == "ready":
            return self._ready({})
        elif key == "nextclip":
            return self._next_clip({})
        elif key == "giveaway":
            problem = plugin.giveaways.next_step()
            if problem:
                self.told = (problem[:40], time.time() + 4)
                return {"ok": False, "error": problem}
        elif key == "patchnotes":
            plugin.patch_notes.post(lambda problem, count: setattr(self, "told", (
                "Nothing new" if problem.startswith("There's nothing") else "No webhook" if problem.startswith("Paste") else
                "Not posted" if problem else f"Posted {count}", time.time() + 4)))
        else:
            return {"ok": False, "error": "that isn't something it can do"}
        return {"ok": True}

    def _command(self, params):
        """As if the streamer typed it in chat, with the text after it."""
        plugin = self.plugin
        name = str(params.get("name") or "").strip()
        word = name.split()[0] if name.split() else ""
        if not word:
            return self._no("which command?")
        if not plugin.connected:
            return self._no("Not connected with Twitch", "Not connected")
        rest = " ".join([*name.split()[1:], str(params.get("text") or "").strip()]).strip()
        twitch, streamer = plugin.twitch, plugin.streamer
        message = {"id": "", "user": streamer, "user_id": "", "login": streamer.casefold(), "roles": {"broadcaster"}, "mod": True,
                   "blocked": False, "reply": None, "text": (word + " " + rest).strip(),
                   "answer": lambda text, way="": twitch.say(text, streamer, "announce" if way == "announce" else "message")}
        plugin.command_typed(word, rest, message)
        return {"ok": True}

    def _screenshot(self, params):
        """As the action “OBS: a screenshot”, by the streamer: kept in Screenshots."""
        def taken(one, problem):
            if one is None:                     # (once it's taken, the key counts it)
                self.api.log(f"screenshot from the Stream Deck: {problem}")
                self.told = ("Not taken", time.time() + 4)
        self.plugin.screenshots.take("", self.plugin.streamer, "Stream Deck", taken)
        return {"ok": True}

    def _vcam_key(self, params):
        effects = self.plugin.effects
        if effects is None or not hasattr(effects, "vcam") or not effects.connected:
            return self._no("OBS isn't connected", "No OBS")
        how = params.get("how") if params.get("how") in ("on", "off") else "toggle"
        effects.vcam(how, lambda problem: problem and setattr(self, "told", ("Didn't work", time.time() + 4)))
        return {"ok": True}

    def _shield(self, params):
        plugin = self.plugin
        if not plugin.connected or not plugin.moderation.can(SHIELD):
            return self._no("Twitch has to allow it first", "Allow it first")
        plugin.moderation.toggle_shield("the Stream Deck")
        return {"ok": True}

    def _ad(self, params):
        plugin, ads = self.plugin, self.plugin.ads
        channel = ads.channel
        if channel is None:
            return self._no("Not connected with Twitch", "Not connected")
        if params.get("how") == "run":
            if not plugin.live:
                return self._no("only while you're live", "Not live")
            if not hasattr(channel, "run_ad"):
                return self._no("needs the plugin Twitch 1.10.3", "Update Twitch")
            try:
                seconds = int(float(params.get("seconds") or 30))
            except ValueError:
                seconds = 30

            def done(about, problem):
                if about is None:
                    self.told = ("Allow it first" if problem == "permission" else "Not now", time.time() + 5)
                    self.api.log(f"an ad from the Stream Deck didn't run: {problem}")
                else:
                    self.told = (f"Ad: {about['seconds']} s", time.time() + 5)
                    ads.next, ads.seconds = 0.0, about["seconds"]
            channel.run_ad(seconds, done)
            return {"ok": True}
        ads.snooze(lambda text: self.api.log(f"snooze, from the Stream Deck: {text}"))
        return {"ok": True}

    def _marker(self, params):
        plugin = self.plugin
        channel = getattr(plugin.twitch, "channel", None)
        if channel is None or not hasattr(channel, "marker"):
            return self._no("Not connected with Twitch (1.10.3)", "Not connected")
        if not plugin.live:
            return self._no("only while you're live", "Not live")

        def done(seconds, problem):
            if seconds is None:
                self.told = ("Allow it first" if problem == "permission" else "Didn't work", time.time() + 5)
            else:
                self.marked = (time.time(), seconds)
        channel.marker(str(params.get("text") or "")[:140], done)
        return {"ok": True}

    def _credits(self, params):
        why = self.plugin.credits.roll()
        if why:
            return self._no(why, "OBS overlay off")
        self.told = ("Rolling", time.time() + 4)
        return {"ok": True}

    def _twitch(self):
        """The plugin Twitch itself (Stream helper has its extras), for its song requests."""
        twitch = getattr(self.plugin.twitch, "plugin", None)
        return twitch if hasattr(twitch, "take_requests") else None

    def _next_clip(self, params):
        """Clips during the break: skip to the next one."""
        clips = self.plugin.break_clips
        if clips.now is None:
            return self._no("no clip plays now", "No clip")
        clips.next()
        return {"ok": True}

    def _ready(self, params):
        """“Ready to go live?”: open the check (it checks again)."""
        self.plugin.ready.show()
        return {"ok": True}

    def _requests(self, params):
        """Song requests (!sr) paused or open again, as !requests off and on."""
        twitch = self._twitch()
        if twitch is None:
            return self._no("the plugin Twitch is off", "Twitch off")
        on = not twitch.settings.get("requests")
        twitch.take_requests(on)
        self.api.flash("Song requests open again" if on else "Song requests paused")
        return {"ok": True}

    def _reward(self, params):
        rewards = self.plugin.rewards_list
        one = rewards.get(str(params.get("id") or ""))
        if one is None:
            return self._no("that reward isn't there any more", "It's gone")
        on = params.get("on")
        rewards.turn(one, not one["on"] if on in (None, "") else str(on).lower() in ("1", "true", "on"))
        return {"ok": True}

    def _timer(self, params):
        plugin = self.plugin
        timer = next((one for one in plugin.settings["timers"] if one["id"] == params.get("id")), None)
        if timer is None:
            return self._no("that timer isn't there any more", "It's gone")
        timer["on"] = not timer["on"]
        plugin.timers.restart(timer)
        plugin.changed()
        return {"ok": True}

    def _replay(self, params):
        """An event once more: by its id, or the last one (of a kind)."""
        events, kind = self.plugin.event_log.all, str(params.get("kind") or "any")
        if params.get("id"):
            one = next((e for e in events if str(e["id"]) == str(params["id"])), None)
        else:
            one = next((e for e in events if kind == "any" or e["kind"] == kind), None)
        if one is None:
            return self._no("nothing like that happened yet", "Nothing yet")
        self.plugin.event_log.show_again(one)
        return {"ok": True}

    def _chatobs(self, params):
        self.plugin.chat_log.show("toggle")
        return {"ok": True}

    def _highlight(self, params):
        log = self.plugin.chat_log
        row = next((row for row in log.rows if str(row["n"]) == str(params.get("n"))), None)
        if row is None:
            return self._no("that message is gone", "It's gone")
        log.show_one(row)
        return {"ok": True}

    def _unhighlight(self, params):
        self.plugin.chat_log.show_one(None)
        return {"ok": True}

    def _thank(self, params):
        plugin = self.plugin
        one = next((e for e in plugin.event_log.all if str(e["id"]) == str(params.get("id"))), None)
        if one is None:
            return self._no("that event is gone", "It's gone")
        if not plugin.connected or not hasattr(plugin.twitch, "say"):
            return self._no("Not connected with Twitch", "Not connected")
        text = str(params.get("text") or "Thank you {user}!").strip()[:400] or "Thank you {user}!"
        plugin.twitch.say(text.replace("{user}", one["user"]), plugin.streamer, "message")
        return {"ok": True}

    def _readvolume(self, params):
        reading = self.plugin.read_aloud
        try:
            change = int(float(params.get("change") or 0))
        except ValueError:
            return self._no("change: a number")
        reading.change_rule("volume", max(0, min(100, int(reading.rule("volume")) + change)))
        return {"ok": True}
