"""The pages of Settings (under Settings in the sidebar): General (what's about all commands, timers, alerts and events together),
Stream together, Discord (discordpage.py), Microphone (micpage.py) and League of Legends."""

import tkinter as tk
from tkinter import ttk

from .leaguepage import LeaguePage
from .rewardpage import ForAll

TABS = ("General", "Stream together", "Discord", "Microphone", "League of Legends")
APART = (2, 3, 5, 10, 15, 20, 30)
HALF = 290                      # pixels of text in a column
ALERTS = (("one_by_one", "One after another, the biggest first"), ("hold_break", "Keep them during “Break…”, for after it"),
          ("together", "A raid or many gifts count as one alert"), ("automod", "Don't show names that AutoMod stops"),
          ("softer", "Make the music softer meanwhile"), ("sounds_here", "Also show the sounds of Sound effects"))
SHARED = (("everywhere", "My bot's answers are seen in all chats"), ("commands", "Viewers in the other chats can use my commands"))
EVENTS = (("keep", "Keep the last 500, also when closed"), ("rewards", "Also rewards and sounds"), ("commands", "Also commands in chat"))


class AllSettings:
    def __init__(self, pages, frames):
        """frames: {name in TABS: the frame of its page}."""
        self.pages, self.plugin, self.colors, self.win = pages, pages.plugin, pages.colors, pages.win
        self.frames = frames
        self._rules = []                # (its variable, the object that has the rule, its name)
        self._general(self.frames["General"])
        self._shared(self.frames["Stream together"])
        self.league = LeaguePage(pages, self.frames["League of Legends"])
        from .discordpage import DiscordPage
        self.discord = DiscordPage(pages, self.frames["Discord"])
        from .micpage import MicPage
        self.micpage = MicPage(pages, self.frames["Microphone"])

    def show(self, name):
        """Go to one of its pages."""
        self.pages.open_settings(name)

    def shown(self):
        """The page League of Legends is shown."""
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

    def _shared(self, page):
        pages = self.pages
        pages._head(page, "STREAM TOGETHER (A SHARED CHAT)", 0)
        self._ticks(page, Shared(self.plugin), SHARED)
        pages._note(page, "Off: answers stay in your own chat (Twitch needs a Client secret for that, see the plugin Twitch), and other "
                          "chats' messages are only shown. Viewers of other chats are ordinary viewers here, and moderation never acts on them.",
                    width=2 * HALF)
        pages._note(page, "Each command can also choose this for itself: “In other chats” in its window.", width=2 * HALF).pack_configure(pady=(8, 0))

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
        self.discord.refresh()
        self.micpage.refresh()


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
