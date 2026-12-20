"""Alerts: a follow, sub, gifted subs, a raid, Bits or a reached goal, which the plugin Twitch hears (see its chat.py, alert_of). They're
shown in the OBS overlay's own source for them (/events), with a sound of Sound effects, and then the rest of their list happens,
like that of a command.

An alert is an item (see actions.py) in the settings ("alerts": {kind: item}) with "on", "look" (a variation of the OBS overlay),
"text" (under the title, with {words}), "sound" (of Sound effects: sound:id, group:name or all; "find:Name" until the sound
with that name is found; "" none), "least" (months, subs, Bits or viewers; 0: always), "again" (subs: also resubs) and
"shoutout" (raids). Its "do" is what happens after the alert. {last.follower} and the like are in "last_alerts".
"""

import copy
import time

from .actions import Run, new_item
from .words import fill

KINDS = {"follow": "A new follower", "sub": "A sub", "gift": "Gifted subs", "raid": "A raid", "bits": "Bits in chat",
         "goal": "The goal is reached"}
TITLES = {"follow": "New follower", "sub": "New sub", "gift": "Gifted subs", "raid": "Raid", "bits": "Bits", "goal": "Goal reached"}
ICONS = {"follow": "♥", "sub": "★", "gift": "🎁", "raid": "⚑", "bits": "◆", "goal": "✓"}
STANDARD = {
    "follow": {"look": "card", "text": "{user} is here!", "sound": "find:Coin"},
    "sub": {"look": "unlocked", "text": "{user}: {months} months", "sound": "find:Level up", "again": True},
    "gift": {"look": "banner", "text": "{user} gives {number}!", "sound": "find:Applause"},
    "raid": {"look": "letters", "text": "{user} + {number}", "sound": "find:Golden fanfare", "shoutout": False},
    "bits": {"look": "card", "text": "{user}: {bits} Bits", "sound": "find:Coin", "least": 50},
    "goal": {"look": "banner", "text": "{goal}!", "sound": "find:Cheering", "on": False},
}
LEAST = {"sub": "months", "gift": "subs", "bits": "Bits", "raid": "viewers"}   # what "least" counts
AMOUNT = {"sub": "months", "gift": "number", "bits": "bits", "raid": "number"}
BIGGEST_FIRST = {"raid": 5, "goal": 4, "gift": 3, "bits": 2, "sub": 1, "follow": 0}
RULES = {"one_by_one": True, "together": True, "softer": True, "hold_break": True, "automod": True, "sounds_here": False}
# What Twitch has to allow (see the plugin Twitch's account.py): raids need nothing.
SCOPES = {"follow": ("moderator:read:followers",), "sub": ("channel:read:subscriptions",), "gift": ("channel:read:subscriptions",),
          "bits": ("bits:read",), "goal": ("channel:read:goals",)}
SHOUTOUTS, AUTOMOD = "moderator:manage:shoutouts", "moderation:read"
LAST = [("last.follower", "who followed last"), ("last.sub", "who subbed last"), ("last.gift", "who gave subs last"),
        ("last.raid", "who raided last"), ("last.bits", "who gave Bits last"), ("last.bits_amount", "how many Bits that was")]
WORDS = {"follow": [("user", "who followed")],
         "sub": [("user", "who subbed"), ("months", "how many months, all together"), ("tier", "1, 2 or 3"), ("message", "what they wrote with it")],
         "gift": [("user", "who gave them (“Someone” if nobody may know)"), ("number", "how many subs"), ("tier", "1, 2 or 3")],
         "raid": [("user", "who raided"), ("number", "how many viewers came along")],
         "bits": [("user", "who gave them"), ("bits", "how many Bits"), ("message", "what they wrote with it")],
         "goal": [("goal", "what the goal was"), ("number", "the number it had to reach")]}
EXAMPLE = {"months": 3, "tier": 1, "number": 5, "bits": 100, "message": "Hello!", "goal": "100 followers", "gift": False}
SECONDS = 6                     # that an alert is shown
GAP = 1.0                       # seconds between two
SOFTER = 0.4                    # of the music meanwhile
TOGETHER = 120                  # seconds after a raid in which follows count as part of it
ANONYMOUS = "Someone"
MOST_WAITING = 100


def new_alert(kind):
    return new_item(**{"id": "alert:" + kind, "name": KINDS[kind], "kind": kind, "on": True, "look": "card", "text": "", "sound": "",
                       "least": 0, "again": True, "shoutout": False, **STANDARD[kind]})


class Alerts:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self.waiting = []               # what Twitch told, and isn't shown yet
        self._busy = self._softer = False
        self._raid_at = 0.0
        settings = plugin.settings
        settings["alerts"] = {kind: {**new_alert(kind), **settings["alerts"].get(kind, {}), "id": "alert:" + kind, "kind": kind}
                              for kind in KINDS}
        settings["alert_rules"] = {**RULES, **settings["alert_rules"]}

    # ------------------------------------------------------------ the settings
    @property
    def all(self):
        return self.plugin.settings["alerts"]

    def get(self, kind):
        return self.all[kind]

    def rule(self, name):
        return self.plugin.settings["alert_rules"][name]

    def change_rule(self, name, value):
        self.plugin.settings["alert_rules"][name] = value
        self.plugin.save()
        self.look_again()

    def change(self, kind, values):
        self.all[kind] = {**self.all[kind], **values}
        self.plugin.changed()
        self.plugin.needs_changed()
        self.wanted_changed()

    def reset(self, kind):
        self.all[kind] = new_alert(kind)
        self.plugin.changed()
        self.wanted_changed()

    def wanted(self):
        """The kinds that are on, for the plugin Twitch."""
        return [kind for kind, one in self.all.items() if one["on"]]

    def wanted_changed(self):
        twitch = self.plugin.twitch
        if hasattr(twitch, "alerts_changed"):
            twitch.alerts_changed()

    def needs(self):
        on = self.wanted()
        return {scope for kind in on for scope in SCOPES.get(kind, ())} | \
            ({SHOUTOUTS} if "raid" in on and self.get("raid")["shoutout"] else set()) | ({AUTOMOD} if on and self.rule("automod") else set())

    def missing(self, kind):
        """What Twitch has to allow first, as a text, or ""."""
        can = getattr(self.plugin.twitch, "can", None)
        if can is None:
            return ""
        return "Twitch has to allow it first" if not all(can(scope) for scope in SCOPES.get(kind, ())) else ""

    # ------------------------------------------------------------ the other plugins
    @property
    def obs(self):
        """The OBS overlay's own source for these, or None."""
        events = self.api.shared("obs", "events")
        return events if hasattr(events, "variations") else None

    def looks(self):
        obs = self.obs
        return dict(obs.variations) if obs is not None else {"card": "Card"}

    def sounds(self):
        player = self.plugin.player
        return {"": "No sound", **(player.plays() if player is not None else {})}

    def sound_of(self, one):
        """What plays: sound:id and so on, or ""."""
        sound = one["sound"]
        if not sound.startswith("find:"):
            return sound
        player, name = self.plugin.player, sound[5:].casefold()
        found = [s for s in player.sounds() if s["name"].casefold() == name] if player is not None else []
        return "sound:" + found[0]["id"] if found else ""

    def look_again(self):
        """(Every second.) Are the sounds of Sound effects shown here too?"""
        alerts, events = self.plugin.obs_alerts, self.obs
        if alerts is not None and hasattr(alerts, "send_to"):
            to = events if events is not None and self.rule("sounds_here") else None
            if alerts.send_to is not to:
                alerts.send_to = to
        if self.waiting and not self._busy:
            self._next()

    def close(self):
        alerts = self.plugin.obs_alerts
        if alerts is not None and getattr(alerts, "send_to", None) is not None:
            alerts.send_to = None
        if self._softer:
            self.api.set_level(1)

    # ------------------------------------------------------------ {last.…}
    def last(self, name):
        return self.plugin.settings["last_alerts"].get(name.casefold().removeprefix("last."), "")

    def _remember(self, about):
        kind, last = about["kind"], self.plugin.settings["last_alerts"]
        if kind in ("follow", "gift", "raid", "bits") and about["user"]:
            last["follower" if kind == "follow" else kind] = about["user"]
        if kind == "sub" and not about.get("gift"):
            last["sub"] = about["user"]
        if kind == "bits":
            last["bits_amount"] = str(about["bits"])
        self.plugin.save_soon()

    # ------------------------------------------------------------ one happened
    def heard(self, about):
        kind = about.get("kind")
        if kind not in KINDS:
            return
        self._remember(about)
        self.plugin.event_log.alert(about)
        one, now = self.get(kind), time.time()
        if kind == "raid":
            self._raid_at = now
        if not one["on"]:
            return
        if kind == "sub" and (about.get("gift") and self.rule("together") and self.get("gift")["on"] or about["months"] > 1 and not one["again"]):
            return
        if kind == "follow" and self.rule("together") and now - self._raid_at < TOGETHER:
            return
        if kind in LEAST and one["least"] and about.get(AMOUNT[kind], 0) < one["least"]:
            return
        if len(self.waiting) < MOST_WAITING:
            self.waiting.append(about)
        self._next()

    def again(self, about):
        """From the list of events: once more, also if it's off."""
        if len(self.waiting) < MOST_WAITING:
            self.waiting.append(dict(about))
        self._next()

    def try_it(self, kind, item=None, told=lambda text: None):
        """From the page or the window: with the streamer's name, and {last.…} stays."""
        about = {**EXAMPLE, "kind": kind, "user": self.plugin.streamer, "user_id": ""}
        self.show(about, item or self.get(kind), told, test=True)

    def _next(self):
        if self._busy:
            return
        if not self.waiting:
            if self._softer:
                self._softer = False
                self.api.set_level(1)
            return
        if self.rule("hold_break") and (self.api.on_break is not None or self.api.starting_soon is not None):
            return                      # (look_again tries again)
        if self.rule("one_by_one"):
            self.waiting.sort(key=lambda a: (BIGGEST_FIRST[a["kind"]], a.get(AMOUNT.get(a["kind"], ""), 0)), reverse=True)
        about = self.waiting.pop(0)
        if self.rule("one_by_one"):
            self._busy = True
            self.api.after(int((SECONDS + GAP) * 1000), self._done)
        self.show(about, self.get(about["kind"]))
        if not self.rule("one_by_one"):
            self._next()

    def _done(self):
        self._busy = False
        self._next()

    def show(self, about, one, told=lambda text: None, test=False):
        """The alert, its sound, and then what else happens."""
        twitch = self.plugin.twitch
        channel = getattr(twitch, "channel", None)
        if self.rule("automod") and about["user"] and channel is not None and not test and twitch.can(AUTOMOD):
            def checked(answer, problem):
                self._show(about if problem or not answer or answer[0] else {**about, "user": ANONYMOUS}, one, told, test)
            channel.automod_allows([about["user"]], checked)
        else:
            self._show(about, one, told, test)

    def _show(self, about, one, told, test):
        kind, user = about["kind"], about["user"] or ANONYMOUS
        values = {"user": user, **{key: str(about.get(key, "")) for key in ("months", "tier", "number", "bits", "message", "goal")}}
        if self.rule("softer") and not test and not self._softer and self.rule("one_by_one"):
            self._softer = True
            self.api.set_level(SOFTER)
        obs = self.obs
        if obs is None:
            told("No alert: the plugin OBS overlay isn't on, or it's older than 1.6.0.")
        else:
            if test and not obs.watched:
                told("The alert isn't seen: its source (/events) isn't in the scene that's open in OBS.")
            look = one["look"] if one["look"] in obs.variations else "card"
            obs.show(TITLES[kind], fill(one["text"], {**values, "user": "{user}"})[:150], user, ICONS[kind], seconds=SECONDS,
                     variation=look, kind=kind, bits=about.get("bits", 0) if kind == "bits" else 0, show_bits=False)
        sound, player = self.sound_of(one), self.plugin.player
        if sound and player is not None:
            if not player.play(sound, user):
                told("That sound can't play now.")
        elif one["sound"] and player is None:
            told("No sound: the plugin Sound effects isn't on.")
        if kind == "raid" and one["shoutout"] and about.get("user_id") and getattr(self.plugin.twitch, "channel", None) is not None:
            self.plugin.twitch.channel.shoutout(about["user_id"], lambda answer, problem: problem and self.api.log(f"Shoutout: {problem}"))
        elif kind == "raid" and one["shoutout"] and test:
            told("A shoutout goes to who raided.")
        if one["do"]:
            run = Run(self.plugin, copy.deepcopy(one) if test else one, user, about.get("message", ""), test=test, told=told,
                      values=values, paid=True)
            run.start()
