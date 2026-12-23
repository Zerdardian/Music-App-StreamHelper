"""The credits at the end of a stream, in OBS (the OBS overlay's /credits, see its credits.py): the songs of this stream (streamlog.py)
and who followed, subbed, raided and gave Bits (events.py), and if wanted the mods and everybody who chatted. The page Credits
(creditspage.py) has the choices; !credits, a Stream Deck key or the button there rolls them."""

KEEP_CHATTERS = 2000            # names of one stream
AGAIN = 5000                    # ms: what's in them is sent to OBS again
RULES = {"look": "roll", "speed": "normal", "start": "shown", "title": "Thanks for watching!",
         "songs": True, "for": True, "follow": True, "sub": True, "raid": True, "bits": True, "mods": False, "chat": False}
PARTS = (("follow", "New followers"), ("sub", "Subs"), ("raid", "Raided by"), ("bits", "Bits"), ("mods", "Mods"), ("chat", "In chat"))


class Credits:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self._sent, self._closed = None, False
        self.api.after(AGAIN, self._tick)

    def close(self):
        self._closed = True

    # ------------------------------------------------------------ the rules
    def rule(self, name):
        return {**RULES, **self.plugin.settings.get("credits", {})}[name]

    def change_rule(self, name, value):
        self.plugin.settings["credits"] = {**RULES, **self.plugin.settings.get("credits", {}), name: value}
        self.plugin.save()
        self.to_obs()

    @property
    def obs(self):
        found = self.api.shared("obs", "credits")
        return found if hasattr(found, "roll") else None

    # ------------------------------------------------------------ who was there
    def seen(self, message, ours):
        """A message in chat (not from another chat of Stream Together)."""
        stream = self.plugin.stream_log.current
        if ours or stream is None or message.get("from") or not message.get("user"):
            return
        people = stream.setdefault("people", {"chat": [], "mods": []})
        name = message["user"]
        if name not in people["chat"] and len(people["chat"]) < KEEP_CHATTERS:
            people["chat"].append(name)
        if (message.get("mod") or "moderator" in message.get("roles", ())) and name not in people["mods"]:
            people["mods"].append(name)

    # ------------------------------------------------------------ what's in them
    def stream(self):
        """The stream that's on, or else the last one."""
        log = self.plugin.stream_log
        return log.current or (log.streams[0] if log.streams else None)

    def data(self):
        stream, log = self.stream(), self.plugin.stream_log
        if stream is None:
            return {"sections": [], "songs": []}
        start, end = stream["live"] or stream["began"], stream["ended"] or float("inf")
        events = [one for one in reversed(self.plugin.event_log.all) if start <= one["at"] <= end]
        found = {key: [] for key, _ in PARTS}
        bits = {}
        for one in events:
            kind, user, alert = one["kind"], one["user"], one.get("alert") or {}
            if kind == "follow" and user not in found["follow"]:
                found["follow"].append(user)
            elif kind == "sub":
                months = alert.get("months", 1)
                found["sub"].append(f"{user} ({months} months)" if months > 1 else user)
            elif kind == "gift":
                n = alert.get("number", 1)
                found["sub"].append(f"{user} (gave {n} sub{'s' * (n != 1)})")
            elif kind == "raid":
                found["raid"].append(f"{user} with {alert.get('number', 0)}")
            elif kind == "bits":
                bits[user] = bits.get(user, 0) + alert.get("bits", 0)
        found["bits"] = [f"{user} ({n:,} Bits)" for user, n in sorted(bits.items(), key=lambda kv: -kv[1])]
        people = stream.get("people", {})
        found["mods"], found["chat"] = list(people.get("mods", [])), list(people.get("chat", []))
        sections = [{"key": key, "name": name, "items": found[key]} for key, name in PARTS if self.rule(key) and found[key]]
        songs = [{"path": s["path"], "title": s["title"], "artist": s["artist"], "for": s["by"] if self.rule("for") else ""}
                 for s in log.songs(stream)] if self.rule("songs") else []
        return {"sections": sections, "songs": songs}

    def look(self):
        return {key: self.rule(key) for key in ("look", "speed", "start", "title")}

    # ------------------------------------------------------------ to OBS
    def _tick(self):
        if not self._closed:
            self.to_obs()
            self.api.after(AGAIN, self._tick)

    def to_obs(self):
        obs = self.obs
        if obs is None:
            return
        now = (self.data(), self.look())
        if now != self._sent:
            self._sent = now
            obs.set(*now)

    def roll(self):
        """Roll them now. Returns "" or why not."""
        obs = self.obs
        if obs is None:
            return "Turn on the plugin OBS overlay (1.8.0 or newer) to show the credits on your stream."
        self._sent = None
        self.to_obs()
        obs.roll()
        return ""
