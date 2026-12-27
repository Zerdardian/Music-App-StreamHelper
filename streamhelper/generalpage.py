"""The pages of Settings (under Settings in the sidebar): General (what's about all commands, timers, alerts and events together),
Stream together, Discord (discordpage.py), Patch notes (patchnotespage.py), Microphone (micpage.py) and League of Legends."""

import tkinter as tk
from tkinter import messagebox, ttk

from . import streamdeck

from .leaguepage import LeaguePage
from .rewardpage import ForAll

TABS = ("General", "Stream together", "Discord", "Microphone", "League of Legends", "League in OBS", "Schedule", "Patch notes", "Webhooks")
APART = (2, 3, 5, 10, 15, 20, 30)
HALF = 290                      # pixels of text in a column
ALERTS = (("one_by_one", "One after another, the biggest first"), ("hold_break", "Keep them during “Break…”, for after it"),
          ("together", "A raid or many gifts count as one alert"), ("automod", "Don't show names that AutoMod stops"),
          ("softer", "Make the music softer meanwhile"), ("sounds_here", "Also show the sounds of Sound effects"))
SHARED = (("everywhere", "My bot's answers are seen in all chats"), ("commands", "Viewers in the other chats can use my commands"))
READY = (("soon", "When I start “Starting soon”"), ("obs", "When OBS opens"), ("day", "The first time the player starts each day"),
         ("only_wrong", "Only when something is wrong"))
EVENTS = (("keep", "Keep the last 500, also when closed"), ("rewards", "Also rewards and sounds"), ("commands", "Also commands in chat"))


class AllSettings:
    def __init__(self, pages, frames):
        """frames: {name in TABS: the frame of its page}."""
        self.pages, self.plugin, self.colors, self.win = pages, pages.plugin, pages.colors, pages.win
        self.frames = frames
        self._rules = []                # (its variable, the object that has the rule, its name)
        self._general(self.frames["General"])
        self._shared(self.frames["Stream together"])
        self.league = LeaguePage(pages, self.frames["League of Legends"], self.frames["League in OBS"])
        from .discordpage import DiscordPage
        from .lent import Moved
        self.discord = Moved(pages, self.frames["Discord"], "live", lambda frame: DiscordPage(pages, frame))
        from .micpage import MicPage
        self.micpage = MicPage(pages, self.frames["Microphone"])
        from .schedulepage import SchedulePage
        self.schedule = SchedulePage(pages, self.frames["Schedule"])
        from .patchnotespage import PatchNotesPage
        self.patch_notes = Moved(pages, self.frames["Patch notes"], "patch", lambda frame: PatchNotesPage(pages, frame))
        from .webhookspage import WebhooksPage
        self.webhooks = WebhooksPage(pages, self.frames["Webhooks"])

    def show(self, name):
        """Go to one of its pages."""
        self.pages.open_settings(name)

    def shown(self):
        """The page League of Legends is shown."""
        self.league.shown()

    def schedule_shown(self):
        self.schedule.shown()

    def patch_notes_shown(self):
        self.patch_notes.shown()

    def webhooks_shown(self):
        self.webhooks.refresh()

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
        self._ready(left)
        pages._head(right, "ALERTS", 0)
        self._ticks(right, self.plugin.alert_list, ALERTS)
        pages._head(right, "THE LIST OF EVENTS", 20)
        self._ticks(right, self.plugin.event_log, EVENTS)
        pages._head(right, "STREAM DECK", 20)
        row = ttk.Frame(right)
        row.pack(anchor="w", fill="x")
        self.deck_btn = ttk.Button(row, style="Accent.TButton", takefocus=0, command=self._install_deck)
        self.deck_text = ttk.Label(row, wraplength=HALF - 110, justify="left")
        self.deck_text.pack(side="left")
        pages._note(right, "Keys and dials for your stream: your commands, Shield, ads, markers, rewards and timers on or off, alerts "
                           "again, your chat on stream. They come with Stream helper. Settings › Controls › “Allow Stream Deck control” "
                           "has to be on, as for the music keys.", width=HALF).pack_configure(pady=(6, 0))
        self._deck_opened = False
        self._update_deck()

    def _ready(self, left):
        """“Ready to go live?” (ready.py): when the check shows itself, and what it checks."""
        from .ready import CHECKS
        ready = self.plugin.ready
        self.pages._head(left, "READY TO GO LIVE?", 20)
        self.pages._note(left, "Show the check:", width=HALF)
        self._ticks(left, ready, READY)
        row = ttk.Frame(left)
        row.pack(anchor="w", pady=(4, 0))
        button = ttk.Button(row, text="What it checks ▾", takefocus=0)
        menu = tk.Menu(button, tearoff=False)
        button.configure(command=lambda: menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height()))
        self._ready_vars = {}
        for key, name in CHECKS:
            var = self._ready_vars[key] = tk.BooleanVar(self.win, key not in ready.rule("off"))

            def turned(key=key, var=var):
                off = [k for k in ready.rule("off") if k != key] + ([] if var.get() else [key])
                ready.change_rule("off", off)
            menu.add_checkbutton(label=name, variable=var, command=turned)
        button.pack(side="left")
        ttk.Button(row, text="Check now", takefocus=0, command=ready.show).pack(side="left", padx=8)

    def _update_deck(self):
        """Runs while Settings is open: the plugin in the Stream Deck app, and the one that comes with Stream helper."""
        if not self.deck_text.winfo_exists():
            return
        here, new = streamdeck.installed(), streamdeck.included()
        can = new is not None and (here is None or here < new)
        if here is None:
            text = "The plugin for the Stream Deck isn't installed."
        elif can:
            text = f"Version {streamdeck.show(here)} is installed; {streamdeck.show(new)} is ready."
        else:
            text = f"✓ Installed: {streamdeck.show(here)}, up to date."
        if new is None:
            text += " Its file is missing: download Stream helper again."
        elif can and not streamdeck.has_app():
            can, text = False, "To use a Stream Deck, install Elgato's Stream Deck app first."
        elif can and self._deck_opened:
            text = "The Stream Deck app takes it from here." + (" Your keys stay as they are." if here else "")
        if not can:
            self._deck_opened = False
        self.deck_text.configure(text=text)
        self.deck_btn.configure(text="Install" if here is None else "Update")
        if can:
            self.deck_btn.pack(side="right", before=self.deck_text)
        else:
            self.deck_btn.pack_forget()
        self.win.after(1000, self._update_deck)

    def _install_deck(self):
        try:
            streamdeck.install()
            self._deck_opened = True
        except OSError as exc:
            messagebox.showerror("Can't open the plugin", str(exc), parent=self.win)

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
        off = self.plugin.ready.rule("off")
        for key, var in self._ready_vars.items():
            if var.get() != (key not in off):
                var.set(key not in off)
        self.league.refresh()
        self.discord.refresh()
        self.patch_notes.ensure()
        self.webhooks.refresh()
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
