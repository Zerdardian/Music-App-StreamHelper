"""A hype train: when it begins, at each new level and when it ends, an alert in the OBS overlay's alert source of Stream helper (/events),
with its own sound and text, and chat texts; a bar at the top of that source while it runs; and the channel's record. The plugin Twitch
(1.12.0 or newer) hears the train (see hype_of() in its chat.py): it needs the permission "channel:read:hype_train".

The settings ("hype") are RULES, with a part for each moment of STAGES: "alert" (show one), "text", "sound" (of Sound effects, as an
alert's), "look" (a variation of the OBS overlay), "chat" (say something), "texts" and "pick" ("random": one of them, "all": each in
turn). "level" also has "levels" ({level as text: its own chat text}), "record" has "on_bar" (🏆 record N on the bar) and "once" (only
the first time a train passes it, not again at each higher level). "best" is the record: {"level", "total" (points), "date"
(time.time(), 0: not known), "from" ("twitch", "own": seen here, "me": set by the user)}.

Words: {hype.level} {hype.percent} {hype.time} {hype.top} {hype.people} {hype.bits} {hype.subs} {hype.record} {hype.record_date}
{hype.is_record}. Twitch doesn't tell who helped besides the top ones: {hype.people}, {hype.bits} and {hype.subs} count what Stream helper
heard while it ran (subs, gifts and Bits), with the top ones.
"""

import copy
import random
import time

from .words import fill

SCOPE = "channel:read:hype_train"
STAGES = {"begin": "Begins", "level": "New level", "end": "Ends", "record": "Record"}
TITLES = {"begin": "Hype train!", "level": "Hype train", "end": "Hype train", "record": "NEW RECORD!"}
ICONS = {"begin": "🚂", "level": "🚂", "end": "🚂", "record": "🏆"}
RULES = {
    "on": True,
    "begin": {"alert": True, "text": "All aboard! Help us reach level 2", "sound": "find:Golden fanfare", "look": "banner",
              "chat": True, "texts": ["🚂 A hype train! {hype.time} left to reach level 2!"], "pick": "random"},
    "level": {"alert": True, "text": "Level {hype.level}! Thanks {hype.top}", "sound": "find:Level up", "look": "card",
              "chat": True, "texts": ["🚂 Level {hype.level}! {hype.time} left!"], "pick": "random", "levels": {}},
    "end": {"alert": True, "text": "The hype train reached level {hype.level}", "sound": "find:Cheering", "look": "banner",
            "chat": True, "texts": ["🚂 The hype train reached level {hype.level}! Thank you {hype.top}!"], "pick": "random"},
    "record": {"alert": True, "text": "Level {hype.level} beats our old best: level {hype.record}", "sound": "find:Golden fanfare",
               "look": "letters", "chat": True, "texts": ["🏆 NEW RECORD! Level {hype.level}!"], "pick": "random",
               "on_bar": True, "once": True},
    "louder": True,
    "bar": {"on": True, "where": "top", "shows": "all", "box": 1},
    "box": 1,                   # the box (Alerts › Boxes) of its alerts; box 1 while that one isn't open in OBS
    "best": {"level": 0, "total": 0, "date": 0, "from": ""},
    "try_level": 4,
}
WHERE = {"top": "Top middle", "left": "Top left", "right": "Top right", "bottom": "Bottom middle"}
SHOWS = {"all": "Level, time, top two", "short": "Level and time"}
PICKS = {"random": "One at random", "all": "All of them, one after the other"}
WORDS = [("hype.level", "the level it's at"), ("hype.percent", "how far to the next level, in %"), ("hype.time", "the time left, as 3:41"),
         ("hype.top", "who helped most (two names)"), ("hype.people", "how many helped"), ("hype.bits", "Bits given in the train"),
         ("hype.subs", "subs in the train (gifts too)"), ("hype.record", "the level of the record"),
         ("hype.record_date", "when the record was set"), ("hype.is_record", "“yes” when this train beats the record, or “no”")]
SECONDS = 6                     # that an alert shows, at first (each moment has its own "seconds": Stays in the window)
END_SECONDS = 10                # that the bar shows what the train reached, before it slides away
LOUDER = 10                     # the volume goes up this much while a train runs
CHAT_GAP = 1500                 # ms between chat texts, with "all"
SUB_POINTS = 500                # a sub in Twitch's points of a train (Tier 1), to count the subs of the top ones
TRY_NAMES = ("PixelFox", "NightOwl", "Mira", "ByteKnight", "Juniper", "Sprocket", "Tilly", "Quasar")
TRY_STEP = 6000                 # ms between the levels of "Try a hype train"


def clock(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


def day(moment):
    return time.strftime("%d %B %Y", time.localtime(moment)).lstrip("0") if moment else ""


def what_they_gave(one):
    """"500 bits" or "2 subs", for the bar."""
    if one["type"] == "bits":
        return f"{one['total']} bits"
    if one["type"] == "subscription":
        subs = max(1, one["total"] // SUB_POINTS)
        return f"{subs} sub{'s' * (subs != 1)}"
    return f"{one['total']} points"


class Hype:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        saved = plugin.settings.get("hype") or {}
        rules = copy.deepcopy(RULES)
        for key, value in saved.items():
            if isinstance(rules.get(key), dict) and isinstance(value, dict):
                rules[key].update(value)
            elif key in rules:
                rules[key] = value
        plugin.settings["hype"] = rules
        self.train = None               # the one that runs (or just ended): see _new()
        self._ended_at = 0.0
        self._volume = None             # (the volume before, the one we made it) while it's louder
        self._try_rules = None
        self._round = 0                 # of "Try a hype train": a newer one (or a real train) stops the one before
        self.window = None

    # ------------------------------------------------------------ the settings
    @property
    def rules(self):
        return self.plugin.settings["hype"]

    def rule(self, name):
        return self.rules[name]

    def change(self, **values):
        for key, value in values.items():
            if isinstance(self.rules.get(key), dict) and isinstance(value, dict):
                self.rules[key] = {**self.rules[key], **value}
            else:
                self.rules[key] = value
        self.plugin.changed()
        self.plugin.needs_changed()
        alerts = self.plugin.alert_list
        alerts.wanted_changed()

    @property
    def can(self):
        """Does the plugin Twitch tell about hype trains (1.12.0 or newer)?"""
        return bool(getattr(self.plugin.twitch, "hype_trains", False))

    def wanted(self):
        return ["hype"] if self.rule("on") else []

    def needs(self):
        return {SCOPE} if self.rule("on") else set()

    def missing(self):
        """Why it can't see trains yet, or ""."""
        twitch = self.plugin.twitch
        if twitch is None:
            return "Turn on the plugin Twitch."
        if not self.can:
            return "The plugin Twitch has to be 1.12.0 or newer to see hype trains."
        can = getattr(twitch, "can", None)
        return "Twitch needs one more permission to see hype trains." if can is not None and not can(SCOPE) else ""

    # ------------------------------------------------------------ the record
    @property
    def best(self):
        return self.rules["best"]

    def set_best(self, level, total=0, when=None, source="me"):
        self.rules["best"] = {"level": max(0, int(level)), "total": max(0, int(total)), "date": time.time() if when is None else when,
                              "from": source}
        self.plugin.changed()

    def reset_best(self):
        self.rules["best"] = dict(RULES["best"])
        self.plugin.changed()

    # ------------------------------------------------------------ what Twitch tells
    def _rules_of(self, train):
        """What a train goes by: Try can bring the choices of the window, not saved yet."""
        return {**self.rules, **(train.get("rules") or {})} if train else self.rules

    def _new(self, about, test=False):
        best = self.best
        if not test and about.get("best_level", 0) > best["level"]:
            self.set_best(about["best_level"], about.get("best_total", 0), 0, "twitch")
            best = self.best
        return {"id": about["id"], "level": about["level"], "total": about["total"], "progress": about["progress"], "goal": about["goal"],
                "top": about["top"], "until": about["until"], "shared": about.get("shared") or [], "people": set(), "bits": 0, "subs": 0,
                "beat": best["level"], "recorded": False, "test": test, "over": False, "rules": self._try_rules if test else None}

    def heard(self, about, test=False):
        """From the plugin Twitch (or Try): {"kind": "hype", "stage", …}, see hype_of() in its chat.py."""
        if not self.rule("on") and not test:
            return
        train, stage = self.train, about["stage"]
        if train is not None and train["test"] and not test:
            self._stop_trying()
            train = None
        fresh = train is None or train["id"] != about["id"] or train["over"]
        if fresh:
            if stage == "end" and train is None:
                return                  # (one that ended before we were here)
            train = self.train = self._new(about, test)
            if stage == "begin" or about["level"] == 1:
                self._moment("begin", train)
            self._louder(True)
        level_before = train["level"]
        for key in ("level", "total", "top", "until", "shared"):
            train[key] = about[key]
        if stage != "end":
            train["progress"], train["goal"] = about["progress"], about["goal"]
        for one in about["top"]:
            train["people"].add(one["user"].casefold())
        if train["level"] > level_before and not fresh:
            self._moment("level", train)
        if train["level"] > train["beat"] > 0 and not (train["recorded"] and self._rules_of(train)["record"]["once"]) and \
                (train["level"] > level_before or fresh):
            train["recorded"] = True
            self._moment("record", train)
        if stage == "end":
            train["over"] = True
            self._ended_at = time.monotonic()
            self._moment("end", train)
            self._louder(False)
            if not test and (train["level"] > self.best["level"] or train["level"] == self.best["level"] and train["total"] > self.best["total"]):
                self.set_best(train["level"], train["total"], source="own")
        if not test and (fresh or stage == "end" or train["level"] > level_before):
            line = "begin" if fresh and stage != "end" else "level" if stage == "progress" else stage
            self.plugin.event_log.add("hype", "Hype train", self._line(line, train), f"level {train['level']}",
                                      alert={"kind": "hype", "stage": "begin" if line == "begin" else line, "user": "",
                                             "values": self.words(train)})
        self.look()

    def counted(self, about):
        """Another alert (a sub, gifts, Bits) while a train runs: it's part of it."""
        train = self.train
        if train is None or train["over"] or train["test"]:
            return
        if about.get("user"):
            train["people"].add(about["user"].casefold())
        if about["kind"] == "bits":
            train["bits"] += about.get("bits", 0)
        elif about["kind"] == "gift":
            train["subs"] += about.get("number", 1)
        elif about["kind"] == "sub" and not about.get("gift"):
            train["subs"] += 1

    @staticmethod
    def _line(stage, train):
        if stage == "begin":
            names = ", ".join(one["user"] for one in train["top"][:3])
            return "began" + (f" ({names})" if names else "")
        if stage == "end":
            return f"ended at level {train['level']} · {len(train['people'])} people"
        return f"level {train['level']}"

    # ------------------------------------------------------------ the words
    def words(self, train=None):
        train = train or self.train or {"level": 1, "progress": 0, "goal": 1, "until": time.time(), "top": [], "people": set(),
                                        "bits": 0, "subs": 0, "beat": self.best["level"]}
        top_bits = sum(one["total"] for one in train["top"] if one["type"] == "bits")
        top_subs = sum(max(1, one["total"] // SUB_POINTS) for one in train["top"] if one["type"] == "subscription")
        names = [one["user"] for one in train["top"][:2]]
        best = self.best
        beats = train["level"] > train.get("beat", best["level"]) > 0
        return {"hype.level": str(train["level"]), "hype.percent": str(min(100, train["progress"] * 100 // max(1, train["goal"]))),
                "hype.time": clock(train["until"] - time.time()), "hype.top": " and ".join(names) or "everyone",
                "hype.people": str(max(len(train["people"]), len(train["top"]))), "hype.bits": str(max(train["bits"], top_bits)),
                "hype.subs": str(max(train["subs"], top_subs)), "hype.record": str(train.get("beat", best["level"]) or best["level"]),
                "hype.record_date": day(best["date"]), "hype.is_record": "yes" if beats else "no"}

    # ------------------------------------------------------------ an alert and chat
    def _moment(self, stage, train):
        one = self._rules_of(train)[stage]
        values = self.words(train)
        if one["alert"]:
            self.plugin.alert_list.queue_own({"kind": "hype", "stage": stage, "user": "", "values": values, "test": train["test"],
                                              **({"one": one} if train["test"] else {})})
        if one["chat"]:
            texts = [text for text in one["texts"] if text.strip()]
            own = one.get("levels", {}).get(str(train["level"])) if stage == "level" else None
            if own:
                texts = [own]
            elif texts and one["pick"] != "all":
                texts = [random.choice(texts)]
            for n, text in enumerate(texts):
                self.api.after(n * CHAT_GAP, lambda t=fill(text, values): self._say(t, train["test"]))

    def _say(self, text, test):
        twitch = self.plugin.twitch
        if test:
            told = getattr(self, "_told", None)
            if told is not None:
                told(f"In chat: {text}")
            return
        if twitch is not None and text:
            twitch.say(text, self.plugin.streamer, "message", everywhere=False)

    def show(self, about):
        """(From the alerts' turn, see Alerts._next.) The alert of a moment: how many seconds it shows."""
        stage, alerts = about["stage"], self.plugin.alert_list
        one, obs = about.get("one") or self.rule(stage), alerts.obs
        values = about.get("values") or self.words()
        seconds = one.get("seconds") or SECONDS
        if obs is not None:
            look = one["look"] if one["look"] in obs.variations else "card"
            title = TITLES[stage] if stage != "level" else f"Level {values['hype.level']}!"
            box = alerts.box_for({"box": self._rules_of(self.train)["box"]})
            obs.show(title, fill(one["text"], values)[:150], "", ICONS[stage], seconds=seconds, variation=look, kind="hype",
                     card={"plate": "Hype", "tint": "orange", "orb": values["hype.level"]}, **({"box": str(box)} if box != 1 else {}))
        sound, player = alerts.sound_of(one), self.plugin.player
        if sound and player is not None:
            player.play(sound, self.plugin.streamer, alert=True)
        return seconds

    # ------------------------------------------------------------ louder
    def _louder(self, on):
        api = self.api
        if on and self._rules_of(self.train)["louder"] and self._volume is None and not (self.train or {}).get("test"):
            before = api.volume
            self._volume = (before, min(100, before + LOUDER))
            api.set_volume(self._volume[1])
        elif not on and self._volume is not None:
            before, made = self._volume
            self._volume = None
            if api.volume == made:            # (unless the user changed it meanwhile)
                api.set_volume(before)

    # ------------------------------------------------------------ the bar (every second, from the plugin's look)
    def look(self):
        train, alerts = self.train, self.plugin.alert_list
        obs = alerts.obs
        if train is not None and not train["over"] and train["until"] and time.time() > train["until"] + 60:
            train["over"] = True                # (Twitch didn't say it ended)
            self._ended_at = time.monotonic()
            self._louder(False)
        if train is not None and train["over"] and time.monotonic() - self._ended_at > END_SECONDS:
            train = self.train = None
        if obs is None or not hasattr(obs, "hype"):
            return
        rules = self._rules_of(train)
        bar = rules["bar"]
        if train is None or not bar["on"]:
            obs.hype(None)
            return
        values = self.words(train)
        top = [(one["user"], what_they_gave(one)) for one in train["top"][:2]]          # (in Twitch's order, as {hype.top})
        record = rules["record"]
        now = {"stage": "end" if train["over"] else "run", "level": train["level"], "percent": int(values["hype.percent"]),
               "left": max(0, int(train["until"] - time.time())), "top": top, "shared": bool(train["shared"]),
               "record": (train["beat"] if train["level"] <= train["beat"] else 0) if record["on_bar"] else 0,
               "where": bar["where"], "shows": bar["shows"], "title": "Hype train"}
        if train["over"]:
            now["line"] = f"The hype train reached level {train['level']}"
            now["under"] = f"{values['hype.people']} people · {values['hype.bits']} bits · {values['hype.subs']} subs" + \
                (" · Top: " + ", ".join(f"{name} ({what})" for name, what in top) if top and bar["shows"] == "all" else "")
            now["top"] = []
        box = alerts.box_for(bar)
        if box != 1 and "hype_box" in getattr(obs, "show_takes", lambda: ())():
            obs.hype(now, box=str(box))
        else:
            obs.hype(now)

    # ------------------------------------------------------------ Try a hype train
    def try_it(self, level=None, told=lambda text: None, rules=None):
        """A whole made-up one in OBS: it begins, goes up to this level, and ends. Nothing is said in chat, the record stays.
        rules: what the window has now (not saved yet)."""
        self._stop_trying()
        self._try_rules = rules
        this = self._round
        level = max(2, min(25, int(level or self.rule("try_level"))))
        self._told = told
        names = random.sample(TRY_NAMES, 5)
        until = time.time() + 300
        top = [{"user": names[0], "user_id": "", "type": "bits", "total": 500}, {"user": names[1], "user_id": "", "type": "subscription",
                                                                                "total": 1000}]

        def step(n):
            if this != self._round:
                return
            if n == 0:
                about = {"stage": "begin", "level": 1, "progress": 300}
            elif n < level:
                top[0]["total"] += 300 * n
                about = {"stage": "progress", "level": n + 1, "progress": 200 + 150 * n}
            else:
                about = {"stage": "end", "level": level, "progress": 0}
            self.heard({"kind": "hype", "id": "try", "total": 1000 * (about["level"]), "goal": 1500, "top": [dict(one) for one in top],
                        "until": until, "shared": [], "best_level": 0, "best_total": 0, **about}, test=True)
            if self.train is not None:
                self.train["people"].update(name.casefold() for name in names[:3 + n])
            if n < level:
                self.api.after(TRY_STEP, lambda: step(n + 1))
        step(0)
        told(f"A made-up hype train runs to level {level}" + (" (a new record)" if level > self.best["level"] > 0 else "") + ".")

    def _stop_trying(self):
        self._round += 1
        if self.train is not None and self.train["test"]:
            self.train = None

    def close(self):
        self._stop_trying()
        self._louder(False)
        obs = self.plugin.alert_list.obs
        if obs is not None and hasattr(obs, "hype"):
            obs.hype(None)
