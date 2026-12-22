"""The page Chat in Settings, with tabs: Chat (how it looks in OBS, and what's in it), Emotes, and For you: what lights up in the tool, and rings (see chatlog.py
and emotes.py), and Read aloud (readpage.py)."""

import os
import tkinter as tk
from tkinter import filedialog, ttk

from .chatlog import FADES, MOST_AT_ONCE, QUIET, SIDES
from .editor import Choice
from .emotes import SITES, SIZES
from .sounds import SOUNDS
from .textbox import TextBox, entry

TABS = ("Chat", "Emotes", "For you", "Read aloud")
FOR_ME = (("me_at", "@ and my name"), ("me_name", "My name without @"), ("my_words", "One of these words:"))
RINGS_FOR = (("ping_first", "A viewer's very first message"), ("ping_questions", "A new question"), ("ping_quiet", "Every message, while chat is quiet for 5 minutes"))
LOUD = {n: f"{n}%" for n in (10, 20, 30, 40, 50, 60, 70, 80, 90, 100)}
APART = {0: "Every time", 5: "5 seconds", 10: "10 seconds", 30: "30 seconds", 60: "1 minute", 300: "5 minutes"}
LOOKS = {"clean": "Clean", "bubbles": "Bubbles", "panel": "Panel", "blocky": "Blocky"}
HALF = 290                      # pixels of text in a column
GREEN, ORANGE = "#1db954", "#e0a030"
OFF = "Turn on the plugin OBS overlay (1.6.0 or newer)"
MARK = (("mark_subs", "Subs"), ("mark_vips", "VIPs"), ("mark_mods", "Mods"), ("mark_first", "A first message"))
NOT = (("no_commands", "Commands, such as !song"), ("no_bot", "What my bot says"), ("no_links", "Messages with a link"),
       ("no_first", "Somebody's very first message, until I allow it"), ("no_others", "Messages from other channels in a shared chat"))
EMOTES = (("pictures", "As pictures (off: as their name)"), ("move", "Let them move"), ("large", "A message with only emotes is larger"))
TYPED = 700                     # ms after the last key before it's kept


class ChatPage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.colors, self.win = pages, pages.plugin, pages.colors, pages.win
        self.log, self.tab, self.tabs, self.frames = self.plugin.chat_log, TABS[0], {}, {}
        self._ticks, self._choices, self._soon = {}, {}, {}
        self.reading = None             # the tab Read aloud, once it's been shown (it starts the voices)
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(0, 14))
        for name in TABS:
            label = self.tabs[name] = tk.Label(row, text=name, font=("Segoe UI", 10), padx=12, pady=4, cursor="hand2")
            label.pack(side="left", padx=(0, 5))
            label.bind("<Button-1>", lambda e, name=name: self.show(name))
            self.frames[name] = ttk.Frame(page)
        ttk.Button(row, text="Open the tool…", takefocus=0, command=lambda: self.plugin.api.open_tool("chat")).pack(side="right")
        self._chat(self.frames["Chat"])
        self._emotes(self.frames["Emotes"])
        self._for_you(self.frames["For you"])
        self.show(self.tab)

    def show(self, name):
        c, self.tab = self.colors, name
        if name == "Read aloud" and self.reading is None:
            from .readpage import ReadPage
            self.reading = ReadPage(self, self.frames[name])
        for one, label in self.tabs.items():
            label.configure(bg=c["TRACK_BG" if one == name else "PANEL"], fg=c["ACCENT" if one == name else "FG"])
            if one != name:
                self.frames[one].pack_forget()
        self.frames[name].pack(fill="both", expand=True)

    # ------------------------------------------------------------ parts
    def _tick(self, page, name, text, does=None):
        var = self._ticks[name] = tk.BooleanVar(self.win, self.log.rule(name))
        tick = ttk.Checkbutton(page, text=text, variable=var, takefocus=0, command=does or (lambda: self.log.change_rule(name, bool(var.get()))))
        tick.pack(anchor="w", pady=(0, 4))
        return tick

    def _choice(self, page, name, text, choices, width=20):
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(0, 6))
        ttk.Label(row, text=text).pack(side="left")
        box = self._choices[name] = Choice(row, choices, self.log.rule(name), width, lambda: self.log.change_rule(name, box.value))
        box.pack(side="right")
        return box

    def _halves(self, page):
        for column in (0, 1):
            page.columnconfigure(column, weight=1, uniform="half")
        halves = ttk.Frame(page), ttk.Frame(page)
        for column, half in enumerate(halves):
            half.grid(row=0, column=column, sticky="new", padx=(0, 26) if not column else 0)
        return halves

    def _list(self, page, name, height):
        """Names, one on each line."""
        box = TextBox(self.colors, page, self.log.rule(name), height)
        box.box.pack(fill="x", pady=(4, 0))

        def keep(now):
            now = now[:500]
            self._soon.pop(name, None)
            if now != self.log.rule(name):
                self.log.change_rule(name, now)

        def typed(event):
            if name in self._soon:
                self.win.after_cancel(self._soon[name][0])
            now = box.get()
            self._soon[name] = self.win.after(TYPED, lambda: keep(now)), now

        def closed(event):
            if name in self._soon:
                self.win.after_cancel(self._soon[name][0])
                keep(self._soon[name][1])
        box.box.bind("<KeyRelease>", typed, add="+")
        box.box.bind("<Destroy>", closed, add="+")
        box.box.bind("<FocusOut>", lambda e: keep(box.get()), add="+")
        return box

    # ------------------------------------------------------------ Chat
    def _chat(self, page):
        pages, c, log = self.pages, self.colors, self.log
        row = ttk.Frame(page)
        row.pack(fill="x")
        self.link = entry(c, row, "", 34)
        self.link.configure(readonlybackground=c["BG"], font=("Consolas", 9))
        self.link.pack(side="left", ipady=4)
        self.copy = ttk.Button(row, text="Copy link", takefocus=0, command=lambda: self._copy("link", self.copy, "Copy link"))
        self.copy.pack(side="left", padx=8)
        self.copy_one = ttk.Button(row, text="Copy the link of one message, large", takefocus=0,
                                   command=lambda: self._copy("one_link", self.copy_one, "Copy the link of one message, large"))
        self.copy_one.pack(side="left")
        self.status = ttk.Label(page, style="Muted.TLabel", wraplength=600, justify="left")
        self.status.pack(anchor="w", pady=(6, 10))
        both = ttk.Frame(page)
        both.pack(fill="x")
        left, right = self._halves(both)

        pages._head(left, "HOW IT LOOKS IN OBS", 0)
        for name, text, choices in (("look", "Look", LOOKS), ("size", "Text", {key: text for key, (text, _) in SIZES.items()}), ("new", "New ones come in", SIDES),
                                    ("fade", "Old ones", FADES), ("most", "Most at once", {n: str(n) for n in MOST_AT_ONCE})):
            self._choice(left, name, text, choices)
        self._tick(left, "badges", "Badges")
        self._tick(left, "replies", "With the message a reply answers")
        row = ttk.Frame(left)
        row.pack(anchor="w", pady=(4, 0))
        self.test = ttk.Button(row, text="Send a test", takefocus=0, command=log.test)
        self.test.pack(side="left")
        self.css = ttk.Button(row, text="Your own CSS…", takefocus=0, command=lambda: log.obs is not None and log.obs.edit_css())
        self.css.pack(side="left", padx=8)
        pages._head(left, "HIGHLIGHT THESE", 16)
        grid = ttk.Frame(left)
        grid.pack(anchor="w")
        for n, (name, text) in enumerate(MARK):
            cell = ttk.Frame(grid)
            cell.grid(row=n // 2, column=n % 2, sticky="w", padx=(0, 22))
            self._tick(cell, name, text)
        self._tick(left, "mark_twitch", "Twitch's own “Highlight My Message”")
        pages._note(left, "Also with a command or reward of your own: Add… › Chat.", width=HALF)

        pages._head(right, "HIDE BY ITSELF", 0)
        self._choice(right, "quiet", "When it's silent for", QUIET, 14)
        self._tick(right, "scenes_on", "Show it only in these scenes:", self._scenes_on)
        self.scenes = ttk.Button(right, takefocus=0, command=self._scenes)
        self.scenes.pack(fill="x", pady=(0, 6))
        self._tick(right, "away", "During “Starting soon…” and “Break…”")
        self._tick(right, "hidden", "Now, until I untick this")
        pages._note(right, "It fades out. After a silence it comes back with the next message.", width=HALF)
        pages._head(right, "NOT ON STREAM", 16)
        for name, text in NOT:
            self._tick(right, name, text)
        ttk.Label(right, text="Never these names:", style="Muted.TLabel").pack(anchor="w", pady=(2, 0))
        self.names = self._list(right, "names", 3)

    def _copy(self, name, button, text):
        obs = self.log.obs
        if obs is None:
            return
        self.win.clipboard_clear()
        self.win.clipboard_append(getattr(obs, name))
        button.configure(text="Copied")
        self.win.after(1500, lambda: button.winfo_exists() and button.configure(text=text))

    def _scenes_on(self):
        """(The first time: all of them, so nothing is hidden by surprise.)"""
        on = bool(self._ticks["scenes_on"].get())
        if on and not self.log.rule("scenes"):
            self.plugin.settings["chat"]["scenes"] = self.log.scenes[0]
        self.log.change_rule("scenes_on", on)

    def _scenes(self):
        chosen, there = list(self.log.rule("scenes")), self.log.scenes[0]
        menu = self._menu = tk.Menu(self.win, tearoff=False)
        self._chosen = {}
        for name in [*there, *(name for name in chosen if name not in there)]:
            var = self._chosen[name] = tk.BooleanVar(self.win, name in chosen)
            menu.add_checkbutton(label=name, variable=var, command=lambda: self.log.change_rule("scenes", [name for name, var in self._chosen.items() if var.get()]))
        if not self._chosen:
            menu.add_command(label="OBS isn't connected now", state="disabled")
        menu.tk_popup(self.scenes.winfo_rootx(), self.scenes.winfo_rooty() + self.scenes.winfo_height())

    # ------------------------------------------------------------ Emotes
    def _emotes(self, page):
        pages, c, log = self.pages, self.colors, self.log
        pages._head(page, "EMOTES FROM", 0)
        self.sites = {}
        for site, name in (("twitch", "Twitch"), *SITES.items()):
            card = tk.Frame(page, bg=c["PANEL"])
            card.pack(fill="x", pady=(0, 5))
            stripe = tk.Frame(card, bg=GREEN, width=3)
            stripe.pack(side="left", fill="y")
            if site == "twitch":
                tk.Frame(card, bg=c["PANEL"], width=41).pack(side="left")
            else:
                var = self._ticks[site] = tk.BooleanVar(self.win, log.rule(site))
                ttk.Style(self.win).configure("Card.TCheckbutton", background=c["PANEL"])
                ttk.Style(self.win).map("Card.TCheckbutton", background=[("active", c["PANEL"])])
                ttk.Checkbutton(card, variable=var, takefocus=0, style="Card.TCheckbutton",
                                command=lambda site=site, var=var: (log.change_rule(site, bool(var.get())), self.refresh())).pack(side="left", padx=(12, 2))
            words = tk.Frame(card, bg=c["PANEL"])
            words.pack(side="left", pady=6)
            tk.Label(words, text=name, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10)).pack(anchor="w")
            about = tk.Label(words, text="Always there: yours, and those of other channels that viewers have", bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9))
            about.pack(anchor="w")
            if site != "twitch":
                self.sites[site] = stripe, about
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(6, 0))
        self.look = ttk.Button(row, text="Look again now", takefocus=0, command=lambda: (log.emotes.look_again(now=True), self.refresh()))
        self.look.pack(side="left")
        ttk.Label(row, style="Muted.TLabel", wraplength=460, justify="left", text="Added or taken away one? It changes here by itself, mostly within 10 minutes. "
                  "This button is faster.").pack(side="left", padx=12)
        both = ttk.Frame(page)
        both.pack(fill="x", pady=(18, 0))
        left, right = self._halves(both)
        pages._head(left, "HOW THEY LOOK", 0)
        for name, text in EMOTES:
            self._tick(left, name, text)
        self._choice(left, "emote_size", "Size in OBS", {key: text for key, (text, _) in SIZES.items()})
        pages._head(right, "NEVER SHOW THESE", 0)
        self.never = self._list(right, "never", 4)
        pages._note(right, "They're shown as their name.", 6, HALF)
        note = tk.Frame(page, bg=c["PANEL"])
        note.pack(fill="x", pady=(16, 0))
        tk.Frame(note, bg=c["ACCENT"], width=3).pack(side="left", fill="y")
        tk.Label(note, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 9), wraplength=600, justify="left", padx=12, pady=7,
                 text="They work in the tool and in OBS. The websites get your channel's number to know which emotes are yours, and nothing about your viewers. "
                      "Can one not be reached, then the emotes we already have stay.").pack(side="left")

    # ------------------------------------------------------------ For you
    def _for_you(self, page):
        pages, log = self.pages, self.log
        both = ttk.Frame(page)
        both.pack(fill="x")
        left, right = self._halves(both)
        pages._head(left, "LIGHT UP A MESSAGE WITH", 0)
        for name, text in FOR_ME:
            self._tick(left, name, text)
        self.words = self._list(left, "my_list", 4)
        pages._note(left, "One on each line. Not for what your bot says.", 6, HALF)
        pages._head(left, "LET ME KNOW")
        self._tick(left, "ping", "Play a sound")
        self._choice(left, "ping_sound", "Sound", self._sounds(), 22)
        self._choice(left, "ping_loud", "How loud", LOUD, 22)
        self._choice(left, "ping_apart", "At most once in", APART, 22)
        row = ttk.Frame(left)
        row.pack(anchor="w", pady=(4, 0))
        ttk.Button(row, text="Listen", takefocus=0, command=self._listen).pack(side="left")
        ttk.Button(row, text="Choose a file…", takefocus=0, command=self._file).pack(side="left", padx=8)
        self.heard = ttk.Label(left, style="Muted.TLabel", wraplength=HALF, justify="left")
        self.heard.pack(anchor="w", pady=(6, 0))
        pages._head(right, "ALSO FOR", 0)
        for name, text in RINGS_FOR:
            self._tick(right, name, text)
        pages._note(right, "The number on the tab of the tool Chat counts what you haven't seen, and goes away when you look.", 10, HALF)
        pages._note(right, "The sound plays where the music plays. If your stream hears your whole PC, viewers hear it too: so it's off until you turn it on.", 10, HALF)

    def _sounds(self):
        file = self.log.rule("ping_file")
        return {**SOUNDS, **({"file": os.path.basename(file)} if file else {})}

    def _listen(self):
        self.heard.configure(text="" if self.log.ring(test=True) else "That sound can't be played.")

    def _file(self):
        file = filedialog.askopenfilename(parent=self.win, title="A short sound", filetypes=[("Sounds", "*.wav *.ogg *.mp3 *.flac"), ("All files", "*.*")])
        if file:
            self.use_file(file)

    def use_file(self, file):
        self.plugin.settings["chat"]["ping_file"] = file
        self.log.change_rule("ping_sound", "file")
        box, sounds = self._choices["ping_sound"], self._sounds()
        box.choices = list(sounds)
        box.configure(values=list(sounds.values()))
        box.current(box.choices.index("file"))
        self._listen()

    # ------------------------------------------------------------ now
    def refresh(self):
        log, obs = self.log, self.log.obs
        if self.reading is not None:
            self.reading.refresh()
        for name, var in self._ticks.items():
            if var.get() != log.rule(name):
                var.set(log.rule(name))
        for name, box in self._choices.items():
            if box.value != log.rule(name) and log.rule(name) in box.choices:
                box.current(box.choices.index(log.rule(name)))
        link = obs.link if obs is not None else OFF
        if self.link.get() != link:
            self.link.configure(state="normal")
            self.link.delete(0, "end")
            self.link.insert(0, link)
        self.link.configure(state="readonly" if obs is not None else "disabled")
        for button in (self.copy, self.copy_one, self.test, self.css):
            button.state(["!disabled" if obs is not None else "disabled"])
        chosen = log.rule("scenes")
        self.scenes.configure(text=(", ".join(chosen) if len(", ".join(chosen)) < 40 else f"{len(chosen)} scenes") + "  ▾" if chosen else "Choose the scenes  ▾")
        self.scenes.state(["!disabled" if log.rule("scenes_on") else "disabled"])
        self.time_passed()

    def time_passed(self):
        log, obs, c = self.log, self.log.obs, self.colors
        if obs is not None:
            why = log.why_hidden()
            self.status.configure(text="In OBS: + › Browser, paste the link, and make it as large as you like, such as 400 × 600. " + (
                "Its source isn't in the scene that's on now." if not obs.watched else f"It's hidden now: {why}." if why else "It's on stream now."))
        for site, (stripe, about) in self.sites.items():
            on = log.rule(site)
            stripe.configure(bg=(ORANGE if site in log.emotes.problems else GREEN) if on else c["TRACK_BG"])
            about.configure(text=log.emotes.about(site))
        any_on = any(log.rule(site) for site in SITES)
        self.look.state(["!disabled" if any_on else "disabled"])
