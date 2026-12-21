"""The page Moderation in Settings: off, practice or on, Twitch's AutoMod, and the user's own rules (see moderation.py). "…" opens the window
of a rule (ruleeditor.py)."""

import tkinter as tk
from tkinter import messagebox, ttk

from .editor import Choice
from .moderation import CHAT, DOES, LEVEL, MODES, OFF, ON, PRACTICE, RULES, SHIELD, long

ORANGE, RED = "#e0a030", "#ff6b6b"
WIDTH = 600
SAYS = {OFF: "Off: your rules do nothing. The tool, and commands and rewards with moderation, still work.",
        PRACTICE: "Practice: it only shows what it would do, and touches nobody.", ON: "On: your rules do what's chosen here."}
LEVELS = {-1: "Per subject, on Twitch", 0: "0 of 4: off", 1: "1 of 4: a little", 2: "2 of 4: some", 3: "3 of 4: more", 4: "4 of 4: the most"}
TIMES = (60, 300, 600, 3600, 86400)     # of a timeout, in the lists of this page


def choices(key):
    """What a rule can do, for one list: "timeout:300" and so on."""
    return {**{does: text for does, text in DOES.items() if does != "timeout"}, **{f"timeout:{n}": f"Timeout {long(n)}" for n in TIMES},
            **({"ban": "Ban"} if key == "bots" else {})}


def about(key, now):
    """The line under the name of a rule."""
    if key == "links":
        n = len(now["sites"])
        return (f"except {n} site{'s' * (n != 1)}, and " if n else "except ") + "after !permit"
    if key == "words":
        return f"{len(now['words'])} of them" if now["words"] else "none yet: type them in with …"
    if key == "repeat":
        return f"{now['times']} times in {long(now['within'])}"
    if key == "bots":
        return ", ".join(f"“{one}”" for one in now["words"][:2]) + "…" if now["words"] else "none yet: type them in with …"
    if key == "caps":
        return f"more than {now['percent']}% of {now['letters']} letters"
    return f"more than {now['most']}"


class ModerationPage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.win, self.colors = pages, pages.plugin, pages.win, pages.colors
        self.moderation = self.plugin.moderation
        self.moderation.page = self
        self.level, self.frame = None, page
        c = self.colors
        top = self.top = ttk.Frame(page)
        top.pack(fill="x")
        self.modes = {}
        for mode, text in MODES.items():
            label = self.modes[mode] = tk.Label(top, text=text, font=("Segoe UI", 10), padx=13, pady=5, cursor="hand2")
            label.pack(side="left")
            label.bind("<Button-1>", lambda e, mode=mode: self.moderation.change(mode=mode))
        self.about = ttk.Label(top, style="Muted.TLabel", wraplength=310, justify="left")
        self.about.pack(side="left", padx=12)
        ttk.Button(top, text="Open the tool…", takefocus=0, command=self.plugin.api.open_tool).pack(side="right")
        self.needs = ttk.Frame(page)
        self.needs_text = ttk.Label(self.needs, foreground=ORANGE, wraplength=WIDTH - 120, justify="left")
        self.needs_text.pack(side="left")
        self.allow = ttk.Button(self.needs, takefocus=0, command=lambda: self.plugin.twitch is not None and self.plugin.twitch.ask_permission())
        self.allow.pack(side="right")

        pages._head(page, "TWITCH'S AUTOMOD", 14)
        both = ttk.Frame(page)
        both.pack(fill="x")
        for column in (0, 1):
            both.columnconfigure(column, weight=1, uniform="half")
        left, right = ttk.Frame(both), ttk.Frame(both)
        for column, half in enumerate((left, right)):
            half.grid(row=0, column=column, sticky="new", padx=(0, 16))
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(0, 5))
        ttk.Label(row, text="How strict").pack(side="left")
        self.strict = ttk.Combobox(row, state="disabled", width=20, values=[text for level, text in LEVELS.items() if level >= 0])
        self.strict.pack(side="right")
        self.strict.bind("<MouseWheel>", lambda e: "break")
        self.strict.bind("<<ComboboxSelected>>", lambda e: self._strict())
        self.ticks = {}
        self._tick(left, "shown", "Held messages in the player")
        self._tick(right, "sound", "Tell me with a sound when one is held")
        self._tick(right, "deny", "Deny it by itself if nobody looked in 4 minutes")

        pages._head(page, "YOUR OWN RULES", 14)
        table = ttk.Frame(page)
        table.pack(fill="x")
        table.columnconfigure(1, weight=1)
        for column, text in enumerate(("", "RULE", "THE FIRST TIME", "AGAIN IN THIS STREAM")):
            ttk.Label(table, text=text, style="Section.TLabel").grid(row=0, column=column, sticky="w", padx=(0, 8), pady=(0, 4))
        self.rows = {key: self._row(table, n, key) for n, key in enumerate(RULES, 1)}

        both = ttk.Frame(page)
        both.pack(fill="x")
        for column in (0, 1):
            both.columnconfigure(column, weight=1, uniform="half")
        left, right = ttk.Frame(both), ttk.Frame(both)
        for column, half in enumerate((left, right)):
            half.grid(row=0, column=column, sticky="new")
        pages._head(left, "NEVER FOR", 14)
        row = ttk.Frame(left)
        row.pack(anchor="w")
        for name, text in (("vips", "VIPs"), ("subs", "Subs")):
            self._tick(row, name, text).pack_configure(side="left", padx=(0, 14))
        ttk.Label(row, text="and never you and your mods", style="Muted.TLabel").pack(side="left")
        pages._head(right, "IF A RAID GOES WRONG", 14)
        row = ttk.Frame(right)
        row.pack(anchor="w")
        self.shield = ttk.Button(row, takefocus=0, command=self._shield)
        self.shield.pack(side="left")
        ttk.Label(row, text="also a Stream Deck key", style="Muted.TLabel").pack(side="left", padx=10)
        note = tk.Frame(page, bg=c["PANEL"])
        note.pack(fill="x", pady=(12, 0))
        tk.Frame(note, bg=c["ACCENT"], width=3).pack(side="left", fill="y")
        tk.Label(note, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 9), wraplength=WIDTH, justify="left", padx=12, pady=7,
                 text="“…” opens the window of a rule, with what it says in chat. A ban by itself only happens for spam bots, and only if you choose it.").pack(side="left")
        self.told = ttk.Label(page, style="Muted.TLabel", wraplength=WIDTH, justify="left")
        self.told.pack(anchor="w", pady=(6, 0))
        self.refresh()

    def _tick(self, page, name, text):
        var = self.ticks[name] = tk.BooleanVar(self.win, self.moderation.tick(name))
        tick = ttk.Checkbutton(page, text=text, variable=var, takefocus=0, command=lambda: self.moderation.change(**{name: bool(var.get())}))
        tick.pack(anchor="w", pady=(0, 4))
        return tick

    def _row(self, table, n, key):
        c, moderation = self.colors, self.moderation
        on = tk.BooleanVar(self.win, moderation.rule(key)["on"])
        stripe = tk.Frame(table, bg=RED, width=3)
        stripe.grid(row=n, column=0, sticky="nsw", pady=3)
        ttk.Checkbutton(table, variable=on, takefocus=0, command=lambda: moderation.change_rule(key, on=bool(on.get()))).grid(row=n, column=0, padx=(10, 4))
        name = tk.Frame(table, bg=c["BG"], cursor="hand2")
        name.grid(row=n, column=1, sticky="w", padx=(0, 10), pady=2)
        title = tk.Label(name, text=RULES[key]["name"], bg=c["BG"], fg=c["FG"], font=("Segoe UI", 10), cursor="hand2")
        title.pack(anchor="w")
        under = tk.Label(name, bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 8), cursor="hand2")
        under.pack(anchor="w")
        for widget in (name, title, under):
            widget.bind("<Button-1>", lambda e: self.open(key))
        row = {"on": on, "stripe": stripe, "under": under}
        for column, which in ((2, "first"), (3, "again")):
            row[which] = self._does(table, key, which)
            row[which].grid(row=n, column=column, padx=(0, 8))
        ttk.Button(table, text="…", width=3, takefocus=0, command=lambda: self.open(key)).grid(row=n, column=4)
        return row

    @staticmethod
    def _value(now, which):
        return f"timeout:{now[which + '_for']}" if now[which] == "timeout" else now[which]

    def _does(self, table, key, which):
        def changed():
            does, _, seconds = box.value.partition(":")
            self.moderation.change_rule(key, **{which: does, **({which + "_for": int(seconds)} if seconds else {})})
        box = Choice(table, choices(key), self._value(self.moderation.rule(key), which), 19, changed, unknown=self._unknown)
        return box

    @staticmethod
    def _unknown(value):
        return f"Timeout {long(int(value.partition(':')[2]))}"

    def open(self, key):
        from .ruleeditor import RuleEditor
        RuleEditor(self.plugin, self.win, key)

    # ------------------------------------------------------------ Twitch
    def shown(self):
        """(Now, and not when the player starts: it asks Twitch.)"""
        self.moderation.look_modes()
        if self.moderation.channel is not None and self.plugin.connected and self.moderation.can(LEVEL):
            self.moderation.channel.automod_level(self._level)

    def _level(self, level, problem):
        if not self.strict.winfo_exists():
            return
        self.level = None if problem else level
        self.strict.set(LEVELS.get(self.level, "Not known"))
        self.strict.configure(state="disabled" if self.level is None else "readonly")

    def _strict(self):
        self.strict.selection_clear()
        level, before = self.strict.current(), self.level
        if before == -1 and not messagebox.askyesno("How strict", "You chose on Twitch how strict AutoMod is for each subject. Make it the same for all of them?",
                                                    parent=self.win):
            self._level(before, "")
            return

        def done(now, problem):
            self._level(before if problem else now, "")
            if self.told.winfo_exists():
                self.told.configure(text="Twitch didn't change it. Try it again in a moment." if problem else "")
        self.moderation.channel.change_automod_level(level, done)

    def _shield(self):
        self.moderation.toggle_shield("you, in Settings", lambda why: self.told.winfo_exists() and self.told.configure(text=why and f"{why}."))

    # ------------------------------------------------------------ now
    def refresh(self):
        c, moderation = self.colors, self.moderation
        if not self.frame.winfo_exists():
            return
        for mode, label in self.modes.items():
            on = mode == moderation.mode
            label.configure(bg=c["ACCENT" if on else "PANEL"], fg=c["BG" if on else "FG"])
        self.about.configure(text=SAYS[moderation.mode])
        twitch = self.plugin.twitch
        missing = twitch.missing() if twitch is not None and moderation.mode != OFF and not all(moderation.can(scope) for scope in moderation.needs()) else []
        if missing:
            self.needs_text.configure(text=twitch.allowing or f"Twitch still has to allow {', '.join(missing[:-1])}{' and ' * (len(missing) > 1)}{missing[-1]}.")
            self.allow.configure(text="Open it again" if twitch.allowing else "Allow…")
            self.needs.pack(fill="x", pady=(10, 0), after=self.top)
        else:
            self.needs.pack_forget()
        if self.level is None and not self.strict.get():
            self.strict.set("Not known")
        for name, var in self.ticks.items():
            var.set(moderation.tick(name))
        for key, row in self.rows.items():
            now = moderation.rule(key)
            row["on"].set(now["on"])
            row["stripe"].configure(bg=RED if now["on"] else c["PANEL"])
            row["under"].configure(text=about(key, now))
            for which in ("first", "again"):
                value, box = self._value(now, which), row[which]
                known = choices(key)
                box.refill(known if value in known else {**known, value: self._unknown(value)})
                box.current(box.choices.index(value))
        self.shield.configure(text="Shield is on: open the chat" if moderation.shield else "Shield: close the chat")
        self.shield.state(["!disabled" if moderation.can(SHIELD) and self.plugin.connected else "disabled"])
