"""The window to change a command or a timer: on the left what starts it, its counter and the {words}; on the right the list
of what happens."""

import copy
import tkinter as tk
from tkinter import messagebox, ttk

from . import webhook
from .actions import ALONE, ANY, CASE_TESTS, HOWS, KINDS, MOST_CASES, MOST_TESTS, PICKS, TESTS, WAYS, Run, new_action, new_item, number
from .commands import MOST, SHARED, WHO, games, word, words
from .timers import BEFORE, WHEN, when as timer_when
from .keywords import NOT, sentences
from .chatcard import ChatCard
from .modcard import ModCard, mod_problem
from .pollcard import PollCard
from .obscard import ObsCard, needs_obs, obs_problem
from .textbox import TextBox, entry
from .textcard import TextCard
from .alerts import LAST
from .league import ABOUT as LEAGUE_WORDS
from .ours import LEAGUE, MOST_VOLUME
from .words import ALWAYS, GOAL, MODERATION, OBS, VIEWER, var_name, var_words
from .modal import wait_over

SIZE = (960, 700)
LEFT = 360                      # the width of that side
TABS = ("Command", "Settings")  # of a command's window
RED = "#ff6b6b"
STRIPES = {"say": "#5b9bff", "sound": "#ff6ba9", "alert": "#f2b84b", "next": "#57c98a", "play_song": "#57c98a",
           **dict.fromkeys(("effect", "source", "filter", "scene", "media", "text", "mute", "replay", "marker"), "#a98bff"),
           **dict.fromkeys((kind for kind in KINDS if kind.startswith("mod_")), "#ff6b6b"),
           **dict.fromkeys((kind for kind in KINDS if kind.startswith("chat_")), "#e0b040"), "poll_start": "#9b7fe0", "predict_start": "#9b7fe0", "wall": "#e0b040", "discord": "#5865f2"}
WAITS = {0: "None", 5: "5 seconds", 10: "10 seconds", 15: "15 seconds", 20: "20 seconds", 30: "30 seconds", 60: "1 minute",
         120: "2 minutes", 300: "5 minutes", 900: "15 minutes", 3600: "1 hour"}
EVERY = (5, 10, 15, 20, 25, 30, 40, 45, 60, 90, 120)
AFTER = (0, 5, 10, 15, 20, 30, 50, 100)
PAUSES = (1, 2, 3, 5, 10, 20, 30, 60)
OFF_LOOKS = {"card": "Card"}    # of the alert, while the OBS overlay is off
ALERT_PICTURES = {"": "As usual", "just": "The screenshot just taken", "last": "The last screenshot"}
MENU = (("say", "discord"), ("sound", "read"), ("alert",), ("next", "play_song"), ("count", "set", "wait"))
OBS_MENU = (("effect",), ("source", "filter", "strength", "scene", "media", "text", "picture", "place", "mute"), ("screenshot", "replay", "marker"))
MOD_MENU = (("mod_timeout", "mod_end", "mod_delete", "mod_warn"), ("mod_slow", "mod_followers", "mod_subs", "mod_emotes"), ("mod_shield",))
CHAT_MENU = (("chat_mark", "chat_one", "chat_show"), ("wall",))
POLL_MENU = (("poll_start", "predict_start"),)
ASK_MENU = ("chat_ask",)         # (only for what a viewer starts)
MORE_MENU = ("if", "switch", "var")
BRANCHING = ("if", "switch")    # (only so deep: DEEPEST)
MOST_VAR_WORDS = 12             # in the list of {words}
DEEPEST = 2                     # an If or Switch can be in an If or Switch, not deeper


def kind_menu(win, button, groups, add, with_if=True, viewer=False):
    """The menu of Add… (viewer: does a viewer start it?)"""
    groups = (*groups[:-1], ASK_MENU, groups[-1]) if viewer else groups
    menu = tk.Menu(win, tearoff=False)
    for n, kinds in enumerate((*groups, tuple(kind for kind in MORE_MENU if with_if or kind not in BRANCHING))):
        if n:
            menu.add_separator()
        for kind in kinds:
            menu.add_command(label=KINDS[kind], command=lambda kind=kind: add(kind))
    menu.add_separator()
    for name, groups in (("In OBS", OBS_MENU), ("Moderation", MOD_MENU), ("Chat", CHAT_MENU), ("Polls", POLL_MENU)):
        more = tk.Menu(menu, tearoff=False)
        for n, kinds in enumerate(groups):
            if n:
                more.add_separator()
            for kind in kinds:
                more.add_command(label=KINDS[kind], command=lambda kind=kind: add(kind))
        menu.add_cascade(label=name, menu=more)
    menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())
MOST_ACTIONS = 20


class Choice(ttk.Combobox):
    """A list to choose from: {value: text}. A value that isn't in it is added."""

    def __init__(self, parent, choices, now, width, changed=None, unknown=str):
        choices = dict(choices) if now in choices else {**choices, now: unknown(now)}
        super().__init__(parent, state="readonly", width=width, values=list(choices.values()))
        self.choices = list(choices)
        self.current(self.choices.index(now))

        def chosen(event):
            self.selection_clear()
            if changed is not None:
                changed()
        self.bind("<<ComboboxSelected>>", chosen)
        self.bind("<MouseWheel>", lambda e: "break")        # (the list of actions scrolls)

    @property
    def value(self):
        return self.choices[self.current()]

    def set_value(self, value):
        if value in self.choices:
            self.current(self.choices.index(value))

    def refill(self, choices):
        """Other choices; the first, if what was chosen isn't one."""
        now = self.value
        self.choices = list(choices) or [""]
        self.configure(values=list(choices.values()) or ["Choose…"])
        self.current(self.choices.index(now) if now in self.choices else 0)


class Card(ObsCard, ModCard, ChatCard, PollCard):
    """One action on the right. get() gives it as it is now; problem: why it can't stay like this, or ""."""

    def __init__(self, editor, action, holder=None):
        """holder: the editor, or the Then or Otherwise of an If (a Branch)."""
        self.editor, self.action, self.holder = editor, action, holder or editor
        self.depth = getattr(self.holder, "depth", 0)
        c = editor.colors
        self.bg, self.field = (c["PANEL"], c["BG"]) if self.depth % 2 == 0 else (c["BG"], c["PANEL"])
        self.frame = tk.Frame(self.holder.inside, bg=self.bg)
        tk.Frame(self.frame, bg=STRIPES.get(action["do"], c["MUTED"]), width=3).pack(side="left", fill="y")
        page = tk.Frame(self.frame, bg=self.bg)
        page.pack(side="left", fill="both", expand=True, padx=12 if not self.depth else 10, pady=(7, 10) if not self.depth else (5, 8))
        self.head = tk.Frame(page, bg=self.bg)
        self.head.pack(fill="x")
        self.number = tk.Label(self.head, bg=self.bg, fg=c["MUTED"], font=("Segoe UI", 10))
        self.number.pack(side="left")
        tk.Label(self.head, text=KINDS[action["do"]], bg=self.bg, fg=c["FG"], font=("Segoe UI", 10, "bold")).pack(side="left", padx=8 if not self.depth else 0)
        holder = self.holder
        for text, does in (("✕", lambda: holder.take_out(self)), ("▼", lambda: holder.move(self, 1)), ("▲", lambda: holder.move(self, -1))):
            label = tk.Label(self.head, text=text, bg=self.bg, fg=c["MUTED"], font=("Segoe UI", 10), cursor="hand2", padx=5)
            label.pack(side="right")
            label.bind("<Button-1>", lambda e, does=does: does())
            label.bind("<Enter>", lambda e: e.widget.configure(fg=c["FG"]))
            label.bind("<Leave>", lambda e: e.widget.configure(fg=c["MUTED"]))
        self.page, self.get = page, lambda: action
        getattr(self, "_" + action["do"], lambda: None)()

    def _row(self, text=""):
        row = tk.Frame(self.page, bg=self.bg)
        row.pack(fill="x", pady=(7, 0))
        if text:
            self._label(row, text).pack(side="left", padx=(0, 8))
        return row

    def _label(self, parent, text):
        c = self.editor.colors
        return tk.Label(parent, text=text, bg=self.bg, fg=c["MUTED"], font=("Segoe UI", 9), justify="left")

    def _entry(self, parent, text, width=20, words=True):
        box = entry(self.editor.colors, parent, text, width)
        box.configure(bg=self.field)
        if words:
            self.editor.knows_words(box)
        return box

    def _say(self):
        editor, action = self.editor, self.action
        ways = WAYS if editor.REPLY else {way: text for way, text in WAYS.items() if way != "reply"}
        way = Choice(self.head, ways, action["way"] if action["way"] in ways else "message", 18)
        way.pack(side="right", padx=8)
        box = TextBox(editor.colors, self.page, action["texts"], max(3, min(6, len(action["texts"]) + 1)))
        box.box.configure(bg=self.field)
        box.box.pack(fill="x", pady=(7, 0))
        editor.knows_words(box.box)
        row = tk.Frame(self.page, bg=self.bg)
        row.pack(fill="x", pady=(5, 0))
        self._label(row, "More lines:").pack(side="left")
        which = Choice(row, PICKS, action.get("pick", "random"), 30)
        which.pack(side="left", padx=8)
        self.box, self.get = box.box, lambda: {"do": "say", "texts": box.get(), "way": way.value, "pick": which.value}

    def _sound(self):
        player, action = self.editor.plugin.player, self.action
        choices = {"all": "A random one"}
        if player is not None:
            choices.update({"group:" + name: f"A random one of {name}" for name in player.groups()})
            choices.update({"sound:" + sound["id"]: sound["name"] for sound in player.sounds()})
        what = Choice(self._row(), choices, action["what"], 44, unknown=lambda w: action["name"] or "A sound that's gone")
        what.pack(side="left")
        if player is None:
            self._label(self.page, "Turn on the plugin Sound effects (1.1.0 or newer) to choose a sound.").pack(anchor="w", pady=(4, 0))
        self.get = lambda: {"do": "sound", "what": what.value, "name": what.get() if what.value != "all" else ""}

    def _alert(self):
        alerts, action = self.editor.plugin.obs_alerts, self.action
        looks = {**(alerts.variations if alerts is not None else OFF_LOOKS), ANY: "A different one each time"}
        look = Choice(self.head, looks, action["look"], 22, unknown=lambda look: look.capitalize())
        look.pack(side="right", padx=8)
        boxes = []
        for text, key in (("Big", "title"), ("Under it", "text")):
            row = self._row()
            label = self._label(row, text)
            label.configure(width=8, anchor="w")
            label.pack(side="left")
            boxes.append(self._entry(row, action[key]))
            boxes[-1].pack(side="left", fill="x", expand=True, ipady=3)
        row = self._row()
        label = self._label(row, "Picture")
        label.configure(width=8, anchor="w")
        label.pack(side="left")
        picture = Choice(row, ALERT_PICTURES, action.get("picture", ""), 30)
        picture.pack(side="left")
        if alerts is None:
            self._label(self.page, "Turn on the plugin OBS overlay to see alerts on your stream.").pack(anchor="w", pady=(4, 0))
        self.box, self.get = boxes[0], lambda: {"do": "alert", "look": look.value, "title": " ".join(boxes[0].get().split()),
                                                "text": " ".join(boxes[1].get().split()), "picture": picture.value}

    def _count(self):
        row = self._row("{count} goes up by")
        box = self._entry(row, str(self.action["by"]), 6, words=False)
        box.pack(side="left", ipady=3)
        self._label(row, "With -1 it goes down.").pack(side="left", padx=8)
        self.box, self.get = box, lambda: {"do": "count", "by": number(box.get(), 1)}

    def _set(self):
        row = self._row("{count} becomes")
        box = self._entry(row, self.action["to"], 10)
        box.pack(side="left", ipady=3)
        self._label(row, "A number, or {text}: what they typed after it." if self.editor.VIEWER else "A number.").pack(side="left", padx=8)
        self.box, self.get = box, lambda: {"do": "set", "to": box.get().strip()}

    def _play_song(self):
        from .songplay import AFTER, WHAT, WHEN, TheirSongs, named
        api, action, win = self.editor.plugin.api, dict(self.action), self.editor.win
        chosen = {"path": action["path"], "list": action["list"], "name": action["name"]}
        what = Choice(self.head, WHAT, action["what"], 22, lambda: show())
        what.pack(side="right", padx=8)
        row = self._row()
        pick = ttk.Button(row, takefocus=0, width=40, command=lambda: choose())
        pick.pack(side="left")
        row = self._row("When")
        when = Choice(row, WHEN, action["when"], 22, lambda: show())
        when.pack(side="left")
        after_label = self._label(row, "After it")
        after = Choice(row, AFTER, action["after"], 20)
        ticks = {}
        for key, text in (("theirs", "Who has a song of their own (raiders) gets that one"), ("playing", "Only when music plays"),
                          ("hold", "!skip and the skip reward can't skip it")):
            ticks[key] = tk.BooleanVar(win, action.get(key, key != "playing"))
            tk.Checkbutton(self.page, text=text, variable=ticks[key], bg=self.bg, fg=self.editor.colors["FG"], selectcolor=self.field,
                           activebackground=self.bg, activeforeground=self.editor.colors["FG"], font=("Segoe UI", 9), takefocus=0,
                           highlightthickness=0, bd=0).pack(anchor="w", pady=(4, 0))
        row = self._row()
        theirs = self._label(row, "")
        theirs.pack(side="left")
        link = self._label(row, "Songs of raiders…")
        link.configure(fg=self.editor.colors["ACCENT"], cursor="hand2")
        link.pack(side="left", padx=8)
        link.bind("<Button-1>", lambda e: TheirSongs(self.editor.plugin, win, lambda: count()))

        def count():
            n = len(self.editor.plugin.song_player.theirs)
            theirs.configure(text=f"{n} viewer{'s' * (n != 1)} with a song of their own." if n else "Nobody has a song of their own yet.")

        def show():
            if what.value == "song":
                song = api.song(chosen["path"]) if chosen["path"] else None
                pick.configure(text=named(song)[:44] if song else "Choose a song…")
            else:
                name = api.list_name(chosen["list"]) if chosen["list"] is not None else None
                pick.configure(text=(name or ("A list that's gone" if chosen["list"] is not None else "Choose a list…"))[:44])
            if when.value == "now":
                after_label.pack(side="left", padx=(14, 8))
                after.pack(side="left")
            else:
                after_label.pack_forget()
                after.pack_forget()

        def choose():
            if what.value == "song":
                path = api.choose_song(win, "The song to play")
                if path:
                    chosen.update(path=path, name=named(api.song(path)))
                    show()
                return
            menu = tk.Menu(win, tearoff=False)

            def use(list_id):
                chosen.update(list=list_id, name=api.list_name(list_id) or "")
                show()
            api.list_menu(win, use, menu)
            menu.tk_popup(pick.winfo_rootx(), pick.winfo_rooty() + pick.winfo_height())
        show()
        count()
        self.get = lambda: {"do": "play_song", "what": what.value, **chosen, "when": when.value, "after": after.value,
                            **{key: bool(var.get()) for key, var in ticks.items()}}

    def problem_play_song(self):
        now = self.get()
        if now["what"] == "song" and not now["path"]:
            return "Play a song: choose the song."
        if now["what"] == "list" and now["list"] is None:
            return "Play a song: choose the list."
        return ""

    def _discord(self):
        row = self._row()
        box = self._entry(row, self.action["text"], 30)
        box.pack(side="left", fill="x", expand=True, ipady=3)
        self._label(self.page, "With the webhook of Settings › Discord. Nobody is called with @ by this.").pack(anchor="w", pady=(4, 0))
        if not self.editor.plugin.discord.link:
            self._label(self.page, "Paste the link of a Discord webhook first, in Settings › Discord.").pack(anchor="w", pady=(2, 0))
        self.box, self.get = box, lambda: {"do": "discord", "text": " ".join(box.get().split())}

    def _wall(self):
        from .wall import COUNTS, HOWS
        action = self.action
        how = Choice(self.head, {"": "As set for the emote wall", **HOWS}, action["how"], 22)
        how.pack(side="right", padx=8)
        row = self._row("Emotes")
        box = self._entry(row, action["emotes"], 24)
        box.pack(side="left", fill="x", expand=True, ipady=3)
        count = Choice(row, COUNTS, action["count"], 5, unknown=str)
        count.pack(side="right", padx=(8, 0))
        self._label(row, "How many").pack(side="right", padx=(8, 0))
        self._label(self.page, "Their names, such as Kappa catJAM. Empty: the emotes in their message, or else those used lately.").pack(anchor="w", pady=(4, 0))
        if self.editor.plugin.wall.obs is None:
            self._label(self.page, "Turn on the plugin OBS overlay (1.7.0 or newer) to see them on your stream.").pack(anchor="w", pady=(4, 0))
        self.box, self.get = box, lambda: {"do": "wall", "emotes": " ".join(box.get().split()), "count": count.value, "how": how.value}

    def _wait(self):
        pause = Choice(self.head, {n: f"{n} second{'s' * (n != 1)}" for n in PAUSES}, self.action["seconds"], 12,
                       unknown=lambda n: f"{n} seconds")
        pause.pack(side="right", padx=8)
        self.get = lambda: {"do": "wait", "seconds": pause.value}

    # ------------------------------------------------------------ If, and variables
    def _if(self):
        c, rows = self.editor.colors, []
        tests = tk.Frame(self.page, bg=self.bg)
        tests.pack(fill="x")
        more = tk.Label(self.page, text="+ and also…", bg=self.bg, fg=c["ACCENT"], font=("Segoe UI", 9), cursor="hand2")

        def add_test(test, first=False):
            row = tk.Frame(tests, bg=self.bg)
            row.pack(fill="x", pady=(7, 0))
            if not first:
                self._label(row, "and also").pack(side="left", padx=(0, 6))
            left = self._entry(row, test["left"], 14)
            left.pack(side="left", ipady=3)
            right = self._entry(row, test.get("right", ""), 14)

            def kind_changed():
                if kind.value in ALONE:
                    right.pack_forget()
                elif not right.winfo_manager():
                    right.pack(side="left", fill="x", expand=True, ipady=3, padx=(8, 0), before=gone)
            kind = Choice(row, TESTS, test["test"], 12, kind_changed)
            kind.pack(side="left", padx=(8, 0))
            gone = tk.Label(row, text="✕" if not first else "", bg=self.bg, fg=c["MUTED"], font=("Segoe UI", 10), cursor="hand2" if not first else "",
                            padx=5)
            gone.pack(side="right")
            one = {"row": row, "get": lambda: {"left": left.get().strip(), "test": kind.value,
                                               "right": right.get().strip() if kind.value not in ALONE else ""}}
            if not first:
                gone.bind("<Button-1>", lambda e: (row.destroy(), rows.remove(one), show_more(), self.editor.refit()))
            kind_changed()
            rows.append(one)
            if first:
                self.box = left

        def show_more():
            more.pack_forget() if len(rows) >= MOST_TESTS else more.pack(anchor="w", pady=(5, 0), before=self.then.frame)

        for n, test in enumerate(self.action["tests"] or [{"left": "", "test": "is", "right": ""}]):
            add_test(test, not n)
        more.bind("<Button-1>", lambda e: (add_test({"left": "{user}", "test": "is", "right": ""}), show_more(), self.editor.refit()))
        self.then, self.other = Branch(self, "THEN", self.action["then"]), Branch(self, "OTHERWISE", self.action["else"])
        show_more()
        self.get = lambda: {"do": "if", "tests": [one["get"]() for one in rows], "then": self.then.get(), "else": self.other.get()}

    def _switch(self):
        c, action, cases = self.editor.colors, self.action, []
        row = self._row("Look at")
        look = self._entry(row, action["look"], 18)
        look.pack(side="left", ipady=3)
        self._label(row, "such as {text}: what they typed").pack(side="left", padx=(8, 0))
        self.box = look
        ticks = {}
        line = self._row()
        for key, text in (("any_case", "Upper or lower case doesn't matter"), ("first_word", "Only the first word")):
            ticks[key] = tk.BooleanVar(self.editor.win, action.get(key, key == "any_case"))
            tk.Checkbutton(line, text=text, variable=ticks[key], bg=self.bg, fg=c["FG"], selectcolor=self.field, activebackground=self.bg,
                           activeforeground=c["FG"], font=("Segoe UI", 9), takefocus=0, highlightthickness=0, bd=0).pack(side="left", padx=(0, 12))
        add = tk.Label(self.page, text="+ Add a case", bg=self.bg, fg=c["ACCENT"], font=("Segoe UI", 9), cursor="hand2")

        def order():
            add.pack_forget()
            for case in cases:
                case.frame.pack_forget()
            for n, case in enumerate(cases, 1):
                case.frame.pack(fill="x", pady=(9, 0), before=self.default.frame)
                case.number.configure(text=f"CASE {n}")
            if len(cases) < MOST_CASES:
                add.pack(anchor="w", pady=(7, 0), before=self.default.frame)

        def move(case, by):
            at = cases.index(case)
            if 0 <= at + by < len(cases):
                cases.insert(at + by, cases.pop(at))
                order()

        def take_out(case):
            cases.remove(case)
            case.frame.destroy()
            order()
            self.editor.refit()

        def add_case(case):
            branch = Branch(self, "", case["actions"])
            body = branch.inside.master
            body.winfo_children()[0].destroy()         # (its title: the case has its own line)
            head = tk.Frame(body, bg=self.bg)
            head.pack(fill="x", before=branch.inside)
            branch.number = tk.Label(head, bg=self.bg, fg=c["MUTED"], font=("Segoe UI", 8, "bold"), width=7, anchor="w")
            branch.number.pack(side="left")
            self._label(head, "it").pack(side="left", padx=(0, 6))
            test = Choice(head, CASE_TESTS, case["test"], 12)
            test.pack(side="left")
            value = self._entry(head, case.get("value", ""), 14, words=False)
            value.pack(side="left", fill="x", expand=True, ipady=3, padx=(8, 0))
            for text, does in (("✕", lambda: take_out(branch)), ("▼", lambda: move(branch, 1)), ("▲", lambda: move(branch, -1))):
                label = tk.Label(head, text=text, bg=self.bg, fg=c["MUTED"], font=("Segoe UI", 10), cursor="hand2", padx=5)
                label.pack(side="right")
                label.bind("<Button-1>", lambda e, does=does: does())
            branch.case = lambda: {"test": test.value, "value": value.get().strip(), "actions": branch.get()}
            branch.value = value
            cases.append(branch)
            return branch

        for case in action["cases"]:
            add_case(case)
        self.default = Branch(self, "DEFAULT · WHEN NO CASE FITS (ALSO WHEN IT'S EMPTY)", action["default"])
        self.cases = cases
        order()

        def new_case():
            branch = add_case({"test": "is", "value": "", "actions": []})
            order()
            self.editor.refit()
            branch.value.focus_set()
        add.bind("<Button-1>", lambda e: new_case())
        self.get = lambda: {"do": "switch", "look": look.get().strip(), "cases": [case.case() for case in cases],
                            "default": self.default.get(), "any_case": ticks["any_case"].get(), "first_word": ticks["first_word"].get()}

    def _var(self):
        names = sorted(self.editor.plugin.variables.all)
        row = self._row()
        name = ttk.Combobox(row, values=[f"{{var.{n}}}" for n in names], width=18)
        name.insert(0, f"{{var.{self.action['name']}}}" if self.action["name"] else "")
        name.bind("<MouseWheel>", lambda e: "break")
        name.pack(side="left")
        how = Choice(row, HOWS, self.action["how"], 12)
        how.pack(side="left", padx=8)
        to = self._entry(row, self.action["to"], 16)
        to.pack(side="left", fill="x", expand=True, ipady=3)
        self._note("Type a new name for a new variable. “Goes up by” and “goes down by” take a number.").pack(anchor="w", pady=(4, 0))
        self.box, self.name_box = name, name
        self.get = lambda: {"do": "var", "name": var_name(name.get()), "how": how.value, "to": to.get().strip()}

    def problem(self):
        now = self.get()
        if needs_obs(now):
            return obs_problem(now)
        if now["do"].startswith("mod_"):
            return mod_problem(now)
        if now["do"] == "if":
            if any(not test["left"] for test in now["tests"]):
                return "Type what the If is about, such as {obs.scene} or {text}."
            return self.then.problem() or self.other.problem()
        if now["do"] == "switch":
            if not now["look"]:
                return "Type what the Switch looks at, such as {text}."
            empty = next((n for n, case in enumerate(now["cases"], 1) if not case["value"]), None)
            if empty:
                return f"Type what case {empty} of the Switch is, or take it out with ✕."
            return next(filter(None, (case.problem() for case in self.cases)), "") or self.default.problem()
        if now["do"] == "play_song":
            return self.problem_play_song()
        if now["do"] == "var" and not now["name"]:
            return "Type the name of the variable, or take that out with ✕."
        if now["do"] in POLL_MENU[0] and not now["saved"]:
            return "Save one first in the tool Polls, or take that out with ✕."
        if now["do"] == "discord" and not now["text"].strip(" …"):
            return "Type what it posts on Discord, or take that out with ✕."
        if now["do"] == "say" and not now["texts"]:
            return "Type what it should say, or take that out with ✕."
        if now["do"] == "alert" and not now["title"]:
            return "Type the big text of the alert, or take it out with ✕."
        if now["do"] == "set" and not now["to"]:
            return "Type what the counter becomes, or take that out with ✕."
        return ""


class Branch:
    """The Then or the Otherwise of an If: a list of cards of its own."""

    def __init__(self, card, title, actions):
        self.card, self.editor, self.depth = card, card.editor, card.depth + 1
        c = self.editor.colors
        self.frame = tk.Frame(card.page, bg=card.bg)
        self.frame.pack(fill="x", pady=(9, 0))
        tk.Frame(self.frame, bg=c["TRACK_BG"], width=2).pack(side="left", fill="y")
        body = tk.Frame(self.frame, bg=card.bg)
        body.pack(side="left", fill="both", expand=True, padx=(10, 0))
        tk.Label(body, text=title, bg=card.bg, fg=c["MUTED"], font=("Segoe UI", 8, "bold")).pack(anchor="w")
        self.inside = tk.Frame(body, bg=card.bg)
        self.inside.pack(fill="x")
        self.add_button = ttk.Button(body, text="Add…  ▾", takefocus=0, command=self._choose)
        self.add_button.pack(anchor="w", pady=(6, 0))
        self.cards = [Card(self.editor, action, self) for action in actions]
        self._order()

    def _order(self):
        for card in self.cards:
            card.frame.pack_forget()
            card.frame.pack(fill="x", pady=(5, 0))
        self.add_button.state(["disabled" if len(self.cards) >= MOST_ACTIONS else "!disabled"])

    def _choose(self):
        kind_menu(self.editor.win, self.add_button, self.editor.MENU, self.add, self.depth < DEEPEST, self.editor.VIEWER)

    def add(self, kind):
        card = Card(self.editor, new_action(kind), self)
        self.cards.append(card)
        self._order()
        self.editor.refit()
        if hasattr(card, "box"):
            card.box.focus_set()

    def take_out(self, card):
        self.cards.remove(card)
        card.frame.destroy()
        self._order()
        self.editor.refit()

    def move(self, card, by):
        at = self.cards.index(card)
        if 0 <= at + by < len(self.cards):
            self.cards.insert(at + by, self.cards.pop(at))
            self._order()

    def get(self):
        return [card.get() for card in self.cards]

    def problem(self):
        return next(filter(None, (card.problem() for card in self.cards)), "")


class Editor:
    WHAT, LIST, VIEWER = "", "", True       # VIEWER: does a viewer start it?
    BEGIN = (new_action("say"),)            # what a new one does
    MENU, NUMBER = MENU, 1                  # what can be added, and the number of the first one
    HIGH = SIZE[1]
    START = "WHAT STARTS IT"
    REPLY = True                            # is there a message to reply to?
    HAPPENS = "THEN THIS HAPPENS"
    TABBED = False                          # two tabs: Command (what starts it, and what happens) and Settings (see _settings)

    def __init__(self, plugin, over, item):
        self.plugin, self.item = plugin, item
        self.new = plugin.item(item["id"]) is None
        api, colors = plugin.api, plugin.api.colors()
        self.colors, self.cards, self._box = colors, [], None
        high = min(self.HIGH, over.winfo_screenheight() - 100)
        win = self.win = api.open_window(item["name"] or f"New {self.WHAT}", f"{SIZE[0]}x{high}")
        win.withdraw()
        win.transient(over)
        win.minsize(840, 600)
        whole = ttk.Frame(win, padding=(24, 18))
        whole.pack(fill="both", expand=True)
        buttons = ttk.Frame(whole)
        buttons.pack(side="bottom", fill="x", pady=(14, 0))
        body, self.tab, self._tabs, self._tab_pages = whole, "", {}, {}
        if self.TABBED:
            strip = ttk.Frame(whole)
            strip.pack(side="top", fill="x", pady=(0, 14))
            for name in TABS:
                label = self._tabs[name] = tk.Label(strip, text=name, font=("Segoe UI", 10), padx=14, pady=5, cursor="hand2")
                label.pack(side="left", padx=(0, 5))
                label.bind("<Button-1>", lambda e, name=name: self.show_tab(name))
                self._tab_pages[name] = ttk.Frame(whole)
            body = self._tab_pages[TABS[0]]
        left = ttk.Frame(body, width=LEFT)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        right = ttk.Frame(body)
        right.pack(side="left", fill="both", expand=True, padx=(30, 0))

        self._head(left, self.START, 0)
        self._starts(left)
        if self.TABBED:
            self.summary = ttk.Label(left, style="Muted.TLabel", wraplength=LEFT - 10, justify="left")
            self.summary.pack(anchor="w", pady=(14, 0))
            second = self._tab_pages[TABS[1]]
            halves = []
            for n in (0, 1):
                half = ttk.Frame(second, width=LEFT + 20)
                half.pack(side="left", fill="y", padx=(0, 40) if not n else 0)
                half.pack_propagate(False)
                halves.append(half)
            self._settings(*halves)
            self.show_tab(TABS[0])
        else:
            self._more(left)

        self._head(right, self.HAPPENS, 0)
        low = ttk.Frame(right)
        low.pack(side="bottom", fill="x", pady=(8, 0))
        self.add_button = ttk.Button(low, text="Add…  ▾", takefocus=0, command=self._choose)
        self.add_button.pack(side="left", anchor="n")
        self.told = ttk.Label(low, style="Muted.TLabel", wraplength=400, justify="left")
        self.told.pack(side="left", padx=14)
        self.bar = ttk.Scrollbar(right, orient="vertical")
        self.canvas = tk.Canvas(right, bg=colors["BG"], highlightthickness=0, width=10, height=10, yscrollincrement=1,
                                yscrollcommand=self.bar.set)
        self.bar.configure(command=self.canvas.yview)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inside = tk.Frame(self.canvas, bg=colors["BG"])
        self._inside = self.canvas.create_window(0, 0, anchor="nw", window=self.inside)
        for widget in (self.inside, self.canvas):
            widget.bind("<Configure>", lambda e: self._fit())
        win.bind("<MouseWheel>", self._wheel)
        self._first()
        for action in item["do"] or self.BEGIN:
            self.cards.append(Card(self, action))
        self._order()
        effects = plugin.effects
        if effects is not None:
            effects.use(self, True)             # (connects with OBS while it's open, also if nothing used OBS yet)
            effects.look(self._obs_known)

        self._left_button(buttons)
        ttk.Button(buttons, text="Save", style="Accent.TButton", command=self.save).pack(side="right")
        ttk.Button(buttons, text="Cancel", command=self.close).pack(side="right", padx=8)
        ttk.Button(buttons, text="Try it", command=self.try_it).pack(side="right")
        self.wrong = ttk.Label(buttons, foreground=RED, wraplength=480, justify="left")
        self.wrong.pack(side="left", padx=14)
        win.bind("<Return>", lambda e: self.save())
        win.bind("<Escape>", lambda e: self.close())
        win.protocol("WM_DELETE_WINDOW", self.close)
        win.update_idletasks()
        win.geometry(f"+{max(0, over.winfo_rootx() + (over.winfo_width() - SIZE[0]) // 2)}"
                     f"+{max(0, over.winfo_rooty() + (over.winfo_height() - high) // 3)}")
        win.deiconify()
        wait_over(win, over)
        self.name.focus_set()

    def show_tab(self, name):
        c, self.tab = self.colors, name
        for one, label in self._tabs.items():
            label.configure(bg=c["TRACK_BG" if one == name else "PANEL"], fg=c["ACCENT" if one == name else "FG"])
            if one != name:
                self._tab_pages[one].pack_forget()
        self._tab_pages[name].pack(fill="both", expand=True)
        if name == TABS[0]:
            self.summary.configure(text=self._summary())

    def _settings(self, left, right):
        """The tab Settings, in two halves."""

    def _summary(self):
        """A short line of what's on the tab Settings, on the tab Command."""
        wait, now = self.wait.value, self._said()
        parts = [f"Wait {WAITS.get(wait, f'{wait} seconds').lower()}" if wait else "No wait"]
        game = getattr(self, "game", None)
        if game is not None:
            parts.append("only while you play " + game.get().strip() if game.get().strip() not in ("", ANY_GAME) else "any game")
        if now["says"]:
            parts.append("also when they say “" + "”, “".join(now["says"][:2]) + "”" + (" …" if len(now["says"]) > 2 else ""))
        say, use = self.shared_say.value, self.shared_use.value
        other = "as in Settings" if not (say or use) else f"answers seen there: {SHARED[say].replace('As', 'as')}, can be used there: {SHARED[use].replace('As', 'as')}".replace("Yes", "yes").replace("No", "no")
        return "ON THE TAB SETTINGS\n" + " · ".join(parts) + "\nOther chats: " + other

    def _more(self, left):
        """What else is on the left."""
        self._head(left, "COUNTER")
        self._counter(left)
        self._words_list(left)

    def _words_list(self, left):
        """(The words themselves are in the list that { opens in a text.)"""
        ttk.Label(left, style="Muted.TLabel", text="Type { in a text for the words you can use, such as {user}.").pack(anchor="w", pady=(16, 0))

    def _first(self):
        """What always happens first."""

    def _left_button(self, buttons):
        if not self.new:
            ttk.Button(buttons, text="Remove…", command=self._remove).pack(side="left")

    @property
    def words(self):
        return [*(VIEWER if self.VIEWER else ()), *ALWAYS, *GOAL, *self.more_words]

    @property
    def more_words(self):
        league = self.plugin.league
        return [*OBS, MODERATION[0], *LAST, *([(f"lol.{name}", about) for name, about in LEAGUE_WORDS.items()] if league.used or league.on and league.rule(
            "when") == "league" else ()), *var_words(self.plugin.variables.all)[:MOST_VAR_WORDS]]

    def knows_words(self, box):
        self.plugin.api.field_menu(box, self.words)
        box.bind("<FocusIn>", lambda e: setattr(self, "_box", box), add="+")

    # ------------------------------------------------------------ the left side
    def _keywords(self, page):
        """What somebody can say instead of the command."""
        item = self.item
        self.says = self._field(page, "Words" if self.TABBED else "Or when they say", ", ".join(item.get("says", [])))
        self.whole = Choice(self._row(page, "Where"), {False: "Anywhere in a message", True: "The whole message"}, item.get("whole", False), 23)
        self.whole.pack(side="right")
        ttk.Label(page, style="Muted.TLabel", text="Commas between them. At most once in 30 seconds.").pack(anchor="w", pady=(0, 2))

    def _shared(self, page, top=16):
        """Stream together: in the other chats of a shared chat."""
        item = self.item
        self._head(page, "IN OTHER CHATS (STREAM TOGETHER)", top)
        self.shared_say = Choice(self._row(page, "Answers seen there"), SHARED, item.get("shared_say") or "", 23)
        self.shared_use = Choice(self._row(page, "Can be used there"), SHARED, item.get("shared_use") or "", 23)
        for box in (self.shared_say, self.shared_use):
            box.pack(side="right")
        ttk.Label(page, style="Muted.TLabel", wraplength=LEFT - 10, justify="left",
                  text="“As in Settings”: as chosen on the page Settings, on the tab General. Viewers of other chats are ordinary viewers here.").pack(anchor="w", pady=(0, 2))

    def _shared_now(self):
        return {"shared_say": self.shared_say.value, "shared_use": self.shared_use.value}

    def _said(self):
        return {"says": sentences(self.says.get()) if self.says is not None else [], "whole": self.says is not None and self.whole.value}

    @staticmethod
    def _head(page, text, top=16):
        ttk.Label(page, text=text, style="Section.TLabel").pack(anchor="w", pady=(top, 8))

    @staticmethod
    def _row(page, text):
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(0, 7))
        ttk.Label(row, text=text).pack(side="left")
        return row

    def _field(self, page, text, value):
        box = entry(self.colors, self._row(page, text), value, 24)
        box.pack(side="right", ipady=3)
        return box

    def _counter(self, page):
        item, plugin = self.item, self.plugin
        others = {one["id"]: f"That of {one['name']}" for one in plugin.items if one["id"] != item["id"] and not one["counter"]}
        self.counter = Choice(self._row(page, "It uses"), {"": "Its own counter", **others},
                              item["counter"] if item["counter"] in others else "", 23, self._other_counter)
        self.counter.pack(side="right")
        row = self._row(page, "{count} is now")
        self.zero_button = ttk.Button(row, text="Back to 0", takefocus=0, command=lambda: self._show_count(0))
        self.zero_button.pack(side="right")
        self.count = entry(self.colors, row, "", 10)
        self.count.pack(side="right", padx=8, ipady=3)
        self.ticks = {}
        for key, text in (("zero", "Back to 0 when a stream starts"), ("per_game", "A counter for each game")):
            var = tk.BooleanVar(self.win, item[key])
            tick = ttk.Checkbutton(page, text=text, variable=var, takefocus=0)
            tick.pack(anchor="w", pady=(0, 3))
            self.ticks[key] = var, tick
        self._other_counter()

    def _show_count(self, value):
        self.count.configure(state="normal")
        self.count.delete(0, "end")
        self.count.insert(0, str(value))

    def _other_counter(self):
        own = not self.counter.value
        self._counted = str(self.plugin.counters.read({**self.item, "counter": self.counter.value}))
        self._show_count(self._counted)
        for widget in (self.count, self.zero_button, *(tick for _, tick in self.ticks.values())):
            widget.configure(state="normal" if own else "disabled")

    # ------------------------------------------------------------ the right side
    def _fit(self):
        self.canvas.itemconfigure(self._inside, width=self.canvas.winfo_width())
        high = self.inside.winfo_reqheight()
        self.canvas.configure(scrollregion=(0, 0, 10, max(high, 1)))
        if high > self.canvas.winfo_height() > 10:
            self.bar.pack(side="right", fill="y", before=self.canvas, padx=(6, 0))
        else:
            self.bar.pack_forget()
            self.canvas.yview_moveto(0)

    def _wheel(self, event):
        if self.inside.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.yview_scroll(int(-event.delta / 120 * 40), "units")

    def _order(self):
        for n, card in enumerate(self.cards, self.NUMBER):
            card.frame.pack_forget()
            card.frame.pack(fill="x", pady=(0, 6))
            card.number.configure(text=str(n))
        self.add_button.state(["disabled" if len(self.cards) >= MOST_ACTIONS else "!disabled"])

    def add(self, kind):
        card = Card(self, new_action(kind))
        self.cards.append(card)
        self._order()
        self.win.update_idletasks()
        self._fit()
        self.canvas.yview_moveto(1)
        if hasattr(card, "box"):
            card.box.focus_set()

    def take_out(self, card):
        self.cards.remove(card)
        card.frame.destroy()
        self._order()

    def move(self, card, by):
        at = self.cards.index(card)
        if 0 <= at + by < len(self.cards):
            self.cards.insert(at + by, self.cards.pop(at))
            self._order()

    def _choose(self):
        kind_menu(self.win, self.add_button, self.MENU, self.add, viewer=self.VIEWER)

    def refit(self):
        """(Something in a card got higher or lower.)"""
        self.win.update_idletasks()
        self._fit()

    # ------------------------------------------------------------ done
    def now(self):
        """The item as it's in the window, without its counter."""
        return {"do": [card.get() for card in self.cards], "counter": self.counter.value,
                **{key: bool(var.get()) for key, (var, _) in self.ticks.items()}, **self._started()}

    def _problem(self, now):
        if not self.cards:
            return "Add something that happens."
        return next(filter(None, (card.problem() for card in self.cards)), "")

    def try_it(self):
        """Do it once, for real but without counting. (Also while everything is paused, or the stream is off.)"""
        self.wrong.configure(text="")
        told = []

        def say(text):
            told.append(text)
            if self.win.winfo_exists():
                self.told.configure(text="\n".join(told[-4:]))
        self.told.configure(text="")
        streamer = self.plugin.streamer if self.VIEWER else ""
        item = {**copy.deepcopy(self.item), **self.now()}
        run = Run(self.plugin, item, streamer, "", test=True, told=say)
        if not item["counter"]:
            run.trial = number(self.count.get(), 0)
        run.start()
        if not told:
            say("Done." if item["do"] else "Nothing happens yet.")

    def save(self):
        now = self.now()
        problem = self._problem(now)
        if problem:
            self.wrong.configure(text=problem)
            return
        plugin, item = self.plugin, self.plugin.item(self.item["id"]) or self.item      # (its counter goes on meanwhile)
        item = {**item, **now}
        if not item["counter"] and self.count.get().strip() != self._counted:
            value = number(self.count.get(), 0)
            if item["per_game"]:
                item["games"] = {**item["games"], plugin.counters.game(): value}
            else:
                item["count"] = value
        if item["counter"]:
            for other in plugin.items:          # (those that used its counter go on with the same one)
                if other["counter"] == item["id"]:
                    other["counter"] = item["counter"]
        self.close()
        plugin.keep(self.LIST, item)
        self._saved(item)

    def _saved(self, item):
        pass

    def _remove(self):
        if messagebox.askyesno("Remove", f"Remove {self.item['name']}?", parent=self.win):
            self.close()
            self.plugin.remove(self.item)

    def _obs_known(self, holder=None):
        """OBS told what it has: the cards about it show that in their lists."""
        holder = holder or self
        if not self.win.winfo_exists():
            return
        for at, card in enumerate(holder.cards):
            if isinstance(card, Card) and needs_obs(card.action):
                action = card.get()
                card.frame.destroy()
                holder.cards[at] = Card(self, action, holder)
            elif isinstance(card, Card) and card.action["do"] == "if":
                self._obs_known(card.then)
                self._obs_known(card.other)
            elif isinstance(card, Card) and card.action["do"] == "switch":
                for branch in (*card.cases, card.default):
                    self._obs_known(branch)
        holder._order()

    def close(self):
        effects = self.plugin.effects
        if effects is not None:
            effects.use(self, False)
        self.win.destroy()


ANY_GAME = "Any game"


class CommandEditor(Editor):
    WHAT, LIST, HIGH, TABBED = "command", "commands", 760, True

    def _starts(self, page):
        item = self.item
        self.name = self._field(page, "Command", item["name"])
        self.also = self._field(page, "Also as", ", ".join(item["also"]))
        self.who = Choice(self._row(page, "Who can use it"), WHO, item["who"], 23)
        self.who.pack(side="right")

    def _settings(self, left, right):
        item = self.item
        self._head(left, "WAIT", 0)
        self.wait = Choice(self._row(left, "Wait"), WAITS, item["wait"], 23, unknown=lambda n: f"{n} seconds")
        self.wait.pack(side="right")
        self._head(left, "ONLY WHILE")
        self.game = self._game_box(left, item)
        self._head(left, "OR WHEN THEY SAY")
        self._keywords(left)
        self._shared(right, top=0)
        self._on_discord(right)
        self._more(right)

    def _on_discord(self, page):
        """With the plugin Discord bot: this command as a / command in your Discord server too."""
        item = self.item
        self._head(page, "ON DISCORD")
        self.discord = tk.BooleanVar(self.win, bool(item.get("discord")))
        self.discord_actions = tk.BooleanVar(self.win, bool(item.get("discord_actions")))
        ttk.Checkbutton(page, text="Also on Discord, as a / command", variable=self.discord, takefocus=0).pack(anchor="w")
        ttk.Checkbutton(page, text="Let Discord start the actions too (sound, alert, OBS)", variable=self.discord_actions,
                        takefocus=0).pack(anchor="w", pady=(2, 0))
        ttk.Label(page, style="Muted.TLabel", wraplength=LEFT - 10, justify="left",
                  text="With the plugin Discord bot: the same answer and counter, {user} is the Discord name, the wait is shared. "
                       "Without the second tick only the text is sent; with it, only for the role chosen in Settings › Discord bot › "
                       "Commands. Moderation and chat actions never run from Discord.").pack(anchor="w", pady=(2, 0))

    def _game_box(self, page, item):
        """Only while one of these games is on Twitch: type them, or choose the one that's on now or one of another command."""
        twitch = self.plugin.twitch
        known = [twitch.stream["game"]] if twitch is not None and twitch.stream["game"] else []
        known += [game for one in self.plugin.settings["commands"] for game in games(one)]
        box = ttk.Combobox(self._row(page, "Only while you play"), width=24, values=[ANY_GAME, *dict.fromkeys(known)])
        box.set(", ".join(games(item)) or ANY_GAME)
        box.pack(side="right")
        box.bind("<<ComboboxSelected>>", lambda e: box.selection_clear())
        return box

    def _started(self):
        name = word(self.name.get())
        game = ", ".join(one for one in (part.strip() for part in self.game.get().split(",")) if one and one.casefold() != ANY_GAME.casefold())
        return {"name": name, "also": [one for one in words(self.also.get()) if one != name], **self._said(), "who": self.who.value, "wait": self.wait.value,
                "game": game[:200], **self._shared_now(), "discord": bool(self.discord.get()), "discord_actions": bool(self.discord_actions.get())}

    def _problem(self, now):
        chat = self.plugin.chat
        if not now["name"]:
            return "Type the command, such as !hug."
        if self.new and len(chat.list) >= MOST:
            return "There are too many commands."
        return next(filter(None, (chat.problem(name, self.item) for name in (now["name"], *now["also"]))), "") or \
            self.plugin.keywords.problem(now["says"], self.item) or super()._problem(now)


class TimerEditor(Editor):
    WHAT, LIST, VIEWER, REPLY = "timer", "timers", False, False

    def _starts(self, page):
        item = self.item
        self.name = self._field(page, "Name", item["name"])
        self.when = Choice(self._row(page, "When"), WHEN, timer_when(item), 23, self._when_chosen)
        self.when.pack(side="right")
        self._every_rows = [self._row(page, "Every"), self._row(page, "After at least")]
        self.every = Choice(self._every_rows[0], {n: f"{n} minutes" for n in EVERY}, item["every"], 23, unknown=lambda n: f"{n} minutes")
        self.after = Choice(self._every_rows[1], {n: f"{n} messages in chat" if n else "No minimum" for n in AFTER},
                            item["after"], 23, unknown=lambda n: f"{n} messages in chat")
        for box in (self.every, self.after):
            box.pack(side="right")
        self.requests = tk.BooleanVar(self.win, item["requests"])
        self._every_rows.append(ttk.Checkbutton(page, text="Only while song requests are open", variable=self.requests, takefocus=0))
        self._ads_row = self._row(page, "How long before")
        self.before = Choice(self._ads_row, {n: f"{n} minute{'s' * (n != 1)}" for n in BEFORE}, item.get("before", 1), 23)
        self.before.pack(side="right")
        self._when_note = ttk.Label(page, style="Muted.TLabel", wraplength=330, justify="left")
        self._place = ttk.Frame(page)           # (where the rows go back)
        self._place.pack(fill="x")
        self._when_chosen()

    def _when_chosen(self):
        kind = self.when.value
        for row in (*self._every_rows, self._ads_row, self._when_note):
            row.pack_forget()
        if kind == "every":
            for row in self._every_rows:
                row.pack(fill="x", pady=(0, 7), before=self._place) if not isinstance(row, ttk.Checkbutton) else row.pack(anchor="w", pady=(2, 0), before=self._place)
        elif kind == "ads":
            self._ads_row.pack(fill="x", pady=(0, 7), before=self._place)
        self._when_note.configure(text={"start": "Once, when Twitch says your stream started (not when the player starts during a stream).",
                                   "end": "Once, when Twitch says your stream ended.",
                                   "ads": "Twitch says when its next ad comes. Use {minutes} (how long until it) and {length} (how long it takes). "
                                          "The tool Chat shows it coming, with Snooze."}.get(kind, ""))
        if kind != "every":
            self._when_note.pack(anchor="w", pady=(6, 0), before=self._place)

    def _started(self):
        return {"name": " ".join(self.name.get().split())[:40], "when": self.when.value, "every": self.every.value, "after": self.after.value,
                "requests": bool(self.requests.get()), "before": self.before.value}

    def _problem(self, now):
        return super()._problem(now) if now["name"] else "Type a name for this timer."

    def _saved(self, item):
        if self.new or item["every"] != self.item["every"]:
            self.plugin.timers.restart(item)


class Webhook:
    """For !clip: where else the clip goes."""

    def __init__(self, editor, left):
        self.editor, plugin = editor, editor.plugin
        kept = plugin.ours.setting("clip", "webhook") or {}
        editor._head(left, "THE CLIP")
        self.length = Choice(editor._row(left, "How long"), {n: f"{n} seconds" for n in (5, 10, 15, 20, 30, 45, 60)},
                             plugin.ours.setting("clip", "length") or 30, 12)
        self.length.pack(side="right")
        self.alert = tk.BooleanVar(editor.win, bool(plugin.ours.setting("clip", "alert")))
        ttk.Checkbutton(left, text="An alert on stream: “… made a clip”", variable=self.alert, takefocus=0).pack(anchor="w", pady=(4, 0))
        editor._head(left, "ALSO TO DISCORD, OR ANOTHER WEBHOOK")
        self.link = entry(editor.colors, left, kept.get("link", ""))
        self.link.pack(fill="x", ipady=3)
        ttk.Label(left, style="Muted.TLabel", wraplength=LEFT - 10, justify="left", text="Discord: a channel's settings › Integrations › "
                  "Webhooks › Copy Webhook URL. Keep it to yourself.").pack(anchor="w", pady=(4, 6))
        self.text = self._entry(left, "It says", kept.get("text") or webhook.TEXT)
        self.name = self._entry(left, "Name", kept.get("name", webhook.NAME))
        self.picture = tk.BooleanVar(editor.win, kept.get("picture", True))
        ttk.Checkbutton(left, text="With the Twitch picture of who made it", variable=self.picture, takefocus=0).pack(anchor="w")
        self.song = tk.BooleanVar(editor.win, kept.get("song", True))
        ttk.Checkbutton(left, text="Name the song that was playing (VODs leave the music out)", variable=self.song,
                        takefocus=0).pack(anchor="w")
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(6, 0))
        ttk.Button(row, text="Send a test", takefocus=0, command=self._test).pack(side="left")
        self.told = ttk.Label(row, style="Muted.TLabel", wraplength=230, justify="left")
        self.told.pack(side="left", padx=10)

    def _entry(self, left, about, text):
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(0, 5))
        ttk.Label(row, text=about, width=8).pack(side="left")
        box = entry(self.editor.colors, row, text)
        box.pack(side="left", fill="x", expand=True, ipady=3)
        self.editor.plugin.api.field_menu(box, webhook.WORDS)
        return box

    def now(self):
        """(No name: that of the webhook.)"""
        return {"link": self.link.get().strip(), "text": " ".join(self.text.get().split()) or webhook.TEXT,
                "name": " ".join(self.name.get().split()), "picture": bool(self.picture.get()),
                "song": bool(self.song.get())}

    def problem(self):
        return webhook.problem(self.now()["link"])

    def save(self):
        self.editor.plugin.ours.change_standard("clip", webhook=self.now(), length=self.length.value, alert=bool(self.alert.get()))

    def _test(self):
        now, plugin = self.now(), self.editor.plugin
        wrong = self.problem() or ("" if now["link"] else "Paste the link first.")
        self.told.configure(text=wrong or "Sending…")
        if not wrong:
            plugin.stream_commands.to_webhook({"user": plugin.streamer, "link": "https://www.twitch.tv/" + plugin.streamer, "title": "A test",
                                               "song": plugin.stream_commands.song_now()}, "", now,
                                              lambda problem: self.told.winfo_exists() and self.told.configure(text=problem or "Sent!"))


class StandardEditor(Editor):
    """A standard command: what it does comes first, with its texts, and more can be added after that."""
    BEGIN, MENU, NUMBER = (), tuple(kinds for kinds in MENU if "count" not in kinds) + (("wait",),), 2
    TABBED = True

    def _starts(self, page):
        one, plugin = self.item, self.plugin
        self.owner = plugin.standard.owner(one["owner"])
        self.name = self._field(page, "Command", one["name"])
        self.also = self._field(page, "Also as", ", ".join(one["also"]))
        self.who = Choice(self._row(page, "Who can use it"), one.get("whos") or WHO, one["who"], 23)
        self.who.pack(side="right")

    def _settings(self, left, right):
        one = self.item
        self._head(left, "WAIT", 0)
        self.wait = Choice(self._row(left, "Wait"), WAITS, one["wait"], 23, unknown=lambda n: f"{n} seconds")
        self.wait.pack(side="right")
        self.each = tk.BooleanVar(self.win, one["each"])
        ttk.Checkbutton(left, text="The wait is for each viewer", variable=self.each, takefocus=0).pack(anchor="w", pady=(2, 1))
        self.says = None
        if one["id"] not in NOT:
            self._head(left, "OR WHEN THEY SAY")
            self._keywords(left)
        self.ticks = {key: tk.BooleanVar(self.win, value) for key, (_, value) in one.get("ticks", {}).items()}
        if self.ticks:
            self._head(left, "MORE")
        for key, var in self.ticks.items():
            ttk.Checkbutton(left, text=one["ticks"][key][0], variable=var, takefocus=0).pack(anchor="w", pady=(2, 1))
        self._shared(right, top=0)
        self._more(right)

    def _more(self, left):
        one = self.item
        if "more" in one:
            title, about, button, does = one["more"]
            self._head(left, title)
            ttk.Label(left, style="Muted.TLabel", text=about, wraplength=LEFT - 10, justify="left").pack(anchor="w")
            ttk.Button(left, text=button, takefocus=0, command=lambda: self.save() and does()).pack(anchor="w", pady=(8, 0))
        self.hook = Webhook(self, left) if one["id"] == "streamhelper:clip" else None
        self.most = None
        if one["id"] == "streamhelper:volume":
            self.most = Choice(self._row(left, "The most mods can set"), {n: f"{n}%" for n in range(10, 101, 10)}, self.owner.setting("volume", "most") or MOST_VOLUME, 10)
            self.most.pack(side="right")
            ttk.Label(left, style="Muted.TLabel", wraplength=LEFT - 10, justify="left", text="Not for you. A number after it sets the volume, and + and − change it by 10.").pack(anchor="w")
        if one["id"] == "streamhelper:quote":
            ttk.Button(left, text="Quotes, and who can add them…", takefocus=0, command=lambda: self.save() and self.plugin.open_quotes()).pack(anchor="w", pady=(10, 0))
        self._league(left)
        self._head(left, "A STANDARD COMMAND")
        ttk.Label(left, style="Muted.TLabel", wraplength=LEFT - 10, justify="left", text="What it does can't be taken out, but you can add "
                  "things after it. Those only happen if it worked." + (
                      "\n\nRequests with channel points or Bits say the same texts." if one["id"] == "twitch:sr" else
                      "\n\nViewers can't use it." if "whos" in one and one.get("group") == "mods" else "")).pack(anchor="w")

    def _league(self, left):
        """What can be typed with one about League of Legends."""
        key, tag = self.item["key"], self.plugin.league.riot.tag()
        if self.item["owner"] != "streamhelper" or key not in LEAGUE:
            return
        name = self.item["name"]
        them = {"rank": (("", "yours"), (f" Zed#{tag}", "of that player"), (" Zed", f"of Zed#{tag}")),
                "mastery": (("", f"you, with {self.plugin.league.rule('champion')}" if self.plugin.league.rule("champion") else "you, with who you play now, or your best three"), (" Ahri", "you, with Ahri"), (f" Mika#{tag}", "the best three of that player"),
                            (f" Ahri Mika#{tag}", "that player, with Ahri"))}
        them["champion"] = them["rank"]
        if key in them:
            self._head(left, "WHOSE?")
            table = ttk.Frame(left)
            table.pack(fill="x")
            for n, (typed, about) in enumerate(them[key]):
                ttk.Label(table, text=name + typed).grid(row=n, column=0, sticky="nw", padx=(0, 14), pady=(0, 3))
                ttk.Label(table, text=about, style="Muted.TLabel", wraplength=LEFT - 185, justify="left").grid(row=n, column=1, sticky="nw", pady=(0, 3))
        text = ("Your Riot ID and your key are on the page League, on the tab Account. " + (
            "Without a Riot ID there, it needs a name. Answers are kept for a minute." if key in them else "It's always about you."))
        ttk.Label(left, style="Muted.TLabel", text=text, wraplength=LEFT - 10, justify="left").pack(anchor="w", pady=(8 if key in them else 14, 0))

    @property
    def words(self):
        own = {"song": "the song it's about", "count": "how often it worked"} if self.item["owner"] == "twitch" else {"count": "how often it worked"}
        return [(name, own.get(name, about)) for name, about in super().words]

    def _first(self):
        self.texts = TextCard(self, self.item, self.owner)
        self.texts.frame.pack(fill="x", pady=(0, 6))

    def _left_button(self, buttons):
        ttk.Button(buttons, text="Back to standard…", command=self._reset).pack(side="left")

    def _reset(self):
        if messagebox.askyesno("Back to standard", f"Make {self.item['name']} as it was at first: its name, rules and texts, and nothing "
                               "added to it?", parent=self.win):
            self.close()
            self.plugin.standard.reset(self.item)

    def now(self):
        name = word(self.name.get())
        return {"name": name, "also": [one for one in words(self.also.get()) if one != name], **self._said(), "who": self.who.value, "wait": self.wait.value,
                "each": bool(self.each.get()), "do": [card.get() for card in self.cards],
                "ticks": {key: bool(var.get()) for key, var in self.ticks.items()}, **self._shared_now()}

    def _problem(self, now):
        if not now["name"]:
            return "Type the command, such as !sr."
        names = [name for name in (now["name"], *now["also"]) if name != self.item["name"].casefold()]
        return next(filter(None, (self.plugin.chat.problem(name, self.item) for name in names)), "") or \
            (self.hook.problem() if self.hook is not None else "") or self.plugin.keywords.problem(now["says"], self.item) or \
            next(filter(None, (card.problem() for card in self.cards)), "")

    def try_it(self):
        """Only what was added: the rest would do something with the music."""
        self.wrong.configure(text="")
        told, do = [], [card.get() for card in self.cards]

        def say(text):
            told.append(text)
            if self.win.winfo_exists():
                self.told.configure(text="\n".join(told[-4:]))
        self.told.configure(text="")
        if do:
            Run(self.plugin, new_item(id=self.item["id"], do=do), self.plugin.streamer, "", test=True, told=say).start()
        if not told:
            say("Done: only what you added." if do else "Nothing is added yet." + (
                " “Send a test” says one of its texts." if self.item["owner"] != "soundeffects" or self.texts.groups else ""))

    def save(self):
        """Returns True if it's saved."""
        now = self.now()
        problem = self._problem(now)
        if problem:
            self.wrong.configure(text=problem)
            return False
        self.texts.save()
        if self.hook is not None:
            self.hook.save()
        if self.most is not None:
            self.owner.change_standard("volume", most=self.most.value)
        self.close()
        self.plugin.standard.change(self.item, now)
        return True
