"""A list on a page in Settings: a row for each command or timer, with a tick in front and ✕ at the end."""

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from .words import parts

HIGH, GAP = 34, 4               # of a row, and between them
TICK, CROSS = 34, 32            # the width of both ends
FONT, HEAD = ("Segoe UI", 10), ("Segoe UI", 8, "bold")


class Table:
    """columns: [(title, width)], width 0: what's left. toggle, open and remove get the id of the row; empty: what's there
    without any rows."""

    def __init__(self, colors, parent, columns, height, toggle, open, remove, empty=""):
        self.colors, self.columns, self.empty = colors, columns, empty
        self.toggle, self.open, self.remove = toggle, open, remove
        self.rows, self._over = [], None
        self.font, self.small = tkfont.Font(font=FONT), tkfont.Font(font=HEAD)
        self.frame = ttk.Frame(parent)
        self.head = tk.Canvas(self.frame, height=20, width=10, bg=colors["BG"], highlightthickness=0)
        self.head.grid(row=0, column=0, sticky="ew")
        self.canvas = tk.Canvas(self.frame, height=height, width=10, bg=colors["BG"], highlightthickness=0, yscrollincrement=1)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        self.bar = ttk.Scrollbar(self.frame, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.frame.columnconfigure(0, weight=1)
        self.frame.rowconfigure(1, weight=1)
        self.canvas.bind("<Configure>", lambda e: self.draw())
        self.canvas.bind("<MouseWheel>", self._wheel)
        self.canvas.bind("<Motion>", lambda e: self._hover(self._at(e)))
        self.canvas.bind("<Leave>", lambda e: self._hover(None))
        self.canvas.bind("<ButtonRelease-1>", self._click)

    def fill(self, rows):
        """rows: [{"id", "on", "cells"}], also with "color" (of the stripe) and "cross" (False: it can't be removed); a cell is a text, or a list of (name, colour): labels."""
        if rows != self.rows:
            self.rows = rows
            self.draw()

    @property
    def _high(self):
        return len(self.rows) * (HIGH + GAP)

    def _places(self):
        """[(x, width)] of the columns."""
        wide = self.canvas.winfo_width()
        rest = wide - TICK - CROSS - sum(width for _, width in self.columns)
        found, x = [], TICK
        for _, width in self.columns:
            width = width or max(60, rest)
            found.append((x, width))
            x += width
        return found

    def _short(self, text, wide):
        while text and self.font.measure(text + "…") > wide:
            text = text[:-1]
        return text.rstrip() + "…" if text else ""

    def draw(self):
        canvas, colors, places = self.canvas, self.colors, self._places()
        if self._high > canvas.winfo_height() > 1:
            self.bar.grid(row=1, column=1, sticky="ns")
        else:
            self.bar.grid_remove()
            canvas.yview_moveto(0)
        self.head.delete("all")
        for (title, _), (x, _) in zip(self.columns, places):
            self.head.create_text(x, 9, anchor="w", text=title, font=self.small, fill=colors["MUTED"])
        canvas.delete("all")
        wide = canvas.winfo_width()
        canvas.configure(scrollregion=(0, 0, wide, max(self._high, 1)))
        if not self.rows:
            canvas.create_text(2, 8, anchor="nw", text=self.empty, font=FONT, fill=colors["MUTED"], width=max(100, wide - 10))
        for n, row in enumerate(self.rows):
            top, middle = n * (HIGH + GAP), n * (HIGH + GAP) + HIGH // 2
            canvas.create_rectangle(0, top, wide, top + HIGH, width=0, fill=colors["PANEL"], tags=f"row{n}")
            if row["on"]:
                canvas.create_rectangle(0, top, 3, top + HIGH, width=0, fill=row.get("color") or colors["ACCENT"])
            canvas.create_rectangle(11, middle - 7, 25, middle + 7, width=0, fill=colors["FG"])
            if row["on"]:
                canvas.create_line(14, middle - 4, 22, middle + 4, width=2, fill=colors["BG"])
                canvas.create_line(22, middle - 4, 14, middle + 4, width=2, fill=colors["BG"])
            for (x, width), cell in zip(places, row["cells"]):
                self._cell(cell, x, middle, width - 10, row["on"])
            if row.get("cross", True):
                canvas.create_text(wide - CROSS // 2, middle, text="✕", font=FONT, fill=colors["MUTED"], tags=f"cross{n}")

    def _cell(self, cell, x, y, wide, on):
        canvas, colors, end = self.canvas, self.colors, x + wide
        if isinstance(cell, str):
            whole = self.font.measure(cell) <= wide
            for text, word in parts(cell):
                shown = text if whole or self.font.measure(text + "…") <= end - x else self._short(text, end - x) or "…"
                canvas.create_text(x, y, anchor="w", text=shown, font=FONT,
                                   fill=colors["MUTED"] if not on else colors["ACCENT"] if word else colors["FG"])
                x += self.font.measure(shown)
                if shown != text:
                    break
            return
        for name, color in cell:
            width = self.font.measure(name) + 10
            if x + width > end:
                canvas.create_text(x, y, anchor="w", text="…", font=FONT, fill=colors["MUTED"])
                break
            canvas.create_rectangle(x, y - 10, x + width, y + 10, outline=color if on else colors["TRACK_BG"])
            canvas.create_text(x + width // 2, y, text=name, font=FONT, fill=color if on else colors["MUTED"])
            x += width + 4

    # ------------------------------------------------------------ the mouse
    def _at(self, event):
        """(row, "tick", "open" or "cross"), or None."""
        y = int(self.canvas.canvasy(event.y))
        n, inside = divmod(y, HIGH + GAP)
        if not 0 <= n < len(self.rows) or inside >= HIGH:
            return None
        cross = event.x > self.canvas.winfo_width() - CROSS and self.rows[n].get("cross", True)
        return n, "tick" if event.x < TICK else "cross" if cross else "open"

    def _hover(self, at):
        if at == self._over:
            return
        self._over = at
        for n in range(len(self.rows)):
            self.canvas.itemconfigure(f"row{n}", fill=self.colors["TRACK_BG" if at and at == (n, "open") else "PANEL"])
            self.canvas.itemconfigure(f"cross{n}", fill=self.colors["FG" if at == (n, "cross") else "MUTED"])
        self.canvas.configure(cursor="hand2" if at else "")

    def _click(self, event):
        at = self._at(event)
        if at is not None:
            {"tick": self.toggle, "cross": self.remove, "open": self.open}[at[1]](self.rows[at[0]]["id"])

    def _wheel(self, event):
        if self._high > self.canvas.winfo_height():
            self.canvas.yview_scroll(int(-event.delta / 120 * 40), "units")
        return "break"
