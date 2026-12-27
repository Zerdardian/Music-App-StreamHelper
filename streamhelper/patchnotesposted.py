"""Posted (Settings › Patch notes › Posted…): the last 20 patch notes on Discord, each with Change… (its title, lines, notes and picture,
saved in place on Discord: “(edited)”, nobody is pinged again) and Remove (every message of the post). Board 219.
Only through the same webhook (or the Discord bot) that posted them; see patchnotes.py."""

import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .editor import Choice
from .patchnotes import TEXTS, WORDS
from .textbox import entry

SIGNS = {"+": "＋", "-": "－", "~": "✎", "own": "•"}
PICTURE = {"keep": "As it was", "none": "No picture", "file": "Another picture…"}


def day_of(moment):
    day = time.localtime(moment)
    return f"{day.tm_mday} {time.strftime('%b', day)}"


class Scrolled:
    """A frame that scrolls (with the wheel too)."""

    def __init__(self, parent, bg):
        outer = tk.Frame(parent, bg=bg)
        self.outer = outer
        self.canvas = tk.Canvas(outer, bg=bg, highlightthickness=0, borderwidth=0)
        bar = ttk.Scrollbar(outer, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=bg)
        place = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(place, width=e.width))
        wheel = lambda e: self.canvas.yview_scroll(int(-e.delta / 120) * 2, "units")
        outer.bind_all("<MouseWheel>", lambda e: wheel(e) if str(e.widget).startswith(str(outer)) else None, add="+")

    def pack(self, **options):
        self.outer.pack(**options)
        return self


class PostedWindow:
    def __init__(self, page):
        self.page, self.notes, self.plugin = page, page.notes, page.plugin
        c = self.colors = self.plugin.api.colors()
        win = self.win = self.plugin.api.open_window("Patch notes · Posted", "700x560")
        win.minsize(560, 360)
        top = tk.Frame(win, bg=c["BG"], padx=16, pady=10)
        top.pack(fill="x")
        tk.Label(top, text="POSTED", bg=c["BG"], fg=c["MUTED"], font=("Segoe UI Semibold", 9)).pack(anchor="w")
        tk.Label(top, text="The last 20 patch notes. Change one in place (Discord shows “(edited)”, nobody is pinged again) or remove it. "
                           "Only through the webhook or the Discord bot that posted it.", bg=c["BG"], fg=c["MUTED"],
                 font=("Segoe UI", 9), wraplength=640, justify="left").pack(anchor="w", pady=(2, 0))
        bottom = tk.Frame(win, bg=c["BG"], padx=16, pady=10)
        bottom.pack(side="bottom", fill="x")
        self.told = tk.Label(bottom, bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9), wraplength=520, justify="left")
        self.told.pack(side="left")
        ttk.Button(bottom, text="Close", takefocus=0, command=win.destroy).pack(side="right")
        self.list = Scrolled(win, c["BG"]).pack(fill="both", expand=True, padx=(16, 4))
        self.fill()

    def fill(self):
        c = self.colors
        for child in self.list.inner.winfo_children():
            child.destroy()
        posted = self.notes.posted()
        if not posted:
            tk.Label(self.list.inner, text="Nothing posted yet (or before this version: those weren't kept).", bg=c["BG"], fg=c["MUTED"],
                     font=("Segoe UI", 10)).pack(anchor="w", pady=8)
        for record in posted:
            row = tk.Frame(self.list.inner, bg=c["BG"], pady=7)
            row.pack(fill="x")
            tk.Frame(self.list.inner, bg=c["TRACK_BG"], height=1).pack(fill="x")
            tk.Label(row, text=day_of(record["at"]), bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9), width=7, anchor="w").pack(side="left", anchor="n")
            middle = tk.Frame(row, bg=c["BG"])
            middle.pack(side="left", fill="x", expand=True)
            tk.Label(middle, text=record["title"], bg=c["BG"], fg=c["FG"], font=("Segoe UI Semibold", 10), anchor="w").pack(anchor="w")
            tk.Label(middle, text=self.notes.where_text(record), bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9), anchor="w").pack(anchor="w")
            why = self.notes.why_not(record)
            if why:
                tk.Label(middle, text=why, bg=c["BG"], fg="#e0b040", font=("Segoe UI", 9), anchor="w", wraplength=420,
                         justify="left").pack(anchor="w")
            buttons = tk.Frame(row, bg=c["BG"])
            buttons.pack(side="right", anchor="n", padx=(0, 8))
            state = ["disabled"] if why else ["!disabled"]
            change = ttk.Button(buttons, text="Change…", takefocus=0, command=lambda r=record: ChangeWindow(self, r))
            change.pack(side="left")
            remove = ttk.Button(buttons, text="Remove", takefocus=0, command=lambda r=record: self._remove(r))
            remove.pack(side="left", padx=(6, 0))
            change.state(state)
            remove.state(state)

    def say(self, text, warn=False):
        if self.told.winfo_exists():
            self.told.configure(text=text, fg="#e0a030" if warn else self.colors["MUTED"])

    def _remove(self, record):
        thread = " The forum thread itself stays (a webhook can't remove threads): remove it in Discord if you want." if record.get("thread") else ""
        if not messagebox.askyesno("Remove patch notes", f"Remove “{record['title']}” from Discord, every message of it?{thread}",
                                   parent=self.win):
            return
        self.say("Removing…")

        def told(problem, thread):
            if not self.win.winfo_exists():
                return
            if problem:
                self.say(problem, True)
                return
            self.say("Removed." + (" The thread stays in the forum." if thread else ""))
            self.fill()
        self.notes.remove_post(record["id"], told)


class ChangeWindow:
    """Change… of one post: the title, every line (other words, its note, ✕ leave out) and the picture."""

    def __init__(self, posted, record):
        self.posted, self.notes, self.plugin, self.record = posted, posted.notes, posted.plugin, record
        c = self.colors = posted.colors
        win = self.win = self.plugin.api.open_window(f"Change “{record['title']}”", "660x660")
        win.minsize(520, 400)
        top = tk.Frame(win, bg=c["BG"], padx=16, pady=10)
        top.pack(fill="x")
        row = tk.Frame(top, bg=c["BG"])
        row.pack(fill="x")
        tk.Label(row, text="Title", bg=c["BG"], fg=c["FG"], font=("Segoe UI", 10), width=8, anchor="w").pack(side="left")
        self.title = entry(c, row, record["title"], 50)
        self.title.pack(side="left", fill="x", expand=True, ipady=3)
        row = tk.Frame(top, bg=c["BG"])
        row.pack(fill="x", pady=(8, 0))
        tk.Label(row, text="Picture", bg=c["BG"], fg=c["FG"], font=("Segoe UI", 10), width=8, anchor="w").pack(side="left")
        has = "first.png" in (record.get("pictures") or ())
        choices = {"keep": PICTURE["keep"] if has else "None (as it was)", **({"none": PICTURE["none"]} if has else {}), "file": PICTURE["file"]}
        self.picture_file = ""
        self.picture = Choice(row, choices, "keep", 22, self._picture)
        self.picture.pack(side="left")
        self.picture_told = tk.Label(row, bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9))
        self.picture_told.pack(side="left", padx=8)
        self.texts = {}             # the intro and the sign-off (221)
        for which, text in (("intro", "Intro"), ("outro", "Sign-off")):
            row = tk.Frame(top, bg=c["BG"])
            row.pack(fill="x", pady=(8, 0))
            tk.Label(row, text=text, bg=c["BG"], fg=c["FG"], font=("Segoe UI", 10), width=8, anchor="w").pack(side="left")
            box = self.texts[which] = entry(c, row, record.get(which, ""), 50)
            box.pack(side="left", fill="x", expand=True, ipady=3)
            self.plugin.api.field_menu(box, WORDS)

        bottom = tk.Frame(win, bg=c["BG"], padx=16, pady=10)
        bottom.pack(side="bottom", fill="x")
        tk.Label(bottom, text="Nobody gets pinged again.", bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9)).pack(side="left")
        self.save_button = ttk.Button(bottom, text="Save on Discord", style="Accent.TButton", takefocus=0, command=self._save)
        self.save_button.pack(side="right")
        ttk.Button(bottom, text="Cancel", takefocus=0, command=win.destroy).pack(side="right", padx=8)
        ttk.Button(bottom, text="Preview…", takefocus=0, command=self._preview).pack(side="right")
        self.told = tk.Label(win, bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9), wraplength=600, justify="left")
        self.told.pack(side="bottom", anchor="w", padx=16)

        self.list = Scrolled(win, c["BG"]).pack(fill="both", expand=True, padx=(16, 4))
        self.rows = []              # [(section index, line, words entry, note entry, its frame)]
        self.left_out = set()
        for n, part in enumerate(record["layout"]):
            tk.Label(self.list.inner, text=part["name"], bg=c["BG"], fg=c["FG"], font=("Segoe UI Semibold", 10)).pack(anchor="w", pady=(8, 2))
            for line in part["lines"]:
                frame = tk.Frame(self.list.inner, bg=c["BG"])
                frame.pack(fill="x", pady=1)
                tk.Label(frame, text=SIGNS.get(line["sign"], "•"), bg=c["BG"], fg=c["MUTED"], width=2).pack(side="left")
                words = entry(c, frame, line["words"].replace("\\", ""), 40)
                words.pack(side="left", fill="x", expand=True, ipady=2)
                cross = tk.Label(frame, text="✕", bg=c["BG"], fg=c["MUTED"], cursor="hand2", padx=6)
                cross.pack(side="right")
                note_row = tk.Frame(self.list.inner, bg=c["BG"])
                note_row.pack(fill="x")
                tk.Label(note_row, text="↳ note", bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 8), width=7, anchor="e").pack(side="left")
                note = entry(c, note_row, line.get("note", ""), 40)
                note.pack(side="left", fill="x", expand=True, padx=(4, 26), ipady=1)
                key = len(self.rows)
                self.rows.append((n, line, words, note, (frame, note_row)))
                cross.bind("<Button-1>", lambda e, k=key: self._leave_out(k))

    def _leave_out(self, key):
        frames = self.rows[key][4]
        if key in self.left_out:
            self.left_out.discard(key)
            for frame in frames:
                for child in frame.winfo_children():
                    if isinstance(child, tk.Entry):
                        child.configure(state="normal")
        else:
            self.left_out.add(key)
            for frame in frames:
                for child in frame.winfo_children():
                    if isinstance(child, tk.Entry):
                        child.configure(state="disabled")

    def _picture(self):
        if self.picture.value != "file":
            self.picture_file = ""
            self.picture_told.configure(text="")
            return
        path = filedialog.askopenfilename(parent=self.win, title="A picture for the first card",
                                          filetypes=[("Pictures", "*.png *.jpg *.jpeg *.gif *.webp"), ("All files", "*.*")])
        if not path:
            self.picture.current(0)
            return
        self.picture_file = path
        self.picture_told.configure(text=path.replace("\\", "/").rsplit("/", 1)[-1])

    def layout(self):
        """The post as it would be now, in the form it's kept in: [{"name", "lines"}]."""
        from .patchnotes import md
        parts = [{"name": part["name"], "lines": []} for part in self.record["layout"]]
        for key, (n, line, words, note, _frames) in enumerate(self.rows):
            if key in self.left_out:
                continue
            text = " ".join(words.get().split())
            if not text:
                continue
            # (own lines are kept as typed; the others as they were made, with Discord's marks: only escape what was typed new)
            same = text == line["words"].replace("\\", "")
            parts[n]["lines"].append({**line, "words": line["words"] if same else (text if line["sign"] == "own" else md(text)),
                                      "note": " ".join(note.get().split())[:300]})
        return [part for part in parts if part["lines"]]

    def _which_picture(self):
        return self.picture_file if self.picture.value == "file" else self.picture.value

    def _preview(self):
        layout = self.layout()
        sections = [({"id": f"s{n}", "name": part["name"]}, [{"key": "", **line, "off": False} for line in part["lines"]])
                    for n, part in enumerate(layout)]
        pictures = self.notes._kept_pictures(self.record["id"])
        if self.picture.value == "none":
            pictures.pop("first.png", None)
        title = " ".join(self.title.get().split()) or self.record["title"]
        intro, outro = (self.notes.fill_words(self.texts[which].get())[:TEXTS[which]] for which in ("intro", "outro"))
        messages = self.notes.messages(sections, pictures, title, self.record.get("call", ""), self.record.get("since"), intro, outro)
        from .patchnotespreview import Preview
        Preview(self.posted.page, sections, messages, self._save, changing=title)

    def _save(self):
        layout = self.layout()
        if not layout:
            self.told.configure(text="Nothing would be left: use Remove to take the post away.", fg="#e0a030")
            return
        self.told.configure(text="Saving on Discord…", fg=self.colors["MUTED"])
        self.save_button.state(["disabled"])

        def told(problem):
            if not self.win.winfo_exists():
                return
            self.save_button.state(["!disabled"])
            if problem:
                self.told.configure(text=problem, fg="#e0a030")
                return
            self.posted.say(f"Changed “{self.record['title']}” on Discord.")
            self.posted.fill()
            self.win.destroy()
        self.notes.change(self.record["id"], self.title.get(), layout, self._which_picture(), told,
                          self.texts["intro"].get(), self.texts["outro"].get())
