"""What happened on stream: alerts (also those that are off), rewards and sounds, and commands if the user likes. On the page Events
(eventpage.py), in a block for the player's window, and as a list in OBS (the OBS overlay's /events/list).

An event is {"id" (a number), "at" (time.time()), "kind", "user", "user_id", "text" (what happened), "short" (for OBS), "alert" (what
Twitch told, for an alert)}. Kept in the settings ("events", the newest first) when "keep" is ticked.
"""

import time

KEEP = 500
LABELS = {"follow": "Follow", "sub": "Sub", "gift": "Gift", "raid": "Raid", "bits": "Bits", "goal": "Goal", "reward": "Reward",
          "sound": "Sound", "command": "Command", "lol": "League", "hype": "Hype"}
COLORS = {"follow": "#57c98a", "sub": "#f2b84b", "gift": "#b07cff", "raid": "#ff8a5b", "bits": "#5bc8ff", "goal": "#f2b84b",
          "reward": "#5b9bff", "sound": "#ff6ba9", "command": "#9aa3b2", "lol": "#c8a040", "hype": "#ff7a45"}
RULES = {"keep": True, "rewards": True, "commands": False, "obs_most": 5, "obs_look": "list", "obs_title": "Events"}
OBS_MOST = (3, 5, 10)
LOL = {"kill": "lol_kill", "died": "lol_death"}         # a League event ("short") -> its alert: shown only while that's on


def label_of(one):
    """What an event is, for the lists."""
    return "Resub" if one["kind"] == "sub" and (one.get("alert") or {}).get("months", 1) > 1 else LABELS[one["kind"]]


def about_alert(alert):
    """(what happened, the short text for OBS)"""
    kind = alert["kind"]
    tier = f", Tier {alert.get('tier', 1)}" if alert.get("tier", 1) > 1 else ""
    if kind == "follow":
        return "follows you", "follows"
    if kind == "sub":
        months = alert.get("months", 1)
        how, short = (" with Prime", " (Prime)") if alert.get("prime") else ("", "")
        return (f"subs again{how}: {months} months{tier}" if months > 1 else f"subs{how}{tier}"), (f"{months} months" if months > 1 else "new sub") + short
    if kind == "gift":
        number, recipient = alert.get("number", 1), alert.get("recipient") or ""
        if number == 1 and recipient:          # (who got it: the plugin Twitch 1.13.0)
            how = "at random " if alert.get("how") == "random" else ""
            return f"gives a sub {how}to {recipient}{tier}", f"→ {recipient}"
        return f"gives {number} sub{'s' * (number != 1)}{tier}", f"× {number}"
    if kind == "raid":
        return f"raids with {alert.get('number', 0)} viewers", f"+{alert.get('number', 0)}"
    if kind == "bits":
        message = alert.get("message", "")
        return f"{alert.get('bits', 0)} Bits" + (f": “{message[:120]}”" if message else ""), f"{alert.get('bits', 0)} Bits"
    return f"goal reached: {alert.get('goal', '')}", alert.get("goal", "")[:40]


class Events:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        settings = plugin.settings
        settings["event_rules"] = {**RULES, **settings["event_rules"]}
        self.all = settings["events"] if self.rule("keep") else []
        self._number = max((one["id"] for one in self.all), default=0)
        self._shown = None              # what OBS has
        self._lol = None                # (the alerts aren't there yet)

    def rule(self, name):
        return self.plugin.settings["event_rules"][name]

    def change_rule(self, name, value):
        self.plugin.settings["event_rules"][name] = value
        if name == "keep":
            self.plugin.settings["events"] = self.all if value else []
        self.changed()

    # ------------------------------------------------------------ what's shown
    def _lol_on(self):
        alerts = getattr(self.plugin, "alert_list", None)
        return {short: bool(alerts.get(kind)["on"]) for short, kind in LOL.items()} if alerts is not None else {}

    @property
    def shown(self):
        """All, but a League event only while its alert is on (they're kept: turned on again, they're back)."""
        if self._lol is None:
            self._lol = self._lol_on()
        lol = self._lol
        return [one for one in self.all if one["kind"] != "lol" or lol.get(one["short"], True)]

    def look_again(self):
        """After a change in the settings: was a League alert turned on or off?"""
        now = self._lol_on()
        if now != self._lol:
            self._lol = now
            self.changed()

    # ------------------------------------------------------------ what happened
    def add(self, kind, user, text, short="", user_id="", alert=None):
        if kind in ("reward", "sound") and not self.rule("rewards") or kind == "command" and not self.rule("commands"):
            return
        self._number += 1
        self.all.insert(0, {"id": self._number, "at": time.time(), "kind": kind, "user": str(user), "user_id": str(user_id),
                            "text": str(text)[:200], "short": str(short or text)[:60], **({"alert": dict(alert)} if alert else {})})
        del self.all[KEEP:]
        self.changed()

    def alert(self, alert):
        if alert["kind"] == "sub" and alert.get("gift"):
            return                      # (the gift itself is there)
        text, short = about_alert(alert)
        self.add(alert["kind"], alert["user"] or "Someone", text, short, alert.get("user_id", ""), alert)

    def empty(self):
        self.all.clear()
        self.changed()

    def changed(self):
        if self.rule("keep"):
            self.plugin.save_soon()
        page = self.plugin.page
        if page is not None:
            page.events_changed()
        self.to_obs()

    def command(self, word, rest, user, values=None):
        """A command of ours or of another plugin worked; a sound of Sound effects is a sound."""
        sound = (values or {}).get("sound")
        if sound:
            self.add("sound", user, f"played {sound} with {word}", sound)
        else:
            self.add("command", user, f"{word} {rest}".strip(), word)

    def reward(self, user, name, price, bits=False, sound=""):
        points = "Bits" if bits else getattr(self.plugin.twitch, "points_name", lambda: "")() or "points"
        if sound:
            self.add("sound", user, f"played {sound} with “{name}”", sound)
        else:
            self.add("reward", user, f"{name} ({price} {points})", name)

    # ------------------------------------------------------------ again
    def show_again(self, one):
        """Its alert once more, also for one that was off."""
        alerts = self.plugin.alert_list
        if "alert" in one:
            alerts.again(one["alert"])
            return
        obs = alerts.obs
        if obs is not None:
            obs.show(label_of(one), "{user}: " + one["text"], one["user"], "★", seconds=5, variation="card", kind=one["kind"])

    def shoutout(self, one, done):
        """done(problem) ("" when it worked)."""
        channel = getattr(self.plugin.twitch, "channel", None)
        if channel is None or not one.get("user_id"):
            done("Twitch isn't connected.")
            return
        self.plugin.shout_clips.shout_id(one["user_id"], one.get("user", ""), "events")
        channel.shoutout(one["user_id"], lambda answer, problem: done("Twitch has to allow shoutouts first (the page Alerts, “Allow…”)."
                                                                      if problem == "permission" else problem and "That didn't work: "
                                                                      "Twitch allows one shoutout each 2 minutes, and the same channel once an hour." or ""))

    # ------------------------------------------------------------ in OBS
    @property
    def obs(self):
        found = self.api.shared("obs", "event_list")
        return found if hasattr(found, "set") else None

    def to_obs(self):
        obs = self.obs
        if obs is None:
            return
        most = self.rule("obs_most")
        rows = [{"id": one["id"], "kind": one["kind"], "label": label_of(one), "user": one["user"], "text": one["short"]}
                for one in self.shown if one["kind"] != "command"][:most]
        look, title = self.rule("obs_look"), self.rule("obs_title")
        now = (id(obs), most, look, title, [row["id"] for row in rows])
        if now != self._shown:
            self._shown = now
            if hasattr(obs, "looks"):
                obs.set(rows, title, most, look)
            else:                       # (an older OBS overlay)
                obs.set(rows, title, most)
