"""Goals for followers, subs and Bits, on a page of their own (see goalpage.py). Each goal is a source of its own in OBS (OBS overlay's
goals.py: /goal/1, /goal/2, …), never inside the alerts or another box.

The settings ("goals") are a list of goals, each one RULES with what it counts (STATE) next to it. A goal keeps its own count from
what Twitch tells (a follow, a sub, a gifted sub, a sub that ended, Bits); for all followers or all subs Twitch's own total is also
looked at every few minutes, so it can't drift. Reached: gold and confetti in its own source, a sound and a chat text if chosen, all
at the goal itself; then it stops, starts again from 0, or the next goal is a step higher.
"""

import copy
import time

from .words import fill

KINDS = {"follows": "❤ Followers", "subs": "★ Subs", "bits": "💎 Bits"}
ICONS = {"follows": "❤", "subs": "★", "bits": "💎"}
COLORS = {"follows": "#9b6bff", "subs": "#e0405a", "bits": "#4fb3ff"}
FROM = {"follows": {"all": "All my followers", "new": "New ones from now on"},
        "subs": {"all": "All subs right now", "new": "New ones from now on"},
        "bits": {"new": "From now on", "stream": "This stream"}}
COUNTS = {"subs": "Subs", "points": "Sub points"}
POINTS = {1: 1, 2: 2, 3: 6}             # sub points of each tier, as Twitch counts them
ENDS = {"reached": "When it's reached", "hand": "By hand", "date": "On a date"}
THEN = {"next": "A new goal, higher by", "stop": "Stop", "again": "Start again from 0"}
LOOKS = {"bar": "Bar", "slim": "Slim", "counter": "Counter"}
FOLLOWERS, SUBS, CHEERS = "moderator:read:followers", "channel:read:subscriptions", "bits:read"
CHECK = 300                             # seconds between asking Twitch for its totals
SHOW_REACHED = 20                       # seconds that “reached” shows before a new goal (or 0 again) takes its place
LOG = 30                                # lines of what counted, kept for the window
RULES = {"id": 0, "on": True, "kind": "follows", "text": "", "target": 100,
         "counts": "subs",              # (subs) subs, or sub points
         "from": "all",                 # one of FROM[kind]
         "gifts": True,                 # (subs) a gifted sub counts too
         "own": False,                  # (subs, all) the streamer's own sub counts
         "powerups": True,              # (bits) Power-ups bought with Bits count too
         "ends": "reached", "end_date": 0.0, "then": "next", "step": 10,
         "look": "bar", "color": "", "style": "",         # (style: of OBS overlay, "" as the other sources)
         "hide": False, "last_one": True,
         "confetti": True, "sound_on": False, "sound": "", "chat_on": False, "chat": "We did it! {goal.text} 🎉 Thank you all!"}
STATE = {"count": 0, "offset": 0, "base": None, "twitch": None, "checked": 0.0, "began": 0.0, "log": [], "reached": False,
         "reached_at": 0.0, "done": False, "last": "", "changed": 0,
         "won": 0}                      # (how often it was reached: the patch notes say so)


def kind_name(goal):
    return KINDS[goal["kind"]].split(" ", 1)[1]


class Goals:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        goals = []
        for saved in plugin.settings.get("goals") or []:
            if isinstance(saved, dict) and saved.get("id"):
                goals.append({**copy.deepcopy(RULES), **copy.deepcopy(STATE), **saved})
        plugin.settings["goals"] = goals
        self.listeners = []             # functions called after a change (the page)
        self._changed = int(time.time())
        self._asking = False
        self._told = None               # OBS overlay's goals, as last told
        self.api.after(1500, self._tick)

    @property
    def all(self):
        return self.plugin.settings["goals"]

    def get(self, number):
        return next((goal for goal in self.all if goal["id"] == number), None)

    @property
    def obs(self):
        """OBS overlay's goals, or None (before 1.14.0)."""
        found = self.api.shared("obs", "goals")
        return found if hasattr(found, "set") else None

    # ------------------------------------------------------------ the settings
    def new(self, kind):
        """A new goal of this kind, not saved yet (see put)."""
        goal = {**copy.deepcopy(RULES), **copy.deepcopy(STATE), "kind": kind, "id": 0}
        goal.update(text={"follows": "Road to 100 followers", "subs": "10 subs", "bits": "1,000 Bits"}[kind],
                    target={"follows": 100, "subs": 10, "bits": 1000}[kind], **{"from": "new" if kind == "bits" else "all"})
        return goal

    def put(self, goal):
        """Save a goal (new: its id is 0). What it counts starts again when what it counts was changed."""
        old = self.get(goal["id"]) if goal["id"] else None
        rules = {key: goal[key] for key in RULES}
        if old is None:
            rules["id"] = max([one["id"] for one in self.all] + [0]) + 1
            self.all.append({**rules, **copy.deepcopy(STATE), "began": time.time()})
            goal = self.all[-1]
        else:
            again = any(old[key] != rules[key] for key in ("kind", "counts", "from", "own"))
            old.update(rules)
            if again:
                old.update(copy.deepcopy(STATE), began=time.time())
            elif old["reached"] and self.now(old) < old["target"]:
                old.update(reached=False, done=False)
            goal = old
        self._check(goal, again=True)
        self._save(goal)
        self.ask_twitch(force=True)
        return goal["id"]

    def remove(self, number):
        goal = self.get(number)
        if goal is not None:
            self.all.remove(goal)
            obs = self.obs
            if obs is not None:
                obs.remove(number)
            self._save(None)

    def turn(self, number, on):
        goal = self.get(number)
        if goal is not None:
            goal["on"] = bool(on)
            self._save(goal)

    def start_again(self, number):
        """From 0 (for all followers or subs: from what it is now)."""
        goal = self.get(number)
        if goal is not None:
            goal.update(offset=goal["count"], reached=False, done=False, reached_at=0.0, last="", log=[])
            self._line(goal, 0, "", "started again from 0")
            self._save(goal)

    def end(self, number):
        """End it by hand: what comes then (see THEN)."""
        goal = self.get(number)
        if goal is not None:
            self._then(goal)
            self._save(goal)

    def set_count(self, number, count):
        """Change the count by hand."""
        goal = self.get(number)
        if goal is not None:
            change = int(count) - self.now(goal)
            goal["count"] += change
            self._line(goal, change, "", "changed by hand")
            self._check(goal)
            self._save(goal)

    def _save(self, goal):
        self.plugin.changed()
        self.plugin.needs_changed()
        twitch = self.plugin.twitch
        if hasattr(twitch, "alerts_changed"):
            twitch.alerts_changed()
        self.show(goal)
        self._tell()

    def _tell(self):
        for listener in list(self.listeners):
            try:
                listener()
            except Exception:           # (a closed page)
                self.listeners.remove(listener)

    # ------------------------------------------------------------ for the plugin Twitch
    def _on(self):
        return [goal for goal in self.all if goal["on"] and not goal["done"]]

    def wanted(self):
        kinds = set()
        for goal in self._on():
            kinds |= {"follows": {"follow"}, "subs": {"sub", "sub_end"}, "bits": {"bits"}}[goal["kind"]]
        return sorted(kinds)

    def needs(self):
        return {{"follows": FOLLOWERS, "subs": SUBS, "bits": CHEERS}[goal["kind"]] for goal in self._on()}

    def missing(self):
        """Why the goals can't count (yet), or ""."""
        twitch = self.plugin.twitch
        if twitch is None:
            return "Turn on the plugin Twitch to count."
        can = getattr(twitch, "can", None)
        if can is not None and any(not can(scope) for scope in self.needs()):
            return "Twitch needs one more permission to count these: see Allow… on the page Settings › Connection."
        if any(goal["kind"] == "subs" for goal in self._on()) and not getattr(twitch, "sub_ends", False):
            return "The plugin Twitch has to be 1.14.0 or newer to see subs that end."
        return ""

    def heard(self, about):
        """An alert from the plugin Twitch: does it count for a goal?"""
        kind = about.get("kind")
        who = about.get("user") or "Anonymous"
        for goal in self._on():
            change, what = 0, ""
            if goal["kind"] == "follows" and kind == "follow":
                change, what = 1, f"{who} followed"
            elif goal["kind"] == "subs" and kind == "sub":
                worth = POINTS.get(int(about.get("tier") or 1), 1) if goal["counts"] == "points" else 1
                if about.get("gift"):
                    if goal["gifts"]:
                        change, what = worth, f"{who} got a gifted sub"
                elif int(about.get("months") or 1) <= 1:
                    change, what = worth, f"{who} subscribed"
            elif goal["kind"] == "subs" and kind == "sub_end" and goal["from"] == "all":
                if not about.get("gift") or goal["gifts"]:
                    worth = POINTS.get(int(about.get("tier") or 1), 1) if goal["counts"] == "points" else 1
                    change, what = -worth, f"{who}'s sub ended (not renewed)"
            elif goal["kind"] == "bits" and kind == "bits":
                change, what = int(about.get("bits") or 0), f"{who} cheered {int(about.get('bits') or 0):,} Bits"
            if change:
                self._count(goal, change, who, what)

    def powerup(self, use):
        """Bits spent on a Power-up (or a reward with Bits)."""
        bits = int(use.get("bits") or 0)
        if bits and not use.get("late"):
            for goal in self._on():
                if goal["kind"] == "bits" and goal["powerups"]:
                    self._count(goal, bits, use.get("user") or "Anonymous", f"{use.get('user') or 'Anonymous'} used {bits:,} Bits")

    def live_changed(self, live):
        """A new stream: the goals of Bits of “this stream” start again."""
        if live:
            for goal in self.all:
                if goal["kind"] == "bits" and goal["from"] == "stream":
                    goal.update(count=0, offset=0, reached=False, done=False, log=[], last="")
                    self._line(goal, 0, "", "a new stream")
                    self._save(goal)

    def _count(self, goal, change, who, what):
        goal["count"] += change
        sign = "+" if change > 0 else "−"
        goal["last"] = f"{sign}{abs(change):,} {who}" if who else ""
        self._line(goal, change, who, what)
        self._check(goal)
        self._save(goal)

    def _line(self, goal, change, who, what):
        goal["log"] = [{"change": change, "what": what, "at": time.time()}, *goal["log"]][:LOG]
        self._changed += 1
        goal["changed"] = self._changed

    # ------------------------------------------------------------ Twitch's own totals
    def ask_twitch(self, force=False):
        twitch = self.plugin.twitch
        if twitch is None or self._asking and not force:
            return
        channel = getattr(twitch, "channel", None)
        follows = [goal for goal in self._on() if goal["kind"] == "follows" and (force or time.time() - goal["checked"] > CHECK)]
        subs = [goal for goal in self._on() if goal["kind"] == "subs" and goal["from"] == "all" and (force or time.time() - goal["checked"] > CHECK)]
        if follows and hasattr(channel, "followers"):
            self._asking = True
            channel.followers(lambda answer, problem: self._total(follows, answer, problem, "followers"))
        if subs and hasattr(channel, "subs"):
            self._asking = True
            channel.subs(lambda answer, problem: self._total(subs, answer, problem, "subs"))

    def _total(self, goals, answer, problem, what):
        self._asking = False
        if answer is None:
            return
        for goal in goals:
            if goal not in self.all:
                continue
            if what == "followers":
                total = answer["total"]
                if goal["from"] == "new":
                    if goal["base"] is None:
                        goal["base"] = total - goal["count"]
                    raw = total - goal["base"]
                else:
                    raw = total
            else:
                points = goal["counts"] == "points"
                raw = answer["points"] if points else answer["total"]
                if answer.get("own") and not goal["own"]:
                    raw -= POINTS.get(answer["own"], 1) if points else 1
            first = goal["twitch"] is None
            goal["checked"], goal["twitch"] = time.time(), raw
            if raw != goal["count"]:
                was = self.now(goal)
                goal["count"] = raw
                if self.now(goal) != was:
                    self._line(goal, self.now(goal) - was, "", "Twitch's own total")
                self._check(goal, again=first)
                self._save(goal)
            else:
                self._tell()

    # ------------------------------------------------------------ reached, and what then
    @staticmethod
    def now(goal):
        return goal["count"] - goal["offset"]

    def _check(self, goal, again=False):
        if goal["done"]:
            return
        if not goal["reached"] and self.now(goal) >= goal["target"]:
            goal.update(reached=True, reached_at=time.time(), won=goal.get("won", 0) + 1)
            self._line(goal, 0, "", "reached!")
            if not again:
                self._celebrate(goal)

    def _celebrate(self, goal, test=False):
        player = self.plugin.player
        if goal["sound_on"] and goal["sound"] and player is not None:
            sound = goal["sound"]
            if sound.startswith("find:"):
                found = [s for s in player.sounds() if s["name"].casefold() == sound[5:].casefold()]
                sound = "sound:" + found[0]["id"] if found else ""
            if sound:
                player.play(sound, self.plugin.streamer, alert=True)
        twitch = self.plugin.twitch
        if goal["chat_on"] and goal["chat"].strip() and twitch is not None and not test:
            twitch.say(fill(goal["chat"], self.values(goal)), self.plugin.streamer, "message", everywhere=False)

    def _then(self, goal):
        if goal["then"] == "next":
            goal.update(target=goal["target"] + max(1, int(goal["step"])), reached=False, reached_at=0.0)
            self._line(goal, 0, "", f"a new goal: {goal['target']:,}")
            self._check(goal)
        elif goal["then"] == "again":
            goal.update(offset=goal["count"], reached=False, reached_at=0.0, last="")
            self._line(goal, 0, "", "started again from 0")
        else:
            goal["done"] = True
            self._line(goal, 0, "", "ended")

    def _tick(self):
        """Every few seconds: what comes after reached, the end on a date, and Twitch's totals."""
        try:
            for goal in list(self._on()):
                if goal["reached"] and goal["ends"] == "reached" and time.time() - goal["reached_at"] > SHOW_REACHED:
                    self._then(goal)
                    self._save(goal)
                elif goal["ends"] == "date" and goal["end_date"] and time.time() > goal["end_date"]:
                    goal["done"] = True
                    self._line(goal, 0, "", "its end date")
                    self._save(goal)
            self.ask_twitch()
            if self.obs is not self._told:
                self._told = self.obs
                for goal in self.all:
                    self.show(goal)
        finally:
            self.api.after(5000, self._tick)

    # ------------------------------------------------------------ in OBS
    def state(self, goal):
        return {"on": goal["on"], "kind": goal["kind"], "text": goal["text"], "now": max(0, self.now(goal)), "target": goal["target"],
                "look": goal["look"], "color": goal["color"], "last": goal["last"] if goal["last_one"] else "", "changed": goal["changed"],
                "hide": goal["hide"], "reached": goal["reached"], "confetti": goal["confetti"]}

    def show(self, goal):
        obs = self.obs
        if obs is not None and goal is not None:
            obs.set(goal["id"], self.state(goal))

    def link(self, goal):
        obs = self.obs
        return obs.link(goal["id"], obs.style_name(goal["style"]) if goal["style"] else "") if obs is not None else ""

    def try_it(self, goal):
        """Show it reached for a moment, with its sound (not in chat), in OBS."""
        obs = self.obs
        if obs is None:
            return
        self._changed += 1
        obs.set(goal["id"] or 999, {**self.state(goal), "on": True, "now": goal["target"], "reached": False, "changed": self._changed})
        self.api.after(600, lambda: obs.set(goal["id"] or 999, {**self.state(goal), "on": True, "now": goal["target"], "reached": True,
                                                              "changed": self._changed}))
        self._celebrate(goal, test=True)
        self.api.after(8000, lambda: self.show(self.get(goal["id"])) if goal["id"] else obs.remove(999))

    # ------------------------------------------------------------ the words
    def values(self, goal):
        return {"goal.text": goal["text"], "goal.now": f"{max(0, self.now(goal)):,}", "goal.target": f"{goal['target']:,}",
                "goal.left": f"{max(0, goal['target'] - self.now(goal)):,}"}

    def word(self, name):
        """{goal.1.now} and so on: "" for a goal that isn't there."""
        _, number, what = name.casefold().split(".")
        goal = self.get(int(number))
        return self.values(goal).get("goal." + what, "") if goal is not None else ""
