"""The page Settings, with tabs: General (what's about all commands, timers, alerts and events together) and League of Legends."""

import tkinter as tk
from tkinter import ttk

from .leaguepage import LeaguePage
from .rewardpage import ForAll

TABS = ("General", "League of Legends")
APART = (2, 3, 5, 10, 15, 20, 30)
HALF = 290                      # pixels of text in a column
ALERTS = (("one_by_one", "One after another, the biggest first"), ("hold_break", "Keep them during “Break…”, for after it"),
          ("together", "A raid or many gifts count as one alert"), ("automod", "Don't show names that AutoMod stops"),
          ("softer", "Make the music softer meanwhile"), ("sounds_here", "Also show the sounds of Sound effects"))
SHARED = (("everywhere", "My bot's answers are seen in all chats"), ("commands", "Viewers in the other chats can use my commands"))
EVENTS = (("keep", "Keep the last 500, also when closed"), ("rewards", "Also rewards and sounds"), ("commands", "Also commands in chat"))


class AllSettings:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.colors, self.win = pages, pages.plugin, pages.colors, pages.win
        self.tab, self.tabs, self.frames = TABS[0], {}, {}
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(0, 16))
        for name in TABS:
            label = self.tabs[name] = tk.Label(row, text=name, font=("Segoe UI", 10), padx=12, pady=4, cursor="hand2")
            label.pack(side="left", padx=(0, 5))
            label.bind("<Button-1>", lambda e, name=name: self.show(name))
            self.frames[name] = ttk.Frame(page)
        self._rules = []                # (its variable, the object that has the rule, its name)
        self._general(self.frames["General"])
        self.league = LeaguePage(pages, self.frames["League of Legends"])
        self.show(self.tab)

    def show(self, name):
        c, self.tab = self.colors, name
        for one, label in self.tabs.items():
            label.configure(bg=c["TRACK_BG" if one == name else "PANEL"], fg=c["ACCENT" if one == name else "FG"])
            if one != name:
                self.frames[one].pack_forget()
        self.frames[name].pack(fill="both", expand=True)
        if self.frames[name].winfo_viewable():      # (otherwise shown() does it)
            self.shown()

    def shown(self):
        if self.tab == "League of Legends":
            self.league.shown()

    # ------------------------------------------------------------ General
    def _general(self, page):
        pages = self.pages
        for column in (0, 1):
            page.columnconfigure(column, weight=1, uniform="half")
        left, right = ttk.Frame(page), ttk.Frame(page)
        for column, half in enumerate((left, right)):
            half.grid(row=0, column=column, sticky="nw", padx=(0, 16))
        pages._head(left, "MY OWN COMMANDS", 0)
        pages._tick(left, "wait_together", "One wait for everybody, not per viewer")
        pages._tick(left, "mods_free", "Mods and you never wait")
        pages._tick(left, "live_commands", "Only while I'm streaming")
        pages._head(left, "TIMERS", 20)
        pages._tick(left, "live_timers", "Only while I'm streaming")
        pages._tick(left, "not_away", "Not during “Starting soon…” and “Break…”")
        row = ttk.Frame(left)
        row.pack(anchor="w")
        pages._tick(row, "keep_apart", "Never two within").pack_configure(side="left")
        self.apart = ttk.Combobox(row, state="readonly", width=10, values=[f"{n} minutes" for n in APART])
        self.apart.pack(side="left", padx=8)
        self.apart.bind("<MouseWheel>", lambda e: "break")

        def chosen(event):
            self.apart.selection_clear()
            self.plugin.change(apart=APART[self.apart.current()])
        self.apart.bind("<<ComboboxSelected>>", chosen)
        pages._head(left, "REWARDS", 20)
        pages._note(left, "When they're paused, and when points go back.", width=HALF)
        ttk.Button(left, text="For all rewards…", takefocus=0, command=lambda: ForAll(pages.rewards)).pack(anchor="w", pady=(8, 0))
        pages._head(right, "ALERTS", 0)
        self._ticks(right, self.plugin.alert_list, ALERTS)
        pages._head(right, "THE LIST OF EVENTS", 20)
        self._ticks(right, self.plugin.event_log, EVENTS)
        pages._head(right, "STREAM TOGETHER (A SHARED CHAT)", 20)
        self._ticks(right, Shared(self.plugin), SHARED)
        pages._note(right, "Off: answers stay in your own chat (Twitch needs a Client secret for that, see the plugin Twitch), and other "
                           "chats' messages are only shown. Viewers of other chats are ordinary viewers here, and moderation never acts on them. "
                           "Each command can also choose this for itself, in its own window.", width=HALF)

    def _ticks(self, page, owner, rules):
        for name, text in rules:
            var = tk.BooleanVar(self.win, owner.rule(name))
            ttk.Checkbutton(page, text=text, variable=var, takefocus=0,
                            command=lambda name=name, var=var: owner.change_rule(name, var.get())).pack(anchor="w", pady=(0, 4))
            self._rules.append((var, owner, name))

    def refresh(self):
        for var, owner, name in self._rules:
            if var.get() != owner.rule(name):
                var.set(owner.rule(name))
        self.apart.set(f"{self.plugin.settings['apart']} minutes")
        self.league.refresh()


class Shared:
    """The rules of the plugin Twitch about a shared chat (it sends the messages), as rule() and change_rule()."""

    def __init__(self, plugin):
        self.plugin = plugin

    def rule(self, name):
        twitch = self.plugin.twitch
        return bool(twitch.shared_rule(name)) if hasattr(twitch, "shared_rule") else False

    def change_rule(self, name, on):
        twitch = self.plugin.twitch
        if hasattr(twitch, "change_shared_rule"):
            twitch.change_shared_rule(name, bool(on))
