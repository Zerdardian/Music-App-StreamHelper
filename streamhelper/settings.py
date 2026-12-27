"""The pages in Settings, under Plugins › Stream helper: Overview, Commands, Timers, Rewards (see rewardpage.py), Alerts (alertpage.py),
Events (eventpage.py), Chat (chatpage.py), Moderation (modpage.py) and Settings (generalpage.py, leaguepage.py)."""

import tkinter as tk
import time
from tkinter import filedialog, messagebox, simpledialog, ttk

from .actions import texts
from .commands import WHO, games, new_command
from .editor import CommandEditor, StandardEditor, TimerEditor
from .examples import COMMANDS, TIMERS, read_list
from .standard import FROM, MODS
from .alertpage import AlertsPage
from .chatpage import TABS as CHAT_TABS, ChatPage
from .eventpage import EventsPage
from .generalpage import TABS as SETTINGS_TABS, AllSettings
from .modpage import ModerationPage
from .ours import LEAGUE as OF_LEAGUE
from .quotepage import QuotesPart
from .rewardpage import RewardsPage
from .creditspage import CreditsPage
from .screenshotpage import ScreenshotsPage
from .clipspage import ClipsPage
from .modlogpage import ModLogPage
from .giveawaypage import GiveawaysPage
from .goalpage import GoalsPage
from .commandlistpage import CommandListPage
from .lent import Moved
from .streamlogpage import StreamLogPage
from .rewards import ago
from .words import var_name
from .table import Filter, Table
from .timers import how_often, new_timer, when as timer_when
from .tabs import GIVEAWAYS, PAGES, PARTS, Parts

# The 11 pages in the sidebar of Settings (PAGES) have tabs with the parts (PARTS) that were pages before, see tabs.py.
# Those of the plugin Twitch are among them (see TWITCH): it makes them itself.
OVERVIEW, COMMANDS_PAGE, TIMERS_PAGE, REWARDS_PAGE, ALERTS_PAGE, EVENTS_PAGE = range(6)
CHAT_PAGE = PARTS.index("Chat › Chat")          # the first page of Chat
MOD_PAGE, READ_PAGE, LEAGUE_PAGE = PARTS.index("Moderation"), PARTS.index("Chat › Read aloud"), PARTS.index("Settings › League of Legends")
LOG_PAGE, CREDITS_PAGE = PARTS.index("Songs › On stream"), PARTS.index("Credits")
LOL_ALERTS_PAGE = PARTS.index("Settings › League alerts")
SHOTS_PAGE = PARTS.index("Screenshots")
LIST_PAGE = PARTS.index("Commands › On Discord")
CLIPS_PAGE = PARTS.index("Clips")
MODLOG_PAGE = PARTS.index("Moderation › Log on Discord")
GIVEAWAY_PAGES = [PARTS.index(f"Giveaways › {name}") for name in GIVEAWAYS]
GOALS_PAGE = PARTS.index("Goals")
# The pages of the plugin Twitch, in its order: where each one is here. Its Commands, Channel points and Power-ups are in our lists.
TWITCH = tuple(PARTS.index(name) for name in ("Songs › Requests", "Songs › History", "Settings › Connection", "Commands", "Songs › Rules",
                                              "Songs › Who can request", "Songs › Blocked", "Songs › Questions", "Songs › Messages", "Rewards",
                                              "Rewards"))
THEIRS = (0, 1, 2, 4, 5, 6, 7, 8)               # (those that are shown here)
TWITCH_PAGES = sorted(TWITCH[n] for n in THEIRS)
WIDTH = 600                     # of longer texts
GREEN, ORANGE = "#1db954", "#e0a030"
MODERATES = ("Mod", "#ff6b6b")
CHIPS = {"sound": ("Sound", "#ff6ba9"), "alert": ("Alert", "#f2b84b"), "next": ("Music", "#57c98a")}
MINE = ("Mine", "#5b9bff")
SOURCES = {"twitch": ("Songs", "#57c98a"), "soundeffects": ("Sounds", "#ff6ba9"), "streamhelper": ("Stream", "#9b7fe0")}
FOR_MODS = ("Mods", "#e0a030")
LEAGUE = ("League", "#c8a24b")
VARIABLES, QUOTES = "Variables", "Quotes"
TABS = ("All", "My own", *FROM.values(), MODS, LEAGUE[0], VARIABLES, QUOTES)
VAR_COLOR = "#a98bff"
GAME_COLOR = "#4fb3c9"          # a command only for a game
BIGGEST = 2_000_000             # bytes of a file with commands


LATER = 150                     # ms between making one of the later pages and the next one, see Later


class Later:
    """A page that's made the first time it's needed (all at once took almost a second). Until then, refreshing it does nothing:
    it's made with what's there now."""
    QUIET = {"refresh", "time_passed", "fill_waiting", "events_changed", "show_status"}

    def __init__(self, make):
        self._make, self.real = make, None

    def made(self):
        if self.real is None:
            self.real = self._make()
        return self.real

    def __getattr__(self, name):
        if self.real is None and name in self.QUIET:
            return lambda *args, **kwargs: None
        return getattr(self.made(), name)


def short_time(seconds):
    return "None" if not seconds else f"{seconds // 60} min" if seconds % 60 == 0 else f"{seconds} sec"


def says(item):
    """What an item says, for in a list."""
    lines = texts(item)
    if not lines:
        return "(says nothing)"
    return lines[0] if len(lines) == 1 else f"{lines[0]}  ({len(lines)} texts)"


SAYS = ("Keyword", "#9aa3b2")


def chips(item):
    return [(game[:16], GAME_COLOR) for game in games(item)] + [SAYS] * bool(item.get("says")) + [CHIPS[kind] for kind in dict.fromkeys(action["do"] for action in item["do"]) if kind in CHIPS] + \
        [MODERATES] * any(action["do"].startswith("mod_") for action in item["do"])


class Nothing:
    """(Instead of pages that can't be made.)"""

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


class TwitchHost:
    """What the plugin Twitch makes its pages with, among ours (as a host of Settings)."""

    def __init__(self, host, frames):
        self.host, self.frames, self.win = host, frames, host.win

    def show(self, index):
        self.host.show(TWITCH[index])


class SettingsPages:
    CHAT_PAGE, TWITCH_PAGES = CHAT_PAGE, TWITCH_PAGES

    def __init__(self, plugin, host):
        """host: the player's, with the frames of our PAGES. self.host has those of PARTS, in the tabs of the pages."""
        self.plugin, self.win = plugin, host.win
        self.colors = plugin.api.colors()
        self.host = host = Parts(self, host)
        self._ticks = {}                # setting -> its variable
        self._status = []               # labels with the connection
        self._overview(host.frames[OVERVIEW])
        self._commands(host.frames[COMMANDS_PAGE])
        self._timers(host.frames[TIMERS_PAGE])
        frames = host.frames
        self.rewards = Later(lambda: RewardsPage(self, frames[REWARDS_PAGE]))
        self.alerts = Later(lambda: AlertsPage(self, frames[ALERTS_PAGE], frames[LOL_ALERTS_PAGE]))
        self.events = Later(lambda: EventsPage(self, frames[EVENTS_PAGE]))
        self.chat = Later(lambda: ChatPage(self, {name: frames[CHAT_PAGE + n] for n, name in enumerate(CHAT_TABS)}))
        self.moderation = Later(lambda: ModerationPage(self, frames[MOD_PAGE]))
        self.song_log = Later(lambda: StreamLogPage(self, frames[LOG_PAGE]))
        self.credits = Later(lambda: CreditsPage(self, frames[CREDITS_PAGE]))
        self.screenshots = Later(lambda: ScreenshotsPage(self, frames[SHOTS_PAGE]))
        self.on_discord = Later(lambda: Moved(self, frames[LIST_PAGE], "list", lambda frame: CommandListPage(self, frame)))
        self.clips = Later(lambda: ClipsPage(self, frames[CLIPS_PAGE]))
        self.mod_log = Later(lambda: Moved(self, frames[MODLOG_PAGE], "modlog", lambda frame: ModLogPage(self, frame)))
        self.giveaways = Later(lambda: GiveawaysPage(self, dict(zip(("now", "rules", "texts", "past"), (frames[n] for n in GIVEAWAY_PAGES)))))
        self.goals = Later(lambda: GoalsPage(self, frames[GOALS_PAGE]))
        self.all = Later(lambda: AllSettings(self, {name: frames[PARTS.index(f"Settings › {name}")] for name in SETTINGS_TABS}))
        self.twitch = Later(self._twitch_pages)
        self._later = {REWARDS_PAGE: self.rewards, ALERTS_PAGE: self.alerts, LOL_ALERTS_PAGE: self.alerts, EVENTS_PAGE: self.events,
                       **{CHAT_PAGE + n: self.chat for n in range(len(CHAT_TABS))}, MOD_PAGE: self.moderation,
                       LOG_PAGE: self.song_log, CREDITS_PAGE: self.credits, SHOTS_PAGE: self.screenshots, LIST_PAGE: self.on_discord, CLIPS_PAGE: self.clips, MODLOG_PAGE: self.mod_log,
                       **{n: self.giveaways for n in GIVEAWAY_PAGES}, GOALS_PAGE: self.goals,
                       **{PARTS.index(f"Settings › {name}"): self.all for name in SETTINGS_TABS}, **{n: self.twitch for n in TWITCH_PAGES}}
        self._making = None
        self.refresh()
        self._fresh = True              # (just made: no need to refresh it again when it's shown)

    @property
    def league(self):
        return self.all.league if self.all.real is not None else Later(lambda: None)

    def _make_next(self):
        """The later pages, one at a time, after the one that's shown."""
        self._making = None
        left = [page for page in dict.fromkeys(self._later.values()) if page.real is None]
        if left and self.win.winfo_exists():
            left[0].made()
            self._refresh_made(left[0])
            if len(left) > 1:
                self._making = self.win.after(LATER, self._make_next)

    def _refresh_made(self, page):
        """(As refresh() does it.)"""
        if page is self.rewards:
            text, color = self._status_now()
            page.refresh(text, color)
        else:
            page.refresh()

    def shown(self, index):
        """The player shows one of our PAGES (then that calls parts_shown, with the parts of its tab)."""
        self.host.shown(index)

    def parts_shown(self, parts, refresh=True):
        made = False
        for part in parts:
            page = self._later.get(part)
            if page is not None and page.real is None:
                page.made()
                self._fresh, made = False, True
        if not self._fresh and (refresh or made):     # (a tab that's clicked: refreshed with its page, unless it's just made)
            self.refresh()
        self._fresh = False
        if self._making is None and any(page.real is None for page in self._later.values()):
            self._making = self.win.after(LATER, self._make_next)       # (first the page is drawn)
        for index in parts:
            if index in TWITCH_PAGES:
                self.twitch.shown(TWITCH.index(index))
            if index in (LEAGUE_PAGE, PARTS.index("Settings › League in OBS")):
                self.all.shown()
            elif index == PARTS.index("Settings › Schedule"):
                self.all.schedule_shown()
            elif index == PARTS.index("Settings › Patch notes"):
                self.all.patch_notes_shown()
            elif index == PARTS.index("Settings › Webhooks"):
                self.all.webhooks_shown()
            elif index == READ_PAGE:
                self.chat.reading_shown()
            elif index == MOD_PAGE:
                self.moderation.shown()

    def open_settings(self, tab="General"):
        """One of the parts that were under Settings (also League of Legends, League in OBS and League alerts)."""
        self.host.show(PARTS.index(f"Settings › {tab}"))

    def show_commands(self, tab):
        """The page Commands, with one tab of its list (such as League)."""
        self.host.show(COMMANDS_PAGE)
        self.show_tab(TABS.index(tab))

    def _twitch_pages(self):
        """Those of the plugin Twitch, made by it in our frames. Its pages that aren't shown here get frames that are never shown."""
        twitch, host = self.plugin.twitch, self.host
        if not hasattr(twitch, "make_pages"):
            return Nothing()
        hidden = ttk.Frame(self.win)
        frames = [host.frames[TWITCH[n]] if n in THEIRS else ttk.Frame(hidden) for n in range(len(TWITCH))]
        return twitch.make_pages(TwitchHost(host, frames))

    def events_changed(self):
        self.events.events_changed()

    def closed(self):
        """Settings is closed, or the plugin is turned off (then this can come twice)."""
        if self._making is not None:
            try:
                self.win.after_cancel(self._making)
            except tk.TclError:
                pass
            self._making = None
        twitch, self.twitch.real = self.twitch.real, Nothing()
        if twitch is not None and getattr(twitch, "alive", lambda: True)():
            twitch.closed()
        self.plugin.page = self.plugin.moderation.page = None
        self.plugin.stream_log.changed = lambda: None

    # ------------------------------------------------------------ parts
    @staticmethod
    def _head(page, text, top=18):
        ttk.Label(page, text=text, style="Section.TLabel").pack(anchor="w", pady=(top, 6))

    @staticmethod
    def _note(page, text, top=0, width=WIDTH):
        label = ttk.Label(page, text=text, style="Muted.TLabel", wraplength=width, justify="left")
        label.pack(anchor="w", pady=(top, 0))
        return label

    def _connection(self, page):
        label = ttk.Label(page, wraplength=WIDTH, justify="left")
        label.pack(anchor="w", pady=(0, 10))
        self._status.append(label)

    def _tick(self, page, setting, text):
        var = self._ticks.setdefault(setting, tk.BooleanVar(self.win, self.plugin.settings[setting]))
        tick = ttk.Checkbutton(page, text=text, variable=var, takefocus=0, command=lambda: self.plugin.change(**{setting: var.get()}))
        tick.pack(anchor="w", pady=(0, 4))
        return tick

    def _elsewhere(self, page, about):
        """What's on the page Settings."""
        self._note(page, about, width=290)
        ttk.Button(page, text="Settings…", takefocus=0, command=self.open_settings).pack(anchor="w", pady=(8, 0))

    def _add_buttons(self, page, what, add, examples, use):
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(10, 0))
        ttk.Button(row, text=f"Add a {what}", style="Accent.TButton", takefocus=0, command=add).pack(side="left")
        button = ttk.Button(row, text="Start from an example  ▾", takefocus=0)
        button.pack(side="left", padx=8)

        def choose():
            menu = tk.Menu(self.win, tearoff=False)
            for name, make in examples.items():
                menu.add_command(label=name, command=lambda make=make: use(make()))
            menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())
        button.configure(command=choose)
        return row

    def _halves(self, page):
        both = ttk.Frame(page)
        both.pack(side="bottom", fill="x")
        for column in (0, 1):
            both.columnconfigure(column, weight=1, uniform="half")
        halves = ttk.Frame(both), ttk.Frame(both)
        for column, half in enumerate(halves):
            half.grid(row=0, column=column, sticky="nw")
        return halves

    # ------------------------------------------------------------ Overview
    def _overview(self, page):
        self._connection(page)
        row = ttk.Frame(page)
        row.pack(fill="x")
        self.cards = {}
        for column, (index, about) in enumerate(((COMMANDS_PAGE, "Viewers type them in chat"),
                                                 (TIMERS_PAGE, "Every so many minutes"), (REWARDS_PAGE, "Channel points and Bits"))):
            row.columnconfigure(column, weight=1, uniform="cards")
            card = tk.Frame(row, bg=self.colors["PANEL"], cursor="hand2", padx=14, pady=12)
            card.grid(row=0, column=column, sticky="nsew", padx=(0, 8))
            count = tk.Label(card, bg=self.colors["PANEL"], fg=self.colors["ACCENT"], font=("Segoe UI", 10))
            count.grid(row=0, column=1, sticky="e")
            tk.Label(card, text=PARTS[index], bg=self.colors["PANEL"], fg=self.colors["FG"], font=("Segoe UI", 11, "bold")).grid(
                row=0, column=0, sticky="w")
            tk.Label(card, text=about, bg=self.colors["PANEL"], fg=self.colors["MUTED"], font=("Segoe UI", 9)).grid(
                row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))
            card.columnconfigure(0, weight=1)
            for widget in (card, *card.winfo_children()):
                widget.bind("<Button-1>", lambda e, index=index: self.host.show(index))
            self.cards[index] = count
        box = ttk.Frame(page)
        box.pack(anchor="w", pady=(16, 0))
        self._tick(box, "paused", "Pause everything")
        self._note(box, "No command answers and no timer runs, and all rewards are paused on Twitch, until you turn this off.")
        self._head(page, "ONE WAY OF WORKING")
        self._note(page, "A viewer types a command or uses a reward, or a timer's time has come. Then one or more things happen, in the order that you choose: "
                         "say something in chat, play a sound, show an alert, do something in OBS, go to the next song, or count.")
        self._head(page, "WHAT IT USES")
        self.uses = ttk.Label(page, justify="left", wraplength=WIDTH)
        self.uses.pack(anchor="w")
        row = ttk.Frame(page)
        row.pack(anchor="w", pady=(8, 0))
        ttk.Button(row, text="Put everything back in OBS", takefocus=0, command=self._put_back).pack(side="left")
        self.put_back = ttk.Label(row, style="Muted.TLabel", text="If an effect didn't go back as it was.")
        self.put_back.pack(side="left", padx=10)
        self._head(page, "FROM ANOTHER BOT?")
        self._note(page, "If Streamer.bot or another bot has the same commands, timers and rewards now, turn them off there. Otherwise your viewers get "
                         "everything twice.")

    def _put_back(self):
        effects = self.plugin.effects
        if effects is None or not effects.connected:
            self.put_back.configure(text="OBS isn't connected now: it's put back when it is.")
        else:
            n = effects.put_back()
            self.put_back.configure(text=f"Put back {n} effect{'s' * (n != 1)}." if n else "Nothing had to be put back.")

    # ------------------------------------------------------------ Commands
    def _commands(self, page):
        self._connection(page)
        self.needs = ttk.Frame(page)
        self.needs_text = ttk.Label(self.needs, foreground=ORANGE, wraplength=WIDTH - 120, justify="left")
        self.needs_text.pack(side="left")
        self.allow = ttk.Button(self.needs, takefocus=0, command=lambda: self.plugin.twitch is not None and self.plugin.twitch.ask_permission())
        self.allow.pack(side="right")
        bottom = ttk.Frame(page)
        bottom.pack(side="bottom", fill="x")
        left, right = self._halves(bottom)
        self.halves = left.master
        self._head(left, "FROM CHAT")
        self.from_chat = self._note(left, "", width=290)
        self._head(right, "FOR ALL MY OWN")
        self._elsewhere(right, "Who has to wait, and only while you're streaming.")
        above = ttk.Frame(page)                 # (the buttons of the tab, and the box to search in)
        buttons = ttk.Frame(above)
        buttons.pack(side="left")
        row = self.command_buttons = self._add_buttons(buttons, "command", lambda: self.edit_command(new_command("")), COMMANDS, self._example)
        row.pack_configure(pady=0)
        ttk.Button(row, text="Import…", takefocus=0, command=self._import).pack(side="left")
        self.var_buttons = ttk.Frame(buttons)
        ttk.Button(self.var_buttons, text="Add a variable", style="Accent.TButton", takefocus=0, command=self._add_variable).pack(side="left")
        self._tick(self.var_buttons, "vars_reset", "Back to their start when a stream starts").pack_configure(side="left", padx=14, pady=0)
        self.quotes = QuotesPart(self, page, buttons, bottom)
        self.filter = Filter(self.colors, page, TABS, self._fill_commands, 24, 6, above, 9)
        above.pack(fill="x", pady=(0, 10))
        self.tabs, self.search = self.filter.tabs, self.filter.search
        self.table = Table(self.colors, page, [("COMMAND", 100), ("WHAT IT DOES", 0), ("WHO", 98), ("WAIT", 54), ("FROM, AND ALSO", 132)], 120,
                           self._toggle, self._open, self._remove, "Nothing here. Add a command, or start from an example.")
        self.table.frame.pack(fill="both", expand=True)
        self.var_table = Table(self.colors, page, [("NAME", 140), ("NOW", 100), ("CHANGED", 190), ("USED IN", 0)], 120,
                               lambda name: None, self._change_variable, self._remove_variable,
                               "No variables yet. Add one here, or use “Set a variable” in a command: {var.deaths}, for example.")

    def show_tab(self, n):
        self.filter.show(n)

    def _fill_commands(self):
        """The standard ones first, then the user's own."""
        whos = {"subs": "Subs, VIPs", "vips": "VIPs, mods"}
        theirs = {"subs_vips": "Subs, VIPs", "subs": "Only subs", "vips": "Only VIPs", "mods": "Only mods"}     # (of !sr)
        def source(one):
            return SOURCES["twitch"] if one.get("group") == "songs" else FOR_MODS if one.get("group") == "mods" else LEAGUE if one["owner"] == "streamhelper" and one["key"] in OF_LEAGUE else SOURCES[one["owner"]]
        def tab(one):
            return {FOR_MODS: MODS, LEAGUE: LEAGUE[0], SOURCES["twitch"]: FROM["twitch"]}.get(source(one)) or FROM[one["owner"]]
        rows = [(tab(one), " ".join(one["also"] + one["says"]), {"id": one["id"], "on": one["on"], "color": source(one)[1], "cross": False, "cells": [
            one["name"], one["about"], one["owner"] == "twitch" and "whos" in one and theirs.get(one["who"]) or whos.get(one["who"]) or WHO[one["who"]], short_time(one["wait"]),
            [source(one), *chips(one)]]}) for one in self.plugin.standard.list]
        rows += [("My own", " ".join(c["also"] + c.get("says", [])), {"id": c["id"], "on": c["on"], "color": MINE[1], "cells": [
            c["name"], says(c), whos.get(c["who"]) or WHO[c["who"]], short_time(c["wait"]), [MINE, *chips(c)]]})
            for c in self.plugin.settings["commands"]]
        shown = self.filter.rows(rows)
        variables = self.plugin.variables
        self.tabs[-2].configure(text=f"{VARIABLES}  {len(variables.all)}")
        self.tabs[-1].configure(text=f"{QUOTES}  {len(self.plugin.quotes.all)}")
        now, typed = TABS[self.filter.tab], self.search.get().strip().casefold()
        parts = {VARIABLES: (self.var_table.frame, self.var_buttons, self.halves), QUOTES: (self.quotes.table.frame, self.quotes.buttons, self.quotes.low)}
        usual = self.table.frame, self.command_buttons, self.halves
        chosen = parts.get(now, usual)
        for frame in {*usual, *(part for them in parts.values() for part in them)} - {*chosen}:
            frame.pack_forget()
        for frame, how in zip(chosen, ({"fill": "both", "expand": True}, {}, {"fill": "x"})):
            if not frame.winfo_manager():
                frame.pack(**how)
        if now == QUOTES:
            self.quotes.fill(typed)
            return
        if now != VARIABLES:
            self.table.fill(shown)
            return
        self.var_table.fill([{"id": name, "on": True, "tick": False, "color": VAR_COLOR, "cells": [
            "{var." + name + "}", one["value"] or "(empty)", ", ".join(filter(None, (one["by"], ago(time.time() - one["at"])))),
            ", ".join(variables.used_in(name)) or "Nothing yet"]}
            for name, one in sorted(variables.all.items()) if typed in name or typed in one["value"].casefold()])

    def variables_changed(self):
        if TABS[self.filter.tab] == VARIABLES:
            self._fill_commands()

    def quotes_changed(self):
        self._fill_commands()

    def _add_variable(self):
        name = var_name(simpledialog.askstring("Add a variable", "Its name (letters, numbers and _), such as deaths:", parent=self.win) or "")
        if not name:
            return
        if name in self.plugin.variables.all:
            messagebox.showinfo("Add a variable", f"There's a {{var.{name}}} already.", parent=self.win)
            return
        value = simpledialog.askstring("Add a variable", f"What {{var.{name}}} starts as:", parent=self.win, initialvalue="0")
        if value is not None and not self.plugin.variables.set(name, value, "you", start=True):
            messagebox.showinfo("Add a variable", "There are too many variables.", parent=self.win)
        self._fill_commands()

    def _change_variable(self, name):
        one = self.plugin.variables.all.get(name)
        if one is None:
            return
        value = simpledialog.askstring("Change a variable", f"What {{var.{name}}} is now (and goes back to, with a new stream):",
                                       parent=self.win, initialvalue=one["value"])
        if value is not None:
            self.plugin.variables.set(name, value, "you", start=True)
            self._fill_commands()

    def _remove_variable(self, name):
        used = self.plugin.variables.used_in(name)
        if messagebox.askyesno("Remove", f"Remove {{var.{name}}}?" + (f"\n\nIt's used in {', '.join(used)}: there it becomes empty." if used else ""),
                               parent=self.win):
            self.plugin.variables.remove(name)
            self._fill_commands()

    def _open(self, iid):
        one = self.plugin.standard.get(iid)
        if one is not None:
            StandardEditor(self.plugin, self.win, one)
        else:
            self.edit_command(self.plugin.item(iid))

    def edit_command(self, command):
        if command is not None:
            CommandEditor(self.plugin, self.win, command)

    def _example(self, commands):
        for command in commands:
            problem = self.plugin.chat.problem(command["name"])
            if problem:
                messagebox.showinfo("Example", problem, parent=self.win)
                return
            command["also"] = [name for name in command["also"] if not self.plugin.chat.problem(name)]
        if len(commands) == 1:
            self.edit_command(commands[0])
        else:
            self.plugin.chat.add(*commands)

    def _import(self):
        if not messagebox.askokcancel("Import", "Choose a text or CSV file with a command and what it says on each line, such as:\n\n"
                                      "!discord Join us at …\n!hug,$(user) hugs $(touser)\n\nThe words of Nightbot, StreamElements and "
                                      "Streamer.bot are changed into ours.", parent=self.win):
            return
        file = filedialog.askopenfilename(parent=self.win, title="Commands", filetypes=[("Text or CSV", "*.txt *.csv *.tsv"), ("All files", "*.*")])
        if file:
            self.import_file(file)

    def import_file(self, file):
        try:
            with open(file, "rb") as f:
                data = f.read(BIGGEST)
        except OSError as exc:
            messagebox.showinfo("Import", f"That file can't be read: {exc.strerror}", parent=self.win)
            return
        try:
            found = read_list(data.decode("utf-8-sig"))
        except UnicodeDecodeError:
            found = read_list(data.decode("cp1252", "replace"))
        chat = self.plugin.chat
        good = [(name, text) for name, text in found if not chat.problem(name)]
        chat.add(*(new_command(name, {"do": "say", "texts": [text], "way": "message"}) for name, text in good))
        skipped = [name for name, _ in found if name not in dict(good)]
        told = f"{len(good)} command{'s' * (len(good) != 1)} added." if found else "There are no commands in that file."
        if skipped:
            told += f"\n\nSkipped, as they're there already: {', '.join(skipped[:20])}"
        messagebox.showinfo("Import", told, parent=self.win)

    # ------------------------------------------------------------ Timers
    def _timers(self, page):
        self._connection(page)
        left, right = self._halves(page)
        self._head(left, "FOR ALL TIMERS")
        self._elsewhere(left, "When they're silent, and how far apart they stay.")
        self._head(right, "HOW IT WORKS")
        self._note(right, "A timer waits until viewers have chatted, so it never talks to an empty room. Your own messages and those of other "
                          "bots don't count. The time starts when your stream does.", width=290)
        low = ttk.Frame(page)
        low.pack(side="bottom", fill="x")
        self._add_buttons(low, "timer", lambda: self.edit_timer(new_timer("")), TIMERS, self.edit_timer)
        self.timer_table = Table(self.colors, page, [("NAME", 110), ("EVERY", 62), ("AFTER", 68), ("WHAT IT SAYS", 0), ("ALSO", 70),
                                                     ("NEXT", 112)], 120, self._toggle,
                                 lambda iid: self.edit_timer(self.plugin.item(iid)), self._remove,
                                 "No timers yet. A timer says something in chat by itself, such as the link of your Discord, or when your stream starts or ends, or before an ad.")
        self.timer_table.frame.pack(fill="both", expand=True)

    def edit_timer(self, timer):
        if timer is not None:
            TimerEditor(self.plugin, self.win, timer)

    # ------------------------------------------------------------ both
    def _toggle(self, iid):
        standard = self.plugin.standard.get(iid)
        item = standard or self.plugin.item(iid)
        if item is not None and not item["on"] and "wait" in item:
            problem = self.plugin.chat.problem(item["name"].casefold(), item)
            if problem:
                messagebox.showinfo("Command", problem, parent=self.win)
                return
        if standard is not None:
            self.plugin.standard.turn(standard, not standard["on"])
            return
        if item is not None:
            item["on"] = not item["on"]
            self.plugin.timers.restart(item)
            self.plugin.changed()

    def _remove(self, iid):
        item = self.plugin.item(iid)
        if item is not None and messagebox.askyesno("Remove", f"Remove {item['name']}?", parent=self.win):
            self.plugin.remove(item)

    def time_passed(self):
        self.rewards.fill_waiting()
        self.alerts.time_passed()
        self.clips.time_passed()
        self.chat.time_passed()
        self.timer_table.fill([{"id": t["id"], "on": t["on"], "cells": [
            t["name"], how_often(t), f"{t['after']} msg" if t["after"] and timer_when(t) == "every" else "–", says(t), chips(t), self.plugin.timers.next(t)]}
            for t in self.plugin.settings["timers"]])

    def _show_needs(self):
        """What Twitch still has to allow for commands that are on."""
        twitch = self.plugin.twitch
        missing = twitch.missing() if twitch is not None else []
        if not missing:
            self.needs.pack_forget()
            return
        asking = twitch.allowing
        self.needs_text.configure(text=asking or f"Twitch still has to allow {', '.join(missing[:-1])}{' and ' * (len(missing) > 1)}{missing[-1]}.")
        self.allow.configure(text="Open it again" if asking else "Allow…")
        self.needs.pack(fill="x", pady=(0, 10), before=self.filter.row)

    def _status_now(self):
        plugin, settings = self.plugin, self.plugin.settings
        twitch = plugin.api.shared("twitch", "extras")
        if settings["paused"]:
            text, color = "●  Paused: turn it on again on the page Overview", ORANGE
        elif twitch is None:
            text, color = "●  Turn on the plugin Twitch first: it reads your chat and talks in it", ORANGE
        elif plugin.twitch is None:
            text, color = "●  This needs version 1.8.0 of the plugin Twitch: update the player", ORANGE
        elif not plugin.connected:
            text, color = "●  The plugin Twitch isn't connected: see Plugins › Twitch", ORANGE
        else:
            text, color = "●  Connected through the Twitch plugin" + (", and you're live" if plugin.live else ""), GREEN
        return text, color

    def refresh(self):
        plugin, settings = self.plugin, self.plugin.settings
        for name, var in self._ticks.items():
            if var.get() != settings[name]:
                var.set(settings[name])
        text, color = self._status_now()
        for label in self._status:
            label.configure(text=text, foreground=color)
        how = plugin.ours.how()
        self._show_needs()
        self.from_chat.configure(text=f"Mods and you can type this in chat:\n{how}" if how else "Those commands are off: they're on the tab Mods.")
        self.rewards.refresh(text, color)
        self.alerts.refresh()
        self.events.refresh()
        self.chat.refresh()
        self.moderation.refresh()
        self.all.refresh()
        self.on_discord.refresh()
        self.clips.refresh()
        self.mod_log.refresh()
        self.giveaways.refresh()
        self.goals.refresh()
        self.cards[REWARDS_PAGE].configure(text=f"{len([one for one in plugin.rewards_list.own + plugin.rewards_list.standard if one['on']])} on")
        for index, name in ((COMMANDS_PAGE, "commands"), (TIMERS_PAGE, "timers")):
            self.cards[index].configure(text=f"{len([i for i in settings[name] + (plugin.standard.list if name == 'commands' else []) if i['on']])} on")
        self.uses.configure(text="\n".join((
            f"Twitch: your chat ({'connected' if plugin.connected else 'not connected'})",
            f"Sound effects: the sounds ({'on' if plugin.player is not None else 'off, or older than 1.1.0'})",
            f"OBS overlay: the alerts ({'on' if plugin.obs_alerts is not None else 'off'}), and what happens in OBS "
            f"({'connected' if plugin.effects is not None and plugin.effects.connected else 'not connected' if plugin.effects else 'off, or older than 1.6.0'})")))
        self._fill_commands()
        self.time_passed()
