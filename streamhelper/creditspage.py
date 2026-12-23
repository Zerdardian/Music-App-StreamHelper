"""The page Credits in Settings: how the credits at the end of a stream look in OBS, what's in them and when they roll (see credits.py)."""

import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

from .editor import Choice
from .textbox import entry

TILE = (192, 80)
HALF = 290
WAIT = 600                      # ms after the last key of the title
WHAT = (("songs", "The songs of this stream"), ("for", "Who requested them"), ("follow", "New followers"), ("sub", "New subs and gifted subs"),
        ("raid", "Raids"), ("bits", "Bits"), ("mods", "My mods (who chatted)"), ("chat", "Everybody who chatted"))
SPEEDS = {"slow": "Slow", "normal": "Normal", "fast": "Fast"}
STARTS = {"shown": "When its source shows", "hand": "Only when I say so"}


class CreditsPage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.win, c = pages, pages.plugin, pages.win, pages.colors
        self.credits = self.plugin.credits
        self.colors, self._ticks, self._typing = c, {}, None
        obs = self.credits.obs
        grid = tk.Frame(page, bg=c["BG"])
        grid.pack(anchor="w")
        self.tiles = {}
        for n, (look, (name, file)) in enumerate(getattr(obs, "looks", {}).items()):
            tile = tk.Frame(grid, bg=c["PANEL"], highlightthickness=2, highlightbackground=c["PANEL"], cursor="hand2")
            tile.grid(row=0, column=n, padx=(0, 8))
            try:
                with Image.open(file) as image:
                    tile.image = ImageTk.PhotoImage(image.convert("RGB").resize(TILE, Image.LANCZOS), master=self.win)
            except OSError:
                tile.image = ""
            picture = tk.Label(tile, image=tile.image, bd=0)
            picture.pack()
            title = tk.Label(tile, text=name, bg=c["PANEL"], font=("Segoe UI", 9), anchor="w")
            title.pack(fill="x", padx=6, pady=(1, 3))
            for part in (tile, picture, title):
                part.bind("<Button-1>", lambda e, look=look: self._change("look", look))
            self.tiles[look] = tile, title
        if obs is None:
            pages._note(page, "Turn on the plugin OBS overlay (1.8.0 or newer) to show the credits on your stream.", 0)
        both = ttk.Frame(page)
        both.pack(fill="x", pady=(14, 0))
        left, right = ttk.Frame(both), ttk.Frame(both)
        left.grid(row=0, column=0, sticky="nw")
        right.grid(row=0, column=1, sticky="nw", padx=(26, 0))

        pages._head(left, "WHAT'S IN IT", 0)
        for name, text in WHAT:
            var = self._ticks[name] = tk.BooleanVar(self.win, self.credits.rule(name))
            ttk.Checkbutton(left, text=text, variable=var, takefocus=0,
                            command=lambda name=name, var=var: self._change(name, bool(var.get()))).pack(anchor="w", pady=(0, 4))
        pages._note(left, "The songs come from Songs › On stream; followers, subs, raids and Bits from Events (while “Keep them” is on there).", 4, 250)

        pages._head(right, "WHEN IT ROLLS", 0)
        self.start = self._choice(right, "Starts", STARTS, "start")
        self.speed = self._choice(right, "Speed", SPEEDS, "speed")
        row = ttk.Frame(right)
        row.pack(fill="x", pady=(0, 6))
        ttk.Label(row, text="Title").pack(side="left")
        self.title = entry(c, row, self.credits.rule("title"), 22)
        self.title.pack(side="right", ipady=3)
        self.title.bind("<KeyRelease>", lambda e: self._typed())
        pages._note(right, "Or with !credits (you and mods), the key Roll the Credits on the Stream Deck, or the button here. Put the source "
                           "in your Ending scene and it starts by itself.", 2, HALF)
        pages._head(right, "IN OBS")
        if obs is not None:
            self.style = self._choice(right, "Style", obs.styles, None, lambda sid: setattr(obs, "style", sid),
                                      obs.style if obs.style in obs.styles else "")
        row = ttk.Frame(right)
        row.pack(fill="x", pady=(4, 0))
        self.copy = ttk.Button(row, text="Copy the link", takefocus=0, command=self._copy)
        for button, does in ((ttk.Button(row, text="Add to OBS", style="Accent.TButton", takefocus=0), self._add), (self.copy, self._copy),
                             (ttk.Button(row, text="CSS…", takefocus=0), lambda: obs.edit_css())):
            button.configure(command=does)
            button.state(["!disabled" if obs is not None else "disabled"])
            button.pack(side="left", padx=(0, 8))
        row = ttk.Frame(right)
        row.pack(fill="x", pady=(10, 0))
        self.roll = ttk.Button(row, text="Roll them now", takefocus=0, command=self._roll)
        self.roll.pack(side="left")
        self.test = ttk.Button(row, text="Test with examples", takefocus=0, command=lambda: self._roll(True))
        self.test.pack(side="left", padx=(8, 0))
        self.told = ttk.Label(right, style="Muted.TLabel", wraplength=HALF, justify="left",
                              text="A style of its own, as every other source. ?look= and ?speed= after the link work too.")
        self.told.pack(anchor="w", pady=(8, 0))
        self.refresh()

    # ------------------------------------------------------------ parts
    def _choice(self, page, text, choices, name, changed=None, now=None):
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(0, 6))
        ttk.Label(row, text=text).pack(side="left")
        box = Choice(row, choices, now if name is None else self.credits.rule(name), 21,
                     lambda: changed(box.value) if changed else self._change(name, box.value))
        box.pack(side="right")
        return box

    def _change(self, name, value):
        self.credits.change_rule(name, value)
        self.refresh()

    def _typed(self):
        if self._typing is not None:
            self.win.after_cancel(self._typing)
        self._typing = self.win.after(WAIT, self._keep_title)

    def _keep_title(self):
        self._typing = None
        title = " ".join(self.title.get().split())[:80]
        if title:
            self.credits.change_rule("title", title)

    def refresh(self):
        look = self.credits.rule("look")
        for one, (tile, title) in self.tiles.items():
            color = self.colors["ACCENT"] if one == look else self.colors["PANEL"]
            tile.configure(highlightbackground=color)
            title.configure(fg=self.colors["ACCENT"] if one == look else self.colors["FG"])

    def shown(self):
        self.refresh()

    # ------------------------------------------------------------ buttons
    def _copy(self):
        obs = self.credits.obs
        if obs is not None:
            self.win.clipboard_clear()
            self.win.clipboard_append(obs.link)
            self.copy.configure(text="Copied")
            self.win.after(1500, lambda: self.copy.winfo_exists() and self.copy.configure(text="Copy the link"))

    def _add(self):
        obs, effects = self.credits.obs, self.plugin.effects
        if obs is None:
            return
        if effects is None or not effects.connected:
            self.told.configure(text="Connect the OBS overlay with OBS first (OBS overlay › Scenes).")
            return

        def done(why):
            if self.told.winfo_exists():
                self.told.configure(text=f"Not added: {why}" if why else "It's in OBS now, in the scene that's on. It fills the whole screen.")
        self.credits.to_obs()
        obs.add(done)

    def _roll(self, test=False):
        self.told.configure(text=self.credits.roll(test) or ("Examples roll now: made-up names and the songs playing and coming up."
                                                              if test else "They roll now") + " (if the source is in the scene that's on in OBS).")
