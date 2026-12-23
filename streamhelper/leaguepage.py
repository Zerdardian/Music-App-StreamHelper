"""League of Legends on the page Settings (see league.py and generalpage.py)."""

import tkinter as tk
import webbrowser
from tkinter import ttk

from PIL import Image, ImageTk

from .league import RULES, WHEN
from .lolgame import AFTER, MUSIC, OPEN
from .riot import SERVERS
from .textbox import entry

GREEN, ORANGE = "#1db954", "#e0a030"
HALF = 285                      # pixels of text on one side
TILE = (192, 80)                # a picture of a look of the source
SITE = "https://developer.riotgames.com"
ABOUT_ME = ("A personal tool for my own Twitch stream. Chat commands (!rank, !champion, !mastery, !kda, !today) say my own rank, champion, "
            "mastery and results in my chat, and the rank, champion or mastery of a player whose Riot ID a viewer types. It runs on my own PC in a "
            "music player with a chat plugin, only for my channel. It keeps no data, shows no hidden ratings and reveals no hidden names.")
LOOKS = {"rank": "Rank card", "kda": "KDA", "line": "One line"}
SHOWS = {"league": "Only while I play League", "game": "Only during a game", "always": "Always"}
SAYS = {"rank": ("you, or {} name", "PixelFox#EUW is Gold II with 64 LP"), "champion": ("you, or {} name", "PixelFox#EUW is playing Ahri, mid"),
        "mastery": ("you, a champion, a name", "PixelFox#EUW has mastery 12 with Ahri: 148,320 points"), "kda": ("you, in this match", "7 / 2 / 11 with Ahri, after 24 minutes"),
        "today": ("you, this stream", "3 wins and 1 loss today")}


class LeaguePage:
    def __init__(self, pages, page, obs_page):
        self.pages, self.plugin, self.colors, self.win = pages, pages.plugin, pages.colors, pages.win
        self.league = self.plugin.league
        both = ttk.Frame(page)
        both.pack(fill="x")
        for column in (0, 1):
            both.columnconfigure(column, weight=1, uniform="half")
        left, right = ttk.Frame(both), ttk.Frame(both)
        left.grid(row=0, column=0, sticky="new", padx=(0, 24))
        right.grid(row=0, column=1, sticky="new")
        self._account(left)
        self._key(right)
        pages._head(page, "COMMANDS")
        row = ttk.Frame(page)
        row.pack(fill="x")
        ttk.Button(row, text="The League commands…", takefocus=0, command=lambda: pages.show_commands("League")).pack(side="left")
        ttk.Label(row, text="  !rank, !champion, !mastery, !kda and !today: on the page Commands, on the tab League.",
                  style="Muted.TLabel").pack(side="left")
        self.rows = {}                  # (they're on the page Commands now)
        pages._head(page, "WHAT WORKS WITHOUT A KEY")
        pages._note(page, "Your own !champion and !kda during a match: the game itself tells the player on this PC. Only the rest needs the key.")
        more = ttk.Frame(page)
        more.pack(fill="x", pady=(6, 0))
        for column in (0, 1):
            more.columnconfigure(column, weight=1, uniform="half")
        left, right = ttk.Frame(more), ttk.Frame(more)
        left.grid(row=0, column=0, sticky="new", padx=(0, 24))
        right.grid(row=0, column=1, sticky="new")
        self.ticks = {}
        self._predictions(left)
        self._music(right)
        self.pages._head(right, "ON STREAM", 14)
        self.pages._note(right, "Your rank or KDA as a source in OBS: on the tab In OBS. Kills, Victory and the like as alerts, "
                                "with a source of their own: on the tab Alerts.", width=HALF)
        buttons = ttk.Frame(right)
        buttons.pack(anchor="w", pady=(8, 0))
        ttk.Button(buttons, text="In OBS…", takefocus=0,
                   command=lambda: self.pages.open_settings("League in OBS")).pack(side="left")
        ttk.Button(buttons, text="Alerts…", takefocus=0,
                   command=lambda: self.pages.open_settings("League alerts")).pack(side="left", padx=8)
        self._tiles(obs_page)
        halves = ttk.Frame(obs_page)
        halves.pack(fill="x")
        for column in (0, 1):
            halves.columnconfigure(column, weight=1, uniform="half")
        left, right = ttk.Frame(halves), ttk.Frame(halves)
        left.grid(row=0, column=0, sticky="new", padx=(0, 24))
        right.grid(row=0, column=1, sticky="new")
        self._source(left, right)
        self.time_passed()

    def _line(self, page, text):
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(0, 8))
        ttk.Label(row, text=text).pack(side="left")
        return row

    def _choice(self, page, text, choices, name):
        box = ttk.Combobox(self._line(page, text), state="readonly", width=21, values=list(choices.values()))
        box.current(list(choices).index(self.league.rule(name)))
        box.pack(side="right")

        def chosen(event):
            box.selection_clear()
            self.league.change(**{name: list(choices)[box.current()]})
            if name == "server":
                self.league.check()
        box.bind("<<ComboboxSelected>>", chosen)
        box.bind("<MouseWheel>", lambda e: "break")
        return box

    def _account(self, page):
        self.pages._head(page, "YOUR ACCOUNT", 0)
        self.name = entry(self.colors, self._line(page, "Riot ID"), self.league.rule("id"), 23)
        self.name.pack(side="right", ipady=3)
        self.server = self._choice(page, "Server", {key: names[0] for key, names in SERVERS.items()}, "server")
        self.found = ttk.Label(page, wraplength=HALF, justify="left")
        self.found.pack(anchor="w")
        self.pages._head(page, "WHEN", 10)
        self.when = self._choice(page, "The commands work", WHEN, "when")
        self.pages._note(page, "That's your category on Twitch. In another game they say nothing, so !rank can't be about the wrong game.", width=HALF)

    def _key(self, page):
        self.pages._head(page, "YOUR KEY FROM RIOT", 0)
        self.key = entry(self.colors, self._line(page, "Key"), self.league.key, 23)
        self.key.configure(show="•")
        self.key.pack(side="right", ipady=3)
        for box in (self.name, self.key):
            box.bind("<Return>", lambda e: self._typed())
            box.bind("<FocusOut>", lambda e: self._typed())
        self.works = ttk.Label(page, wraplength=HALF, justify="left")
        self.works.pack(anchor="w", pady=(0, 2))
        self.pages._note(page, "For ranks, matches that are over and other players. Riot gives you one for free: ask for a personal key, as the quick "
                         "one stops after a day. It's kept locked on this PC.", width=HALF)
        ttk.Button(page, text="How do I get one…", takefocus=0, command=self.how).pack(anchor="w", pady=(9, 0))
        self.pages._head(page, "STANDARD CHAMPION", 14)
        self.champion = entry(self.colors, self._line(page, "For !mastery"), self.league.rule("champion"), 23)
        self.champion.pack(side="right", ipady=3)
        for event in ("<Return>", "<FocusOut>"):
            self.champion.bind(event, lambda e: self._chose_champion())
        self.no_champion = ttk.Label(page, foreground=ORANGE, wraplength=HALF, justify="left")
        self.no_champion.pack(anchor="w")
        self.pages._note(page, "Empty: who you play now, or else your best three.", width=HALF)

    # ------------------------------------------------------------ a prediction per game, the music, the source in OBS (lolgame.py)
    def _tick(self, page, name, text):
        var = self.ticks[name] = tk.BooleanVar(self.win, self.league.rule(name))
        ttk.Checkbutton(page, text=text, variable=var, takefocus=0, command=lambda: self.league.change(**{name: bool(var.get())})
                        ).pack(anchor="w", pady=(0, 4))

    def _text(self, page, text, name, width=23):
        box = entry(self.colors, self._line(page, text), self.league.rule(name), width)
        box.pack(side="right", ipady=3)

        def typed(event=None):
            value = " ".join(box.get().split())
            if value and value != self.league.rule(name):
                self.league.change(**{name: value})
        box.bind("<Return>", typed)
        box.bind("<FocusOut>", typed)
        return box

    def _predictions(self, page):
        self.pages._head(page, "PREDICTIONS", 14)
        self._tick(page, "predict", "Start a prediction when a game starts")
        self.question = self._text(page, "Question", "question")
        self.answers = self._text(page, "Answers", "answers")
        self.open = self._choice(page, "Open for", OPEN, "open")
        self._tick(page, "remake", "A remake gives the points back")
        self.pages._note(page, "Ends by itself: Victory or Defeat (the first answer is a win). Not when a prediction is already running, and "
                               "only while you're live. Needs Twitch's permission for predictions.", width=HALF)

    def _music(self, page):
        self.pages._head(page, "MUSIC", 14)
        self.music_game = self._choice(page, "During a game", MUSIC, "music_game")
        self.music_loading = self._choice(page, "In the loading screen", MUSIC, "music_loading")
        self.music_after = self._choice(page, "After the game", AFTER, "music_after")
        row = self._line(page, "After a defeat, play")
        self.lost = ttk.Button(row, takefocus=0, width=21, command=self._choose_lost)
        self.lost.pack(side="right")
        self.pages._note(page, "Softer adds up with alerts and auto-duck. League's own settings here win for League.", width=HALF)

    def _choose_lost(self):
        menu = tk.Menu(self.win, tearoff=False)
        menu.add_command(label="Nothing", command=lambda: self._lost(""))
        menu.add_separator()
        self.plugin.api.list_menu(self.win, lambda list_id: self._lost("list:" + list_id), menu)
        menu.tk_popup(self.lost.winfo_rootx(), self.lost.winfo_rooty() + self.lost.winfo_height())

    def _lost(self, value):
        self.league.change(music_lost=value)
        self._show_lost()

    def _show_lost(self):
        value = self.league.rule("music_lost")
        name = self.plugin.api.list_name(value[5:]) if value.startswith("list:") else None
        self.lost.configure(text=(name or "A list that's gone")[:24] if value else "Nothing")

    def _source(self, page, more):
        c = self.colors
        self.pages._head(page, "A SOURCE IN OBS", 0)
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(0, 6))
        self.link = entry(c, row, "", 30)
        self.link.configure(readonlybackground=c["BG"], font=("Consolas", 9))
        self.link.pack(side="left", fill="x", expand=True, ipady=3)
        self.copy = ttk.Button(row, text="Copy link", takefocus=0, command=self._copy)
        self.copy.pack(side="right", padx=(8, 0))
        self.pages._note(page, "Add it in OBS as a Browser source, 800 × 200. It's see-through.", width=HALF)
        self.show = self._choice(page, "Show", SHOWS, "obs_show")
        self._tick(page, "obs_rank", "Rank and LP")
        self._tick(page, "obs_today", "Wins and losses of today, and LP won")
        self._tick(page, "obs_kda", "Champion and KDA during a game")
        self._tick(page, "obs_break", "Hide during “Break…”")
        self.pages._head(more, "ABOUT IT", 0)
        self.pages._note(more, "The rank comes from Riot with your key (as !rank); the KDA from the game on this PC. It shows the rank of "
                               "the queue you play: Solo/Duo or Flex. The card, the queue, Riot's emblems or our own, your icon and Riot ID, "
                               "and a test: in Settings › OBS overlay › Styling › League of Legends.", width=HALF)
        self.seen = ttk.Label(more, wraplength=HALF, justify="left")
        self.seen.pack(anchor="w", pady=(10, 0))

    def _tiles(self, page):
        """The three looks of the source, as pictures (from OBS overlay) to click."""
        c, obs = self.colors, self.plugin.lol_game.obs
        pictures = getattr(obs, "looks", {}) if obs is not None else {}
        grid = tk.Frame(page, bg=c["BG"])
        grid.pack(anchor="w", pady=(0, 14))
        self.tiles = {}
        for n, (look, name) in enumerate(LOOKS.items()):
            tile = tk.Frame(grid, bg=c["PANEL"], highlightthickness=2, highlightbackground=c["PANEL"], cursor="hand2")
            tile.grid(row=0, column=n, padx=(0, 8))
            try:
                with Image.open(pictures[look][1]) as image:
                    tile.image = ImageTk.PhotoImage(image.convert("RGB").resize(TILE, Image.LANCZOS), master=self.win)
            except (KeyError, IndexError, TypeError, OSError):
                tile.image = ""
            picture = tk.Label(tile, image=tile.image, bd=0, **({} if tile.image else {"width": 26, "height": 5, "bg": c["PANEL"]}))
            picture.pack()
            title = tk.Label(tile, text=name, bg=c["PANEL"], font=("Segoe UI", 9), anchor="w")
            title.pack(fill="x", padx=6, pady=(1, 3))
            for part in (tile, picture, title):
                part.bind("<Button-1>", lambda e, look=look: self._look(look))
            self.tiles[look] = tile, title
        self._mark_look()

    def _look(self, look):
        self.league.change(obs_look=look)
        self._mark_look()

    def _mark_look(self):
        now = self.league.rule("obs_look")
        for one, (tile, title) in self.tiles.items():
            tile.configure(highlightbackground=self.colors["ACCENT"] if one == now else self.colors["PANEL"])
            title.configure(fg=self.colors["ACCENT"] if one == now else self.colors["FG"])

    def _copy(self):
        self.win.clipboard_clear()
        self.win.clipboard_append(self.link.get())
        self.copy.configure(text="Copied")
        self.win.after(1500, lambda: self.copy.winfo_exists() and self.copy.configure(text="Copy link"))

    def _show_source(self):
        obs = self.plugin.lol_game.obs
        link = obs.link if obs is not None else "Turn on the plugin OBS overlay (1.8.0 or newer)"
        if self.link.get() != link:
            self.link.configure(state="normal")
            self.link.delete(0, "end")
            self.link.insert(0, link)
        self.link.configure(state="readonly" if obs is not None else "disabled")
        self.copy.state(["!disabled" if obs is not None else "disabled"])
        state = self.plugin.lol_game.state
        text = ("●  In a game now" if state == "game" else "●  Loading a game" if state == "loading" else "No game on this PC now")
        if obs is not None:
            text += " · " + ("seen in OBS" if obs.watched else "not in a scene that's open in OBS")
        self.seen.configure(text=text, foreground=GREEN if state != "off" else self.colors["MUTED"])

    def time_passed(self):
        """(Each second, while the page is there.)"""
        if self.link.winfo_exists():
            if self.link.winfo_viewable():
                self._show_source()
            self.win.after(1000, self.time_passed)

    def _chose_champion(self):
        typed = " ".join(self.champion.get().split())
        if typed == self.league.rule("champion"):
            self.no_champion.configure(text="")
            return

        def told(wrong):
            if self.champion.winfo_exists():
                self.no_champion.configure(text=wrong)
                if not wrong:                   # (as the game writes it)
                    self.champion.delete(0, "end")
                    self.champion.insert(0, self.league.rule("champion"))
        self.league.choose_champion(typed, told)

    def _row(self, key, who, said):
        c, row = self.colors, tk.Frame(self.list, bg=self.colors["PANEL"], cursor="hand2")
        row.pack(fill="x")
        var = tk.BooleanVar(self.win, True)
        tick = tk.Checkbutton(row, variable=var, bg=c["PANEL"], activebackground=c["PANEL"], selectcolor=c["BG"], fg=c["FG"], activeforeground=c["FG"],
                              relief="flat", highlightthickness=0, takefocus=0, cursor="", command=lambda: self._turn(key))
        tick.pack(side="left", padx=(8, 2), pady=3)
        name = tk.Label(row, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10, "bold"), width=11, anchor="w")
        about = tk.Label(row, bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9), width=24, anchor="w")
        text = tk.Label(row, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 9), text=said, anchor="w")
        for label in (name, about, text):
            label.pack(side="left")
        for part in (row, name, about, text):
            part.bind("<Button-1>", lambda e: self.pages._open(f"streamhelper:{key}"))
        self.rows[key] = (var, name, about, who)

    def _turn(self, key):
        self.pages._toggle(f"streamhelper:{key}")
        self.refresh()                  # (it stays off if there's another command with that name)

    def _typed(self):
        name, key = " ".join(self.name.get().split()), "".join(self.key.get().split())
        if (name, key) != (self.league.rule("id"), self.league.key):
            self.league.change(key=key, id=name)
            self.league.check()

    def shown(self):
        if self.league.status is None:
            self.league.check()

    def show_status(self):
        for label, (text, right) in zip((self.found, self.works), self.league.status or (("", True), ("", True))):
            label.configure(text=text, foreground=GREEN if right else ORANGE)
        self._show_source()
        if self.win.focus_get() is not self.name and self.name.get() != self.league.rule("id"):
            self.name.delete(0, "end")
            self.name.insert(0, self.league.rule("id"))

    def refresh(self):
        ours = self.plugin.ours
        self._mark_look()
        for name, var in self.ticks.items():
            if var.get() != self.league.rule(name):
                var.set(self.league.rule(name))
        self._show_lost()
        for key, (var, name, about, who) in self.rows.items():
            var.set(ours.is_on(key))
            name.configure(text=ours.name(key))
            about.configure(text=who.format(ours.name(key)))
        self.show_status()

    # ------------------------------------------------------------ how to get a key
    def how(self):
        c, win = self.colors, self.plugin.api.open_window("A key from Riot", "600x400")
        win.transient(self.win)
        page = ttk.Frame(win, padding=(22, 18))
        page.pack(fill="both", expand=True)
        ttk.Label(page, text="A key from Riot", font=("Segoe UI Semibold", 15)).pack(anchor="w", pady=(0, 8))
        for n, text in enumerate((
                "Open Riot's page for developers, and log in with your own Riot account.",
                "The key you see there right away works, but it stops after 24 hours. It's fine to try it out.",
                "For one that stays: choose Register Product, then Personal API Key. As description you can use the text below. Riot "
                "looks at it first, which can take some days.",
                "Copy the key, and paste it in the box Key. Don't show it on your stream, and don't send it to anybody."), 1):
            row = ttk.Frame(page)
            row.pack(fill="x", pady=(0, 6))
            ttk.Label(row, text=f"{n}.", style="Muted.TLabel", width=3).pack(side="left", anchor="n")
            ttk.Label(row, text=text, wraplength=510, justify="left").pack(side="left")
        box = tk.Text(page, height=6, wrap="word", bg=c["PANEL"], fg=c["FG"], relief="flat", font=("Segoe UI", 9), padx=8, pady=6)
        box.insert("1.0", ABOUT_ME)
        box.configure(state="disabled")
        box.pack(fill="x", pady=(4, 12))
        row = ttk.Frame(page)
        row.pack(fill="x")
        ttk.Button(row, text="Open Riot's page", style="Accent.TButton", takefocus=0, command=lambda: webbrowser.open(SITE)).pack(side="left")
        ttk.Button(row, text="Copy the text", takefocus=0, command=lambda: (win.clipboard_clear(), win.clipboard_append(ABOUT_ME))).pack(side="left", padx=8)
        ttk.Button(row, text="Close", takefocus=0, command=win.destroy).pack(side="right")
        win.bind("<Escape>", lambda e: win.destroy())
        win.geometry(f"+{max(0, self.win.winfo_rootx() + 150)}+{max(0, self.win.winfo_rooty() + 90)}")
        win.focus_set()
        return win
