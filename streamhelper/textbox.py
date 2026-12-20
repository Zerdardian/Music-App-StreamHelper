"""Boxes for texts, with the {words} in colour."""

import tkinter as tk

from .words import FIELD, lines


def entry(colors, parent, text="", width=20):
    box = tk.Entry(parent, width=width, bg=colors["PANEL"], fg=colors["FG"], insertbackground=colors["FG"], relief="flat",
                   font=("Segoe UI", 10), highlightthickness=1, highlightbackground=colors["TRACK_BG"],
                   highlightcolor=colors["ACCENT"], disabledbackground=colors["BG"], disabledforeground=colors["MUTED"])
    box.insert(0, text)
    return box


class TextBox:
    """Texts, one on each line."""

    def __init__(self, colors, parent, texts, height, field=FIELD):
        self.field = field              # what a {word} looks like
        self.box = tk.Text(parent, height=height, width=10, wrap="word", undo=True, bg=colors["BG"], fg=colors["FG"],
                           insertbackground=colors["FG"], selectbackground=colors["TRACK_BG"], selectforeground=colors["FG"],
                           relief="flat", font=("Segoe UI", 10), padx=8, pady=5, spacing1=1, spacing3=2, borderwidth=0,
                           highlightthickness=1, highlightbackground=colors["TRACK_BG"], highlightcolor=colors["ACCENT"])
        self.box.tag_configure("word", foreground=colors["ACCENT"])
        self.box.tag_configure("line", lmargin2=14)         # (a long text goes on a bit further in)
        self.box.bind("<<Modified>>", self._typed)
        self.box.bind("<Tab>", self._next)
        self.box.bind("<Return>", self._new_line)
        self.set("\n".join(texts))

    def _typed(self, event=None):
        if self.box.edit_modified():
            self.box.edit_modified(False)
            self.box.tag_add("line", "1.0", "end")
            self.box.tag_remove("word", "1.0", "end")
            for match in self.field.finditer(self.box.get("1.0", "end")):
                self.box.tag_add("word", f"1.0+{match.start()}c", f"1.0+{match.end()}c")

    def _next(self, event):
        self.box.tk_focusNext().focus_set()
        return "break"

    def _new_line(self, event):
        """(Not the Save button of the window.)"""
        self.box.insert("insert", "\n")
        self.box.see("insert")
        return "break"

    def set(self, text):
        self.box.delete("1.0", "end")
        self.box.insert("1.0", text)
        self.box.edit_reset()

    def get(self):
        return lines(self.box.get("1.0", "end-1c"))
