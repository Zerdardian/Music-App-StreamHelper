"""The window that chooses how the list of events looks in OBS: pictures to click on (they come with the OBS overlay), and its title."""

import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

from .textbox import entry

TILE = (148, 62)
WAIT = 400                      # ms after the last key


class EventLooks:
    def __init__(self, plugin, over, changed):
        self.plugin, self.events, self.changed = plugin, plugin.event_log, changed
        c = self.colors = plugin.api.colors()
        win = self.win = plugin.api.open_window("Events in OBS", "680x330")
        win.withdraw()
        win.transient(over)
        page = ttk.Frame(win, padding=(24, 18))
        page.pack(fill="both", expand=True)
        row = ttk.Frame(page)
        row.pack(side="bottom", fill="x", pady=(12, 0))
        ttk.Button(row, text="Done", style="Accent.TButton", takefocus=0, command=win.destroy).pack(side="right")
        ttk.Button(row, text="Your own CSS…", takefocus=0, command=self._css).pack(side="right", padx=8)
        ttk.Label(row, text="Title").pack(side="left")
        self.title = entry(c, row, self.events.rule("obs_title"), 24)
        self.title.pack(side="left", padx=10, ipady=3)
        self.title.bind("<KeyRelease>", lambda e: self._typed())
        self._typing = None
        win.bind("<Destroy>", lambda e: e.widget is win and self._keep(), add="+")
        ttk.Label(page, text="LOOK", style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        grid = tk.Frame(page, bg=c["BG"])
        grid.pack(anchor="w")
        self.tiles = {}
        obs = self.events.obs
        for n, (look, (name, file)) in enumerate(getattr(obs, "looks", {}).items()):
            tile = tk.Frame(grid, bg=c["PANEL"], highlightthickness=2, highlightbackground=c["PANEL"], cursor="hand2")
            tile.grid(row=n // 4, column=n % 4, padx=(0, 7), pady=(0, 7))
            try:
                with Image.open(file) as image:
                    tile.image = ImageTk.PhotoImage(image.convert("RGB").resize(TILE, Image.LANCZOS), master=win)
            except OSError:
                tile.image = ""
            picture = tk.Label(tile, image=tile.image, bd=0)
            picture.pack()
            title = tk.Label(tile, text=name, bg=c["PANEL"], font=("Segoe UI", 9), anchor="w")
            title.pack(fill="x", padx=6, pady=(1, 2))
            for part in (tile, picture, title):
                part.bind("<Button-1>", lambda e, look=look: self.choose(look))
            self.tiles[look] = tile, title
        if not self.tiles:
            ttk.Label(page, text="Update the plugin OBS overlay for more looks.", style="Muted.TLabel").pack(anchor="w")
        self._mark()
        win.deiconify()

    def _mark(self):
        now = self.events.rule("obs_look")
        for look, (tile, title) in self.tiles.items():
            tile.configure(highlightbackground=self.colors["ACCENT" if look == now else "PANEL"])
            title.configure(fg=self.colors["ACCENT" if look == now else "FG"])

    def choose(self, look):
        self.events.change_rule("obs_look", look)
        self._mark()
        self.changed()

    def _typed(self):
        if self._typing is not None:
            self.win.after_cancel(self._typing)
        self._text = self.title.get().strip()[:40]
        self._typing = self.win.after(WAIT, self._keep)

    def _keep(self):
        if self._typing is not None:
            self._typing = None
            self.events.change_rule("obs_title", self._text)

    def _css(self):
        obs = self.events.obs
        self.win.destroy()
        if obs is not None:
            obs.edit_css()
