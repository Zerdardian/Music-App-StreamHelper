"""Our pages in Settings: 11 in the sidebar of the player (PAGES), each with tabs on top. A tab holds one or more of the parts that were pages
of their own before (PARTS, still used everywhere to say which one): Who can request and Blocked are with Rules, for example."""

import tkinter as tk
from tkinter import ttk

from .chatpage import TABS as CHAT_TABS

GIVEAWAYS = ("Now", "Rules", "Texts", "Past giveaways")
SONGS = ("Requests", "History", "On stream", "Rules", "Who can request", "Blocked", "Questions", "Messages")
PARTS = ("Overview", "Commands", "Timers", "Rewards", "Alerts", "Events", "Credits", *(f"Chat › {name}" for name in CHAT_TABS), "Moderation",
         *(f"Songs › {name}" for name in SONGS), "Settings › General", "Settings › Connection", "Settings › Stream together",
         "Settings › Discord", "Settings › Microphone", "Settings › League of Legends", "Settings › League in OBS",
         "Settings › League alerts", "Settings › Schedule", "Settings › Patch notes", "Screenshots", "Commands › On Discord", "Clips",
         "Moderation › Log on Discord", *(f"Giveaways › {name}" for name in GIVEAWAYS), "Goals", "Settings › Webhooks")
# Each page: its tabs, each with its parts (one page with one tab has no tabs on top).
GROUPS = (
    ("Overview", (("Overview", ("Overview",)),)),
    ("Commands", (("Commands", ("Commands",)), ("Timers", ("Timers",)), ("On Discord", ("Commands › On Discord",)))),
    ("Rewards", (("Rewards", ("Rewards",)),)),
    ("Giveaways", tuple((name, (f"Giveaways › {name}",)) for name in GIVEAWAYS)),
    ("Goals", (("Goals", ("Goals",)),)),
    ("Alerts", (("Alerts", ("Alerts",)), ("Events", ("Events",)), ("Credits", ("Credits",)), ("Screenshots", ("Screenshots",)), ("Clips", ("Clips",)))),
    ("Chat", tuple((name, (f"Chat › {name}",)) for name in CHAT_TABS)),
    ("Moderation", (("Moderation", ("Moderation",)), ("Log on Discord", ("Moderation › Log on Discord",)))),
    ("Songs", (("Requests", ("Songs › Requests",)), ("History", ("Songs › History",)), ("On stream", ("Songs › On stream",)),
               ("Rules", ("Songs › Rules", "Songs › Who can request", "Songs › Blocked")), ("Texts", ("Songs › Questions", "Songs › Messages")))),
    ("League", (("Account", ("Settings › League of Legends",)), ("In OBS", ("Settings › League in OBS",)), ("Alerts", ("Settings › League alerts",)))),
    ("Settings", (("General", ("Settings › General", "Settings › Stream together")), ("Connection", ("Settings › Connection",)),
                  ("Webhooks", ("Settings › Webhooks",)), ("Discord", ("Settings › Discord",)), ("Patch notes", ("Settings › Patch notes",)), ("Microphone", ("Settings › Microphone",)), ("Schedule", ("Settings › Schedule",)))),
)
PAGES = tuple(name for name, _ in GROUPS)
WHERE = {PARTS.index(part): (group, tab) for group, (_, tabs) in enumerate(GROUPS) for tab, parts in tabs for part in parts}
assert sorted(WHERE) == list(range(len(PARTS)))
APART = 22                      # pixels between two parts in one tab


def parts_of(group, tab):
    return [PARTS.index(part) for name, parts in GROUPS[group][1] if name == tab for part in parts]


class TabBar:
    """The tabs on top of a page: the chosen one in the accent colour, with a line under it."""

    def __init__(self, page, names, colors, chosen):
        self.colors, self.tabs = colors, {}
        self.bar = tk.Frame(page, bg=colors["BG"])
        self.bar.pack(fill="x", pady=(0, 14))
        tk.Frame(self.bar, bg=colors["TRACK_BG"], height=1).pack(side="bottom", fill="x")
        for name in names:
            tab = tk.Frame(self.bar, bg=colors["BG"], cursor="hand2")
            label = tk.Label(tab, text=name, bg=colors["BG"], font=("Segoe UI", 10), padx=12, pady=5)
            label.pack()
            line = tk.Frame(tab, height=2, bg=colors["BG"])
            line.pack(fill="x")
            for part in (tab, label):
                part.bind("<Button-1>", lambda e, name=name: chosen(name))
            self.tabs[name] = (tab, label, line)

    def mark(self, chosen, hidden=()):
        c = self.colors
        for name, (tab, label, line) in self.tabs.items():
            on = name == chosen
            label.configure(fg=c["ACCENT"] if on else c["FG"], font=("Segoe UI Semibold" if on else "Segoe UI", 10))
            line.configure(bg=c["ACCENT"] if on else c["BG"])
        for tab, _, _ in self.tabs.values():
            tab.pack_forget()
        for name, (tab, _, _) in self.tabs.items():       # (in their order, without those that aren't there)
            if name not in hidden:
                tab.pack(side="left")


class Parts:
    """Like the player's host of our pages (with frames and show()), but for PARTS: each one's frame is in a tab of one of our pages."""

    def __init__(self, pages, host):
        self.pages, self.host, self.win = pages, host, host.win
        self.plugin = pages.plugin
        self.frames = [None] * len(PARTS)
        self.bars, self.holders, self.chosen = [], [], []
        self._waiting = False
        self._laid = {}                 # group -> (its tab, the hidden parts) as it's laid out now: only a change is laid out again
        for group, (_, tabs) in enumerate(GROUPS):
            page = host.frames[group]
            self.bars.append(TabBar(page, [name for name, _ in tabs], pages.colors, lambda name, group=group: self.choose(group, name))
                             if len(tabs) > 1 else None)
            holders = {}
            for name, parts in tabs:
                holder = holders[name] = ttk.Frame(page)
                for part in parts:
                    self.frames[PARTS.index(part)] = ttk.Frame(holder)
            self.holders.append(holders)
            kept = self.plugin.settings.get("tabs", {}).get(GROUPS[group][0])
            self.chosen.append(kept if kept in holders else tabs[0][0])

    def hidden(self):
        """The parts that aren't there now (those of the plugin Twitch, without it)."""
        return set() if hasattr(self.plugin.twitch, "make_pages") else set(self.pages.TWITCH_PAGES)

    def _tab(self, group, tab):
        """(The tab, or the first one that's there.)"""
        hidden = self.hidden()
        there = [name for name, _ in GROUPS[group][1] if any(part not in hidden for part in parts_of(group, name))]
        return (tab if tab in there else there[0] if there else tab), hidden

    def _put(self, group, tab, keep=True):
        """keep: remember the tab for the next time (not when it's another because the chosen one isn't there)."""
        wanted = tab
        tab, hidden = self._tab(group, tab)
        if keep and tab == wanted and self.chosen[group] != tab:
            kept = dict(self.plugin.settings.get("tabs", {}))
            kept[GROUPS[group][0]] = tab
            self.plugin.settings["tabs"] = kept         # (only saved: nothing else changes, so nothing is refreshed)
            self.plugin.save_soon()
        if tab == wanted:
            self.chosen[group] = tab
        for name, holder in self.holders[group].items():
            if name != tab:
                holder.pack_forget()
        if self._laid.get(group) == (tab, frozenset(hidden)):
            return tab
        self._laid[group] = (tab, frozenset(hidden))
        parts = parts_of(group, tab)
        for part in parts:
            self.frames[part].pack_forget()
        there = [part for part in parts if part not in hidden]      # (in a tab with more parts: those that are there)
        for n, part in enumerate(there):
            last = n == len(there) - 1
            self.frames[part].pack(fill="both" if last else "x", expand=last, pady=(APART if n else 0, 0))
        self.holders[group][tab].pack(fill="both", expand=True)
        if self.bars[group] is not None:
            self.bars[group].mark(tab, [name for name, _ in GROUPS[group][1] if all(part in hidden for part in parts_of(group, name))])
        return tab

    def choose(self, group, tab):
        """A tab is clicked. (The page was refreshed when it was shown: the tab isn't again.)"""
        if tab == self.chosen[group]:
            return
        tab = self._put(group, tab)
        self.pages.parts_shown(parts_of(group, tab), refresh=False)

    def again(self):
        """The plugin Twitch came or went: its tabs too."""
        for group in range(len(GROUPS)):
            self._put(group, self.chosen[group], keep=False)

    def shown(self, group):
        """The player shows one of our pages: with the tab that was chosen last."""
        self._waiting = False
        tab = self._put(group, self.chosen[group], keep=False)
        self.pages.parts_shown(parts_of(group, tab))

    def show(self, part):
        """Go to a part: its page, on its tab."""
        group, tab = WHERE[part]
        self._put(group, tab)
        self._waiting = True
        self.host.show(group)
        if self._waiting:               # (it was shown already: the player doesn't say so again)
            self._waiting = False
            self.pages.parts_shown(parts_of(group, self._tab(group, self.chosen[group])[0]))
