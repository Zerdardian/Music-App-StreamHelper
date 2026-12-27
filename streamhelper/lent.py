"""Stream helper's Discord pages, lent to the Discord bot plugin: with that plugin on, Live on Discord (Settings › Discord), Patch
notes, the list of commands (Commands › On Discord) and the moderator log are pages of the Discord bot; here they say where they
went. Only the pages move: the settings stay Stream helper's. Turn the bot off (or remove it) and the pages are back here.

The Discord bot gets this object with api.shared("streamhelper", "discord_pages")."""

import tkinter as tk
from tkinter import ttk

# key -> (the title of its page in the Discord bot, where it is here)
PAGES = {"live": ("Live on Discord", "Settings › Discord"), "patch": ("Patch notes", "Settings › Patch notes"),
         "list": ("Command list", "Commands › On Discord"), "modlog": ("Moderator log", "Moderation › Log on Discord")}
WIDTH = 600


def bot_on(plugin):
    """Is the Discord bot plugin there and on?"""
    try:
        return plugin.api.shared("discordbot", "bot") is not None
    except Exception:
        return False


def _head(page, text, top=18):
    ttk.Label(page, text=text, style="Section.TLabel").pack(anchor="w", pady=(top, 6))


def _note(page, text, top=0, width=WIDTH):
    label = ttk.Label(page, text=text, style="Muted.TLabel", wraplength=width, justify="left")
    label.pack(anchor="w", pady=(top, 0))
    return label


class Host:
    """What these pages need of the Settings pages they're on (also in the Discord bot's Settings)."""

    def __init__(self, plugin, win):
        self.plugin, self.win = plugin, win
        self.colors = plugin.api.colors()
        self._head, self._note = _head, _note


def make(key, host, frame):
    """One of the pages (key of PAGES) in this frame."""
    if key == "live":
        from .discordpage import DiscordPage
        return DiscordPage(host, frame)
    if key == "patch":
        from .patchnotespage import PatchNotesPage
        return PatchNotesPage(host, frame)
    if key == "list":
        from .commandlistpage import CommandListPage
        return CommandListPage(host, frame)
    from .modlogpage import ModLogPage
    return ModLogPage(host, frame)


def look(page):
    """The page is shown: look again (the patch notes keep looking while shown)."""
    if page is None:
        return
    if callable(getattr(page, "shown", None)):           # (the Discord page's "shown" is a label: it has refresh)
        page.shown()
    elif callable(getattr(page, "refresh", None)):
        page.refresh()


class Lent:
    """For the Discord bot: which pages it may show, and making them in its Settings."""

    def __init__(self, plugin):
        self.plugin = plugin

    def titles(self):
        """[(key, title)] in the order of the Discord bot's pages."""
        return [(key, title) for key, (title, _here) in PAGES.items()]

    def build(self, key, frame):
        return make(key, Host(self.plugin, frame.winfo_toplevel()), frame)

    def shown(self, page):
        look(page)


class Moved:
    """In Stream helper's own Settings: the page itself while the Discord bot is off, else a note that it's in the bot now."""

    def __init__(self, pages, frame, key, build):
        self.pages, self.plugin, self.key, self._build = pages, pages.plugin, key, build
        self.page = None
        self.inner = ttk.Frame(frame)
        self.notice = ttk.Frame(frame)
        title = PAGES[key][0]
        box = tk.Frame(self.notice, bg=pages.colors.get("PANEL", "#232323"), padx=14, pady=12, highlightthickness=1,
                       highlightbackground="#1db954")
        box.pack(anchor="w", fill="x")
        tk.Label(box, text=f"“{title}” is in the Discord bot now", bg=box.cget("bg"), fg=pages.colors.get("FG", "#eee"),
                 font=("Segoe UI Semibold", 11)).pack(anchor="w")
        tk.Label(box, text=f"Settings › Discord bot › {title}. Your settings stay as they are: turn the Discord bot off and this page "
                           "is back here.", bg=box.cget("bg"), fg=pages.colors.get("MUTED", "#999"), wraplength=WIDTH,
                 justify="left").pack(anchor="w", pady=(3, 8))
        ttk.Button(box, text="Open it", style="Accent.TButton", takefocus=0, command=self.open_there).pack(anchor="w")
        self.ensure()

    @property
    def moved(self):
        return bot_on(self.plugin)

    def ensure(self):
        """Show what's right now; returns the page, or None while it's in the bot."""
        if self.moved:
            self.inner.pack_forget()
            self.notice.pack(anchor="nw", fill="x")
            return None
        self.notice.pack_forget()
        if self.page is None:
            self.page = self._build(self.inner)
        self.inner.pack(anchor="nw", fill="both", expand=True)
        return self.page

    def open_there(self):
        opener = self.plugin.api.shared("discordbot", "open_page")
        if opener is not None:
            opener(self.key)

    def refresh(self, *args, **kwargs):
        page = self.ensure()
        if page is not None and callable(getattr(page, "refresh", None)):
            page.refresh(*args, **kwargs)

    def shown(self):
        look(self.ensure())

    def __getattr__(self, name):          # (anything else: the page's own, when it's here)
        page = self.__dict__.get("page")
        if page is None:
            raise AttributeError(name)
        return getattr(page, name)
