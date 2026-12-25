"""What a standard command does, in its window: with the texts that the Twitch plugin says for it. They're kept there; here they
can be changed."""

import re
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from .textbox import TextBox

FIELD = re.compile(r"\{\w+\}")
ROW, MOST_ROWS = 23, 8          # pixels of a line in the list, and how many are shown
FONT, WHEN = ("Segoe UI", 10), 178
COLOR = {"twitch": "#57c98a", "soundeffects": "#ff6ba9", "streamhelper": "#9b7fe0"}


class TextCard:
    def __init__(self, editor, command, owner, number="1"):
        self.editor, self.owner = editor, owner
        c = self.colors = editor.colors
        self.frame = tk.Frame(editor.inside, bg=c["PANEL"])
        tk.Frame(self.frame, bg=COLOR.get(command["owner"], "#9b7fe0"), width=3).pack(side="left", fill="y")
        page = self.page = tk.Frame(self.frame, bg=c["PANEL"])
        page.pack(side="left", fill="both", expand=True, padx=12, pady=(7, 10))
        head = tk.Frame(page, bg=c["PANEL"])
        head.pack(fill="x")
        tk.Label(head, text=number, bg=c["PANEL"], fg=c["MUTED"], font=FONT).pack(side="left")
        tk.Label(head, text=command["title"], bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10, "bold")).pack(side="left", padx=8)
        self.groups = owner.text_groups(command["key"]) if hasattr(owner, "text_groups") else []
        self.now = {}                   # id -> its text as it is in the window
        self.before = {tid: owner.text(tid) for _, them in self.groups for tid, _ in them}
        self.editing = None
        if self.groups:
            tk.Label(head, text=f"{len(self.before)} text{'s' * (len(self.before) != 1)}", bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9)).pack(side="right")
            self.now = {tid: dict(text) for tid, text in self.before.items()}
            self._make()

    def _make(self):
        c, page = self.colors, self.page
        self.font = tkfont.Font(font=FONT)
        self.tabs = []
        if len(self.groups) > 1:
            row = tk.Frame(page, bg=c["PANEL"])
            row.pack(fill="x", pady=(7, 0))
            for n, (name, them) in enumerate(self.groups):
                label = tk.Label(row, text=f"{name}  {len(them)}", font=("Segoe UI", 9), padx=10, pady=3, cursor="hand2")
                label.pack(side="left", padx=(0, 5))
                label.bind("<Button-1>", lambda e, n=n: self.show_group(n))
                self.tabs.append(label)
        high = min(MOST_ROWS, max(len(them) for _, them in self.groups)) * ROW
        row = tk.Frame(page, bg=c["PANEL"])
        row.pack(fill="x", pady=(7, 0))
        self.list = tk.Canvas(row, height=high, width=10, bg=c["PANEL"], highlightthickness=0, yscrollincrement=1, cursor="hand2")
        self.bar = ttk.Scrollbar(row, orient="vertical", command=self.list.yview)
        self.list.configure(yscrollcommand=self.bar.set)
        self.list.pack(side="left", fill="x", expand=True)
        self.list.bind("<Configure>", lambda e: self._draw())
        self.list.bind("<Button-1>", self._click)
        self.list.bind("<MouseWheel>", self._wheel)
        self.text = TextBox(c, page, [], 3, FIELD)
        self.box = self.text.box
        self.box.pack(fill="x", pady=(7, 0))
        self.box.bind("<KeyRelease>", lambda e: self._typed())
        self.box.bind("<ButtonRelease-1>", lambda e: self._example())
        self.editor.plugin.api.field_menu(self.box, lambda: self.owner.text_words(self.editing), self._typed)
        self.words = tk.Label(page, bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9), justify="left", anchor="w", wraplength=480)
        self.words.pack(fill="x", pady=(4, 0))
        self.example = tk.Label(page, bg=c["PANEL"], fg=c["FG"], font=FONT, justify="left", anchor="w", wraplength=480)
        self.example.pack(fill="x", pady=(4, 7))
        row = self.bottom = tk.Frame(page, bg=c["PANEL"])
        row.pack(fill="x")
        self.ways = ["", *self.owner.ways]
        self.way = self._choice(row, [getattr(self.owner, "same_way", "The same as the rest"), *self.owner.ways.values()], 19, self._chose)
        self.all = self._choice(row, ["Pick one", "Send all"], 8, self._chose)
        self.standard = ttk.Button(row, text="Standard text", takefocus=0, command=self._standard)
        self.standard.pack(side="right")
        self.test = ttk.Button(row, text="Send a test", takefocus=0, command=self._test)
        self.test.pack(side="right", padx=6)
        self.show_group(0)

    @staticmethod
    def _choice(row, texts, width, changed):
        box = ttk.Combobox(row, state="readonly", width=width, values=texts)
        box.bind("<<ComboboxSelected>>", lambda e: (box.selection_clear(), changed()))
        box.bind("<MouseWheel>", lambda e: "break")
        return box

    # ------------------------------------------------------------ the list
    def show_group(self, n):
        c, self.group = self.colors, n
        for i, label in enumerate(self.tabs):
            label.configure(bg=c["TRACK_BG" if i == n else "BG"], fg=c["ACCENT" if i == n else "FG"])
        self.list.yview_moveto(0)
        self.show(self.groups[n][1][0][0])

    def _draw(self):
        c, canvas, them = self.colors, self.list, self.groups[self.group][1]
        high, wide = len(them) * ROW, canvas.winfo_width()
        if high > int(canvas.cget("height")):
            self.bar.pack(side="right", fill="y", before=canvas)
        else:
            self.bar.pack_forget()
        canvas.configure(scrollregion=(0, 0, 10, high))
        canvas.delete("all")
        for n, (tid, when) in enumerate(them):
            y, now = n * ROW, self.now[tid]
            if tid == self.editing:
                canvas.create_rectangle(0, y, wide, y + ROW, width=0, fill=c["TRACK_BG"])
            changed = now["text"] != now["standard"] or now["way"]
            canvas.create_text(8, y + ROW // 2, anchor="w", font=FONT, fill=c["ACCENT" if tid == self.editing else "FG"],
                               text=self._short(when + (" •" if changed else ""), WHEN - 14))
            lines = [line for line in now["text"].split("\n") if line.strip()]
            text = (f"({len(lines)})  " if len(lines) > 1 else "") + lines[0] if lines else "(nothing)"
            canvas.create_text(WHEN, y + ROW // 2, anchor="w", font=FONT, fill=c["MUTED"], text=self._short(text, wide - WHEN - 8))

    def _short(self, text, wide):
        if self.font.measure(text) <= wide:
            return text
        while text and self.font.measure(text + "…") > wide:
            text = text[:-1]
        return text.rstrip() + "…"

    def _click(self, event):
        n = int(self.list.canvasy(event.y)) // ROW
        them = self.groups[self.group][1]
        if 0 <= n < len(them):
            self.show(them[n][0])

    def _wheel(self, event):
        if len(self.groups[self.group][1]) > MOST_ROWS:
            self.list.yview_scroll(int(-event.delta / 120 * ROW), "units")
            return "break"
        return None

    # ------------------------------------------------------------ one text
    def show(self, tid):
        self.editing, now = tid, self.now[tid]
        self.text.set(now["text"])
        self.words.configure(text="Type { for what can be filled in: " + " ".join("{%s}" % name for name, _ in self.owner.text_words(tid)))
        for box in (self.way, self.all):
            box.pack_forget()
        if not now["part"]:
            self.way.pack(side="left")
            self.way.current(self.ways.index(now["way"]))
        self._typed()

    def _typed(self):
        now = self.now[self.editing]
        now["text"] = self.box.get("1.0", "end-1c")
        more = len([line for line in now["text"].split("\n") if line.strip()]) > 1
        if more and not now["part"] and not getattr(self.owner, "picks_one", False):     # (Sound effects picks one, 1.15.0)
            self.all.current(1 if now["all"] else 0)
            self.all.pack(side="left", padx=6)
        else:
            self.all.pack_forget()
        self._draw()
        self._example()

    def _chose(self):
        self.now[self.editing].update(way=self.ways[self.way.current()], all=self.all.current() == 1)
        self._draw()
        self._example()

    def _line(self):
        """The text where the cursor is."""
        lines = self.now[self.editing]["text"].split("\n")
        at = int(self.box.index("insert").split(".")[0]) - 1
        return next((lines[i] for i in sorted(range(len(lines)), key=lambda i: abs(i - at)) if lines[i].strip()), "")

    def _example(self):
        now, line = self.now[self.editing], self._line()
        wrong = [name for name in re.findall(r"\{(\w+)\}", now["text"]) if name not in dict(self.owner.text_words(self.editing))]
        if wrong:
            said = f"{{{wrong[0]}}} can't be used here: chat would see it just like that."
        elif not line or now["way"] == "none":
            empty = getattr(self.owner, "empty_said", lambda tid: "")(self.editing) if not line else ""      # (Sound effects 1.6.0)
            said = empty or ("This part is left out." if now["part"] else "Nothing is said.")
        else:
            said = "In chat:  " + self.owner.example(self.editing, line, now["way"])
        self.example.configure(text=said)
        self.test.state(["disabled" if now["part"] or not line or now["way"] == "none" or not self.owner.connected() else "!disabled"])
        self.standard.state(["disabled" if now["text"] == now["standard"] and not now["way"] else "!disabled"])

    def _standard(self):
        now = self.now[self.editing]
        now.update(text=now["standard"], way="", all=False)
        self.show(self.editing)

    def _test(self):
        """Say the example in the real chat."""
        said = self.owner.test_text(self.editing, self._line(), self.now[self.editing]["way"])
        self.example.configure(text=f"Sent:  {said}" if said else "It wasn't sent.")
        self.test.state(["disabled"])
        self.frame.after(2000, lambda: self.frame.winfo_exists() and self._example())

    def save(self):
        for tid, now in self.now.items():
            if now != self.before[tid]:
                self.owner.change_text(tid, now["text"], now["way"], now["all"])
