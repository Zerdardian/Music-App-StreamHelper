"""The tab Read aloud on the page Chat: the voices, and the rules of readaloud.py."""

import tkinter as tk
from tkinter import filedialog, ttk

from .editor import Choice
from .output import devices
from .readaloud import LANGUAGES, LONGEST, RATES, WAITS, WHICH
from .textbox import TextBox

HALF = 290
LOUD = {n: f"{n}%" for n in range(20, 101, 10)}
NICE = (("check", "AutoMod and my rules look at it first"), ("links", "Leave out links"), ("emotes", "Emotes: not read"),
        ("short", "“aaaaaaaa” and “!!!!!!” get short"))
TYPED = 700


class ReadPage:
    def __init__(self, chat_page, page):
        self.pages, self.win, self.colors = chat_page.pages, chat_page.win, chat_page.colors
        self.reader = chat_page.plugin.read_aloud
        self._ticks, self._soon = {}, {}
        left, right = chat_page._halves(_framed(page))
        pages = self.pages
        pages._head(left, "THE VOICES", 0)
        self.list = ttk.Frame(left)
        self.list.pack(fill="x")
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(2, 0))
        ttk.Button(row, text="More voices…", takefocus=0, command=self._more).pack(side="left")
        ttk.Button(row, text="Choose a voice file…", takefocus=0, command=self._file).pack(side="left", padx=8)
        ttk.Button(left, text="Record your own voice…", takefocus=0, command=self._studio).pack(anchor="w", pady=(6, 0))
        self.file_told = ttk.Label(left, style="Muted.TLabel", wraplength=HALF, justify="left")
        self.file_told.pack(anchor="w")
        self.more = self.studio = None
        self.languages = ttk.Frame(left)
        self.languages.pack(fill="x", pady=(8, 0))
        self.which = self._choice(left, "which", "Which one", WHICH, 22)
        self.one = self._choice(left, "voice", "The voice", {"": "The first one"}, 22)
        pages._note(left, "By the language: a message that looks Dutch gets a Dutch voice, if there is one. Otherwise the voice above.", 2, HALF)
        self._choice(left, "rate", "How fast", RATES, 22)
        self._choice(left, "volume", "How loud", LOUD, 22)
        now = self.reader.rule("output")
        self._choice(left, "output", "Plays on", {"": "Same as the music", **{name: name for name in devices()}}, 22).configure(width=22)
        if now and now not in devices():
            pages._note(left, f"{now} isn't there now: it plays where the music plays.", 0, HALF)
        self._tick(left, "softer", "Music softer while it reads")
        pages._note(left, "More voices: Windows Settings › Time & language › Speech.", 6, HALF)

        pages._head(right, "KEEP IT NICE", 0)
        for name, text in NICE:
            self._tick(right, name, text)
        self._choice(right, "longest", "Longest message", LONGEST, 16)
        self._choice(right, "wait", "Wait between two", WAITS, 16)
        pages._head(right, "NEVER SAY THESE WORDS")
        self._lines(right, "never", self.reader.rule("never"), lambda lines: [line.strip() for line in lines if line.strip()][:200])
        pages._note(right, "One on each line: they're left out.", 4, HALF)
        pages._head(right, "SAY IT LIKE THIS")
        self._lines(right, "like", [f"{key} = {value}" for key, value in self.reader.rule("like").items()], _pairs)
        pages._note(right, "Such as: gg = good game", 4, HALF)
        pages._head(right, "IN OBS")
        self._tick(right, "obs", "Show the message large in OBS while it's read")
        pages._note(right, "It uses the source “One message, large”, and leaves when the voice is done.", 4, HALF)
        pages._head(right, "TO STOP IT FAST")
        pages._note(right, "A timeout or a deleted message stops it at once. Mods can type !skiptts, and the tool Chat has Skip and Stop all.", 0, HALF)
        pages._note(page, "Nothing is read by itself: add Read aloud to a command, reward, timer or alert with Add….", 14, 2 * HALF)
        self.reader.when_ready(self._voices)

    # ------------------------------------------------------------ parts
    def _tick(self, page, name, text):
        var = self._ticks[name] = tk.BooleanVar(self.win, self.reader.rule(name))
        ttk.Checkbutton(page, text=text, variable=var, takefocus=0, command=lambda: self.reader.change_rule(name, bool(var.get()))).pack(anchor="w", pady=(0, 4))

    def _choice(self, page, name, text, choices, width):
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(0, 6))
        ttk.Label(row, text=text).pack(side="left")
        box = Choice(row, choices, self.reader.rule(name), width, lambda: self.reader.change_rule(name, box.value), unknown=str)
        box.pack(side="right")
        return box

    def _lines(self, page, name, lines, make):
        box = TextBox(self.colors, page, lines, 3)
        box.box.pack(fill="x", pady=(4, 0))

        def keep():
            self._soon.pop(name, None)
            self.reader.change_rule(name, make(box.get()))

        def typed(event):
            if name in self._soon:
                self.win.after_cancel(self._soon[name])
            self._soon[name] = self.win.after(TYPED, keep)
        box.box.bind("<KeyRelease>", typed, add="+")
        box.box.bind("<Destroy>", lambda e: name in self._soon and keep(), add="+")

    # ------------------------------------------------------------ the voices
    def _voices(self):
        if not self.list.winfo_exists():
            return
        reader, c = self.reader, self.colors
        for child in self.list.winfo_children():
            child.destroy()
        voices = reader.voices.voices
        if not voices:
            ttk.Label(self.list, text=reader.voices.problem or "Windows has no voices.", style="Muted.TLabel", wraplength=HALF).pack(anchor="w")
        for one in voices:
            row = tk.Frame(self.list, bg=c["PANEL"], padx=10, pady=5)
            row.pack(fill="x", pady=(0, 4))
            if one["kind"] != "Windows":
                ttk.Button(row, text="✕", width=3, takefocus=0, command=lambda vid=one["id"]: self._remove(vid)).pack(side="right", padx=(6, 0))
            ttk.Button(row, text="Listen", takefocus=0, command=lambda vid=one["id"]: reader.listen(vid)).pack(side="right")
            tk.Label(row, text=one["name"], bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10, "bold")).pack(anchor="w")
            language = LANGUAGES.get(one["language"].split("-")[0].casefold(), one["language"])
            about = {"Windows": "Windows", "Downloaded": "downloaded", "My own": "my own"}[one["kind"]]
            tk.Label(row, text=f"{language} · {about}", bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9)).pack(anchor="w")
        self._known = tuple(one["id"] for one in voices)
        self.one.refill({"": "The first one", **{one["id"]: one["name"] for one in voices}})
        for child in self.languages.winfo_children():
            child.destroy()
        for key, found in reader.languages().items():
            if len(found) < 2:
                continue                # (one voice: nothing to choose)
            row = ttk.Frame(self.languages)
            row.pack(fill="x", pady=(0, 6))
            ttk.Label(row, text=f"{LANGUAGES.get(key, key)} messages").pack(side="left")
            chosen = reader.rule("languages").get(key, found[0]["id"])
            box = Choice(row, {one["id"]: one["name"] for one in found}, chosen, 22, unknown=lambda v: "A voice that's gone")
            box.bind("<<ComboboxSelected>>", lambda e, key=key, box=box: reader.change_rule("languages", {**reader.rule("languages"), key: box.value}), add="+")
            box.pack(side="right")

    def voices_changed(self):
        if tuple(one["id"] for one in self.reader.voices.voices) != getattr(self, "_known", None):
            self._voices()

    def _more(self):
        from .morevoices import MoreVoices
        if self.more is not None and self.more.win.winfo_exists():
            self.more.win.lift()
            return
        self.more = MoreVoices(self, self.win)

    def _studio(self):
        from .studio import Studio
        if self.studio is not None and self.studio.win.winfo_exists():
            self.studio.win.lift()
            return
        self.studio = Studio(self, self.win)

    def _file(self):
        path = filedialog.askopenfilename(parent=self.win, title="A Piper voice file", filetypes=[("Piper voices", "*.onnx"), ("All files", "*.*")])
        if path:
            why = self.reader.add_file(path.replace("/", "\\"))
            self.file_told.configure(text=why)
            self._voices()
            if not why and not self.reader.voices.piper.has_engine and not self.reader.voices.piper.jobs:
                self.file_told.configure(text="Downloading Piper, which reads with it (22 MB)…")
                self.reader.get_engine(lambda why: self.file_told.winfo_exists() and self.file_told.configure(text=why or "Piper is ready."))

    def _remove(self, vid):
        self.reader.remove_voice(vid)
        self._voices()

    def refresh(self):
        for name, var in self._ticks.items():
            if var.get() != self.reader.rule(name):
                var.set(self.reader.rule(name))


def _framed(page):
    both = ttk.Frame(page)
    both.pack(fill="x")
    return both


def _pairs(lines):
    found = {}
    for line in lines:
        key, _, value = line.partition("=")
        if key.strip() and value.strip():
            found[key.strip()] = value.strip()
    return dict(list(found.items())[:200])
