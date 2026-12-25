"""Alerts: a follow, sub, gifted subs, a raid, Bits or a reached goal, which the plugin Twitch hears (see its chat.py, alert_of). They're
shown in the OBS overlay's own source for them (/events), with a sound of Sound effects, and then the rest of their list happens,
like that of a command.

An alert is an item (see actions.py) in the settings ("alerts": {kind: item}) with "on", "look" (a variation of the OBS overlay),
"text" (under the title, with {words}), "tint" (the colour of the Spire card), "picture" (the viewer's profile picture from Twitch
instead of the sign; not for a goal, which has no viewer), "try" (what Try uses: see TRY), "sound" (of Sound effects: sound:id, group:name or all; "find:Name" until the sound
with that name is found; "" none), "least" (months, subs, Bits or viewers; 0: always) and "shoutout" (raids). A sub of
Twitch is two kinds here: a new one ("sub") and a resub ("resub", see key_of). Its "do" is what happens after the alert. {last.follower} and the like are in "last_alerts".

League of Legends ("lol_…", see LOL and lolgame.py) isn't from Twitch either: the game on this PC tells it. Like "first", only its "do".
A first-time chatter ("first") isn't from Twitch: the chat (chatlog.py) knows who said something before. It has no alert on stream of its own
(only its "do", which can have one), and is shown right away, not after the others. More of it: "live_only" (only while streaming), "not_names"
(not for "Never these names" of the chat), "not_held" (not when AutoMod held the message), "back" (also for somebody who comes back after
"back_days" days) and "back_say" (what's said to them then: {"texts", "way", "pick"}, as the action say).
"""

import copy
import time

from .actions import say
import urllib.request

from .actions import Run, new_item
from .words import fill

KINDS = {"follow": "A new follower", "sub": "A new sub", "resub": "A resub", "gift": "Gifted subs", "raid": "A raid", "bits": "Bits in chat",
         "goal": "The goal is reached", "first": "First-time chatter"}
LOL = {"lol_start": ("A game starts", ""), "lol_kill": ("Kill", "you get a kill"), "lol_multi": ("Double, triple, quadra kill", ""),
       "lol_penta": ("Pentakill", ""), "lol_death": ("You died", ""), "lol_first": ("First blood", "you or your team"),
       "lol_objective": ("Dragon, Baron, Herald", "your team"), "lol_ace": ("Ace", "your team"), "lol_win": ("Victory", ""),
       "lol_lose": ("Defeat", ""), "lol_end": ("A game ends", "also a remake")}
KINDS.update({kind: name for kind, (name, _) in LOL.items()})
TITLES = {"follow": "New follower", "sub": "New sub", "resub": "Resub", "gift": "Gifted subs", "raid": "Raid", "bits": "Bits", "goal": "Goal reached", "first": "First message"}
ICONS = {"follow": "♥", "sub": "★", "resub": "★", "gift": "🎁", "raid": "⚑", "bits": "◆", "goal": "✓", "first": "✦"}
STANDARD = {
    "follow": {"look": "card", "text": "{user} is here!", "sound": "find:Coin", "tint": "green"},
    "sub": {"look": "unlocked", "text": "{user} is a sub now!", "sound": "find:Level up", "tint": "red"},
    "resub": {"look": "unlocked", "text": "{user}: {months} months", "sound": "find:Level up", "tint": "red"},
    "gift": {"look": "banner", "text": "{user} gives {number}!", "sound": "find:Applause", "tint": "purple"},
    "raid": {"look": "letters", "text": "{user} + {number}", "sound": "find:Golden fanfare", "shoutout": False, "tint": "orange"},
    "bits": {"look": "card", "text": "{user}: {bits} Bits", "sound": "find:Coin", "least": 50, "tint": "blue"},
    "goal": {"look": "banner", "text": "{goal}!", "sound": "find:Cheering", "on": False, "tint": "red"},
    "first": {"look": "card", "text": "{user} is new here!", "sound": "", "on": False, "tint": "green",
              "do": [{**say("Welcome to the stream, {user}! Glad you're here.", "Hey {user}, welcome! Grab a seat.", way="reply"), "pick": "random"}],
              "live_only": True, "not_names": True, "not_held": True, "back": False, "back_days": 7,
              "back_say": {"texts": ["Welcome back, {user}! Long time no see."], "way": "reply", "pick": "random"}},
    **{kind: {"on": False, "picture": False, "do": []} for kind in LOL},
}
STANDARD["lol_penta"]["do"] = [say("{lol.champion} just got a PENTAKILL!")]
STANDARD["lol_win"]["do"] = [say("GG! Victory with {lol.champion}: {lol.kda}.")]
STANDARD["lol_lose"]["do"] = [say("GG, that one's lost. {lol.kda} with {lol.champion}.")]
# The Spire card: the name is on its banner, so the standard texts are made for a card (an own text stays as it is).
CARD_TEXT = {"follow": "Followed you.", "sub": "Subscribed.", "resub": "Subscribed for {months} months.", "gift": "Gifted {number} subs.",
             "raid": "Raided with {number} viewers.", "bits": "Cheered {bits} Bits.", "goal": "{goal}!", "first": "Said hello for the first time."}
PLATES = {"follow": "Follow", "sub": "Sub", "resub": "Sub", "gift": "Gift", "raid": "Raid", "bits": "Bits", "goal": "Goal", "first": "Hello"}
TINTS = {"red": "Red", "green": "Green", "blue": "Blue", "purple": "Purple", "orange": "Orange"}
# What Try uses: (key, its name, quick numbers); "user" "" is you.
TRY = {"follow": [("user", "Name", ())],
       "sub": [("user", "Name", ()), ("tier", "Tier", ()), ("message", "Message", ())],
       "resub": [("user", "Name", ()), ("months", "Months", (2, 6, 12, 24)), ("tier", "Tier", ()), ("message", "Message", ())],
       "gift": [("user", "Name", ()), ("number", "Subs", (1, 5, 10, 50)), ("tier", "Tier", ())],
       "raid": [("user", "Name", ()), ("number", "Viewers", (3, 42, 150, 1000))],
       "bits": [("user", "Name", ()), ("bits", "Bits", (50, 100, 1000, 10000)), ("message", "Message", ())],
       "goal": [("goal", "Goal", ()), ("number", "Number", (100, 500))],
       "first": [("user", "Name", ()), ("message", "Message", ())],
       **{kind: [] for kind in LOL}}
PICTURE_WAIT = 3000             # ms that an alert waits for the viewer's picture
BIGGEST_PICTURE = 400_000
MOST_PICTURES = 60
LEAST = {"resub": "months", "gift": "subs", "bits": "Bits", "raid": "viewers"}   # what "least" counts
AMOUNT = {"resub": "months", "gift": "number", "bits": "bits", "raid": "number"}
BIGGEST_FIRST = {"raid": 5, "goal": 4, "gift": 3, "bits": 2, "resub": 1, "sub": 1, "follow": 0, "first": 0, **{kind: 0 for kind in LOL}}
RULES = {"one_by_one": True, "together": True, "softer": True, "hold_break": True, "automod": True, "sounds_here": False}
# What Twitch has to allow (see the plugin Twitch's account.py): raids need nothing.
SCOPES = {"follow": ("moderator:read:followers",), "sub": ("channel:read:subscriptions",), "resub": ("channel:read:subscriptions",), "gift": ("channel:read:subscriptions",),
          "bits": ("bits:read",), "goal": ("channel:read:goals",)}
SHOUTOUTS, AUTOMOD = "moderator:manage:shoutouts", "moderation:read"
LAST = [("last.follower", "who followed last"), ("last.sub", "who subbed last"), ("last.gift", "who gave subs last"),
        ("last.raid", "who raided last"), ("last.bits", "who gave Bits last"), ("last.bits_amount", "how many Bits that was")]
PLAN = ("plan", "Prime, Tier 1, Tier 2 or Tier 3")
WORDS = {"follow": [("user", "who followed")],
         "sub": [("user", "who subbed"), PLAN, ("tier", "1, 2 or 3"), ("message", "what they wrote with it")],
         "resub": [("user", "who subbed"), ("months", "how many months, all together"), PLAN, ("tier", "1, 2 or 3"), ("message", "what they wrote with it")],
         "gift": [("user", "who gave them (“Someone” if nobody may know)"), ("number", "how many subs"), ("tier", "1, 2 or 3")],
         "raid": [("user", "who raided"), ("number", "how many viewers came along")],
         "bits": [("user", "who gave them"), ("bits", "how many Bits"), ("message", "what they wrote with it")],
         "goal": [("goal", "what the goal was"), ("number", "the number it had to reach")],
         "first": [("user", "who said it"), ("message", "their message"), ("days", "how many days they were away (0: the first time)")],
         **{kind: [] for kind in LOL}}        # (League: its {lol.…} words)
# Made up, for Try of League.
LOL_EXAMPLE = {"champion": "Ahri", "kills": "7", "deaths": "2", "assists": "9", "time": "24 minutes", "result": "Victory", "victim": "Garen",
               "killer": "Zed", "streak": "a triple kill", "objective": "Baron"}
EXAMPLE = {"user": "", "months": 3, "tier": 1, "number": 5, "bits": 100, "message": "Hello!", "goal": "100 followers", "gift": False}
SECONDS = 6                     # that an alert is shown
GAP = 1.0                       # seconds between two
SOFTER = 0.4                    # of the music meanwhile
TOGETHER = 120                  # seconds after a raid in which follows count as part of it
ANONYMOUS = "Someone"
MOST_WAITING = 100
CHATTER_WAIT = 1500             # ms before a first message counts: the moderation may take it away first
BACK_DAYS = (1, 3, 7, 14, 30, 60)
OWN_KINDS = ("first", *LOL)     # not from Twitch


def new_alert(kind):
    return new_item(**{"id": "alert:" + kind, "name": KINDS[kind], "kind": kind, "on": True, "look": "card", "text": "", "sound": "",
                       "least": 0, "shoutout": False, "tint": "red", "picture": kind != "goal", "try": dict(EXAMPLE), **copy.deepcopy(STANDARD[kind])})


def key_of(about):
    """Which alert it is, of KINDS: for Twitch a resub is a sub as well."""
    return "resub" if about["kind"] == "sub" and about.get("months", 1) > 1 else about["kind"]


def apart(saved):
    """(A new sub and a resub were one alert, with a tick "again".)"""
    was = saved.get("sub")
    if not was or "resub" in saved or "again" not in was:
        return saved
    again, new = {**was, "on": was.get("on", True) and was["again"]}, {**was, "least": 0}
    for one in (again, new):
        one.pop("again")
        one.pop("name", None)
    if new.get("text") == STANDARD["resub"]["text"]:
        new.pop("text")
    if was.get("least", 0) > 1:
        new["on"] = False               # (it was only for many months)
    return {**saved, "sub": new, "resub": again}


class Alerts:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self.waiting = []               # what Twitch told, and isn't shown yet
        self._busy = self._softer = False
        self._raid_at = 0.0
        self._pictures = {}             # name -> (bytes, kind) or None
        settings = plugin.settings
        # (The picture was one tick for all alerts on the page Alerts: each has its own now, as that one was.)
        was = settings["alert_rules"].pop("pictures", True)
        settings["alerts"] = apart(settings["alerts"])
        settings["alerts"] = {kind: {**new_alert(kind), **({} if was else {"picture": False}), **settings["alerts"].get(kind, {}),
                                     "id": "alert:" + kind, "kind": kind} for kind in KINDS}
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
        return list(dict.fromkeys("sub" if kind == "resub" else kind for kind, one in self.all.items() if one["on"] and kind not in OWN_KINDS))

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
            self.plugin.soften("alert", 1)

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
        key = key_of(about)
        one, now = self.get(key), time.time()
        if kind == "raid":
            self._raid_at = now
        if not one["on"]:
            return
        if kind == "sub" and about.get("gift") and self.rule("together") and self.get("gift")["on"]:
            return
        if kind == "follow" and self.rule("together") and now - self._raid_at < TOGETHER:
            return
        if key in LEAST and one["least"] and about.get(AMOUNT[key], 0) < one["least"]:
            return
        if len(self.waiting) < MOST_WAITING:
            self.waiting.append(about)
        self._next()

    def chatter(self, row, away):
        """From the chat: a first message (row["first"]), or one after so many seconds away (0: not known)."""
        one = self.get("first")
        if not one["on"] or "broadcaster" in row["roles"] or not row["first"] and not (one["back"] and away >= one["back_days"] * 86400):
            return
        self.api.after(CHATTER_WAIT, lambda: self._chatter(row, 0 if row["first"] else away // 86400))

    def _chatter(self, row, days):
        one, log = self.get("first"), self.plugin.chat_log
        names = {name.strip().lstrip("@").casefold() for name in log.rule("names")}
        if row["gone"] or one["live_only"] and not self.plugin.live or one["not_names"] and row["login"].casefold() in names or \
                one["not_held"] and row["user_id"] and self.plugin.moderation.was_held(row["user_id"]):
            return
        self.welcome(row, days)

    def welcome(self, row, days, told=lambda text: None, test=False, item=None):
        """What happens for them: the list of the alert, or for who's back, what it says then."""
        one = item or self.get("first")
        values = {"user": row["user"], "message": row["text"], "days": str(days)}
        if days:
            back = {**say(*one["back_say"]["texts"], way=one["back_say"]["way"]), "pick": one["back_say"].get("pick", "random")}
            one = {**one, "id": one["id"] + ":back", "do": [back] if back["texts"] else []}
        if not one["do"]:
            told("Nothing happens: there's nothing in its list.")
            return
        twitch = self.plugin.twitch

        def answer(text, way):
            if twitch is None:
                return
            if way == "reply" and row["id"]:
                try:
                    twitch.say(text, row["user"], "message", everywhere=False, reply_to=row["id"])
                except TypeError:               # (the plugin Twitch before 1.10.2)
                    twitch.say(text, row["user"], "mention", everywhere=False)
            else:
                twitch.say(text, row["user"], "announce" if way == "announce" else "mention" if way == "reply" else "message", everywhere=False)
        run = Run(self.plugin, copy.deepcopy(one) if test else one, row["user"], row["text"], answer=answer, test=test, told=told, values=values,
                  roles=row["roles"])
        run.in_chat, run.mid, run.user_id = True, row["id"], row["user_id"]
        run.start()

    # ------------------------------------------------------------ League of Legends (lolgame.py)
    @staticmethod
    def lol_kinds():
        return list(LOL)

    def lol_seen(self):
        """A game was seen here: from now on the page shows the alerts of League."""
        if not self.plugin.settings.get("lol_seen"):
            self.plugin.settings["lol_seen"] = True
            self.plugin.changed()

    def lol(self, kind, values, told=lambda text: None, test=False, item=None):
        """Its list, with the {lol.…} words as the game tells them (values: already given to league.heard_game)."""
        one = item or self.get(kind)
        if not test and not one["on"]:
            return
        if not one["do"]:
            told("Nothing happens: there's nothing in its list.")
            return
        streamer = self.plugin.streamer
        run = Run(self.plugin, copy.deepcopy(one) if test else one, streamer, "", test=test, told=told, values={"user": streamer})
        run.league = True
        run.start()

    def queue_own(self, about):
        """An alert that isn't one of KINDS (a hype train, see hype.py; a shoutout with a clip, shoutclips.py): it waits for its turn like the others."""
        if len(self.waiting) < MOST_WAITING:
            self.waiting.append(about)
        self._next()

    def again(self, about):
        """From the list of events: once more, also if it's off."""
        if len(self.waiting) < MOST_WAITING:
            self.waiting.append(dict(about))
        self._next()

    def try_it(self, kind, item=None, told=lambda text: None, back=False):
        """From the page or the window, with what's in its "try" (a name, or the streamer's); {last.…} stays. back: (a first-time chatter)
        somebody who comes back."""
        one = item or self.get(kind)
        if kind in LOL:
            self.plugin.league.heard_game(LOL_EXAMPLE)
            self.lol(kind, LOL_EXAMPLE, told, test=True, item=one)
            return
        about = {**EXAMPLE, **one.get("try", {}), "kind": "sub" if kind == "resub" else kind, "user_id": ""}
        if kind == "first":
            user = " ".join(str(about["user"]).split())[:25] or self.plugin.streamer
            row = {"id": "", "user": user, "login": user.casefold(), "user_id": "", "text": str(about["message"])[:300], "roles": set()}
            self.welcome(row, one["back_days"] if back else 0, told, test=True, item=one)
            return
        about["prime"] = kind in ("sub", "resub") and about["tier"] == "prime"
        about["user"] = " ".join(str(about["user"]).split())[:25] or self.plugin.streamer
        for key in ("months", "tier", "number", "bits"):
            about[key] = max(0, min(int(about[key]) if str(about[key]).isdigit() else EXAMPLE[key], 10_000_000))
        about["tier"] = max(1, min(3, about["tier"]))
        if about["kind"] == "sub":
            about["months"] = max(2, about["months"]) if kind == "resub" else 1
        self.show(about, one, told, test=True)

    def _next(self):
        if self._busy:
            return
        if not self.waiting:
            if self._softer:
                self._softer = False
                self.plugin.soften("alert", 1)
            return
        if self.rule("hold_break") and (self.api.on_break is not None or self.api.starting_soon is not None):
            return                      # (look_again tries again)
        if self.rule("one_by_one"):
            self.waiting.sort(key=lambda a: (BIGGEST_FIRST.get(a["kind"], 6), a.get(AMOUNT.get(key_of(a), ""), 0)), reverse=True)
        about = self.waiting.pop(0)
        self._busy = self.rule("one_by_one")
        if about["kind"] in ("hype", "shoutclip"):
            seconds = (self.plugin.hype if about["kind"] == "hype" else self.plugin.shout_clips).show(about)
            if self._busy:
                self.api.after(int((seconds + GAP) * 1000), self._done)
            else:
                self._next()
            return
        self.show(about, self.get(key_of(about)), queued=self._busy)
        if not self.rule("one_by_one"):
            self._next()

    def _done(self):
        self._busy = False
        self._next()

    def show(self, about, one, told=lambda text: None, test=False, queued=False):
        """The alert, its sound, and then what else happens."""
        twitch = self.plugin.twitch
        channel = getattr(twitch, "channel", None)
        if self.rule("automod") and about["user"] and channel is not None and not test and twitch.can(AUTOMOD):
            def checked(answer, problem):
                self._with_picture(about if problem or not answer or answer[0] else {**about, "user": ANONYMOUS}, one, told, test, queued)
            channel.automod_allows([about["user"]], checked)
        else:
            self._with_picture(about, one, told, test, queued)

    def _with_picture(self, about, one, told, test, queued=False):
        """First the viewer's profile picture from Twitch, if there is one (not too long)."""
        name, channel = about["user"], getattr(self.plugin.twitch, "channel", None)
        key = name.casefold()
        if not name or name == ANONYMOUS or channel is None or self.obs is None or not one.get("picture", True):
            self._show(about, one, told, test, queued)
            return
        if key in self._pictures:
            self._show({**about, "picture": self._pictures[key]}, one, told, test, queued)
            return
        waiting = [True]

        def go(picture):
            if len(self._pictures) > MOST_PICTURES:
                self._pictures.clear()
            self._pictures[key] = picture
            if waiting[0]:
                waiting[0] = False
                self._show({**about, "picture": picture}, one, told, test, queued)

        def late():
            if waiting[0]:
                waiting[0] = False
                self._show(about, one, told, test, queued)

        def found(answer, problem):
            link = answer.get("picture") if answer and not problem else ""
            if not link or not link.startswith("https://"):
                go(None)
                return
            self.api.run_in_background(lambda: download(link), lambda picture, error: go(None if error else picture))
        self.api.after(PICTURE_WAIT, late)
        channel.viewer(name, found)

    def _show(self, about, one, told, test, queued=False):
        kind, key, user, prime = about["kind"], key_of(about), about["user"] or ANONYMOUS, bool(about.get("prime"))
        values = {"user": user, **{key: str(about.get(key, "")) for key in ("months", "tier", "number", "bits", "message", "goal")},
                  "plan": "Prime" if prime else f"Tier {about.get('tier', 1)}"}
        if self.rule("softer") and not test and not self._softer and self.rule("one_by_one"):
            self._softer = True
            self.plugin.soften("alert", SOFTER)
        obs, seconds = self.obs, SECONDS
        if obs is None:
            told("No alert: the plugin OBS overlay isn't on, or it's older than 1.6.0.")
        else:
            if test and not obs.watched:
                told("The alert isn't seen: its source (/events) isn't in the scene that's open in OBS.")
            look = one["look"] if one["look"] in obs.variations else "card"
            card = obs.base(look) == "spire" if hasattr(obs, "base") else look == "spire"
            seconds += 1.5 * card
            text = one["text"]
            if card and text == STANDARD[key]["text"]:
                text = CARD_TEXT[key].replace("Subscribed", "Subscribed with Prime") if prime else CARD_TEXT[key]
            obs.show(user if card else TITLES[key] + " with Prime" * prime, fill(text, {**values, "user": "{user}"})[:150], user, "♛" if prime else ICONS[key],
                     about.get("picture"), seconds=seconds, variation=look, kind=kind,
                     bits=about.get("bits", 0) if kind == "bits" else 0, show_bits=False,
                     card={"orb": "P" if prime else str(about.get("tier", 1)) if kind in ("sub", "gift") else "", "plate": PLATES[key],
                           "plus": kind == "sub" and about.get("months", 1) > 1, "tint": one.get("tint", "red"),
                           "count": str(about.get("bits" if kind == "bits" else "number", "")) if kind in ("bits", "gift") else ""})
        if queued:
            self.api.after(int((seconds + GAP) * 1000), self._done)
        sound, player = self.sound_of(one), self.plugin.player
        if sound and player is not None:
            if not player.play(sound, user, alert=True):
                told("That sound can't play now.")
        elif one["sound"] and player is None:
            told("No sound: the plugin Sound effects isn't on.")
        if kind == "raid" and one["shoutout"] and about.get("user_id") and getattr(self.plugin.twitch, "channel", None) is not None:
            self.plugin.twitch.channel.shoutout(about["user_id"], lambda answer, problem: problem and self.api.log(f"Shoutout: {problem}"))
            self.plugin.shout_clips.shout_id(about["user_id"], about["user"], "raid")
        elif kind == "raid" and one["shoutout"] and test:
            told("A shoutout goes to who raided" + (", with one of their clips in OBS." if self.plugin.shout_clips.rule("on")
                                                    and self.plugin.shout_clips.rule("raid") else "."))
        if one["do"]:
            run = Run(self.plugin, copy.deepcopy(one) if test else one, user, about.get("message", ""), test=test, told=told,
                      values=values, paid=True)
            run.in_chat, run.user_id = True, about.get("user_id") or ""     # (a message with Bits or a resub was in chat)
            run.start()


def download(link):
    """(On another thread.) The picture: (bytes, its kind)."""
    request = urllib.request.Request(link, headers={"User-Agent": "MusicPlayer-StreamHelper"})
    with urllib.request.urlopen(request, timeout=5) as answer:
        kind = answer.headers.get_content_type()
        data = answer.read(BIGGEST_PICTURE + 1)
    if len(data) > BIGGEST_PICTURE or not kind.startswith("image/"):
        raise ValueError("not a picture")
    return data, kind
