"""A list on a page in Settings: a row for each command or timer, with a tick in front and ✕ at the end."""

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from .textbox import entry
from .words import parts

HIGH, GAP = 34, 4               # of a row, and between them
ICON = 24                       # a reward's picture in front of its name
TICK, CROSS = 34, 32            # the width of both ends
FONT, HEAD = ("Segoe UI", 10), ("Segoe UI", 8, "bold")


class Table:
    """columns: [(title, width)], width 0: what's left. toggle, open and remove get the id of the row; empty: what's there
    without any rows."""

    def __init__(self, colors, parent, columns, height, toggle, open, remove, empty="", high=HIGH):
        self.colors, self.columns, self.empty, self.high = colors, columns, empty, high         # high: of a row
        self.toggle, self.open, self.remove = toggle, open, remove
        self.rows, self._over = [], None
        self.font, self.small = tkfont.Font(font=FONT), tkfont.Font(font=HEAD)
        self._widths = {}               # text -> how wide it is
        self.frame = ttk.Frame(parent)
        self.head = tk.Canvas(self.frame, height=20, width=10, bg=colors["BG"], highlightthickness=0)
        if any(title for title, _ in columns):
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
        if toggle is not None:
            self.canvas.bind("<Button-3>", self._menu)

    def fill(self, rows):
        """rows: [{"id", "on", "cells"}], also with "color" (of the stripe) and "cross" (False: it can't be removed) and "tick" (False: there's none); a cell is a text, a text and what's under it (a tuple, for high rows), or
        a list of (name, colour): labels. "icon": (a tk.PhotoImage or None, the colour behind it, what hovering it says) in front of the
        first cell."""
        if rows != self.rows:
            self.rows = rows
            self.draw()

    @property
    def _high(self):
        return len(self.rows) * (self.high + GAP)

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

    def _width(self, text):
        """(Measuring is slow in Tk: what was measured before is remembered.)"""
        found = self._widths.get(text)
        if found is None:
            if len(self._widths) > 5000:
                self._widths.clear()
            found = self._widths[text] = self.font.measure(text)
        return found

    def _short(self, text, wide):
        """The longest start of text that fits with "…" after it (found by halving)."""
        low, high = 0, len(text)
        while low < high:
            middle = (low + high + 1) // 2
            if self._width(text[:middle] + "…") <= wide:
                low = middle
            else:
                high = middle - 1
        text = text[:low]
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
            high = self.high
            top, middle = n * (high + GAP), n * (high + GAP) + high // 2
            canvas.create_rectangle(0, top, wide, top + high, width=0, fill=colors["PANEL"], tags=f"row{n}")
            if row["on"]:
                canvas.create_rectangle(0, top, 3, top + high, width=0, fill=row.get("color") or colors["ACCENT"])
            tick = row.get("tick", True)
            if tick:
                canvas.create_rectangle(11, middle - 7, 25, middle + 7, width=0, fill=colors["FG"])
            if row["on"] and tick:
                canvas.create_line(14, middle - 4, 22, middle + 4, width=2, fill=colors["BG"])
                canvas.create_line(22, middle - 4, 14, middle + 4, width=2, fill=colors["BG"])
            icon = row.get("icon")
            for n_cell, ((x, width), cell) in enumerate(zip(places, row["cells"])):
                if n_cell == 0 and icon is not None:
                    self._icon(icon, x, middle, n)
                    x, width = x + ICON + 8, width - ICON - 8
                self._cell(cell, x, middle, width - 10, row["on"])
            if row.get("cross", True):
                canvas.create_text(wide - CROSS // 2, middle, text="✕", font=FONT, fill=colors["MUTED"], tags=f"cross{n}")

    def _icon(self, icon, x, y, n):
        image, color, tip = icon
        canvas, half = self.canvas, ICON // 2
        tag = f"icon{n}"
        canvas.create_rectangle(x, y - half, x + ICON, y + half, width=0, fill=color or self.colors["TRACK_BG"], tags=tag)
        if image is not None:
            canvas.create_image(x + half, y, image=image, tags=tag)
        if tip:
            canvas.tag_bind(tag, "<Enter>", lambda e: self._tip(tip, e))
            canvas.tag_bind(tag, "<Leave>", lambda e: self._tip(None, e))

    def _tip(self, text, event):
        """A small note next to the mouse, or none."""
        tip = getattr(self, "_tip_win", None)
        if tip is not None and tip.winfo_exists():
            tip.destroy()
        self._tip_win = None
        if not text:
            return
        tip = self._tip_win = tk.Toplevel(self.canvas)
        tip.wm_overrideredirect(True)
        tip.attributes("-topmost", True)
        tk.Label(tip, text=text, bg=self.colors["PANEL"], fg=self.colors["FG"], font=("Segoe UI", 9), padx=8, pady=4,
                 highlightthickness=1, highlightbackground=self.colors["TRACK_BG"]).pack()
        tip.geometry(f"+{event.x_root + 14}+{event.y_root + 12}")

    def _cell(self, cell, x, y, wide, on):
        canvas, colors, end = self.canvas, self.colors, x + wide
        if isinstance(cell, tuple):             # (a text, and what's under it)
            canvas.create_text(x, y - 9, anchor="w", text=cell[0] if self._width(cell[0]) <= wide else self._short(cell[0], wide), font=FONT, fill=colors["FG"])
            canvas.create_text(x, y + 10, anchor="w", text=cell[1], font=("Segoe UI", 9), fill=colors["MUTED"])
            return
        if isinstance(cell, str):
            whole = self._width(cell) <= wide
            for text, word in parts(cell):
                shown = text if whole or self._width(text + "…") <= end - x else self._short(text, end - x) or "…"
                canvas.create_text(x, y, anchor="w", text=shown, font=FONT,
                                   fill=colors["MUTED"] if not on else colors["ACCENT"] if word else colors["FG"])
                x += self._width(shown)
                if shown != text:
                    break
            return
        for name, color in cell:
            width = self._width(name) + 10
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
        n, inside = divmod(y, self.high + GAP)
        if not 0 <= n < len(self.rows) or inside >= self.high:
            return None
        cross = event.x > self.canvas.winfo_width() - CROSS and self.rows[n].get("cross", True)
        return n, "tick" if event.x < TICK and self.rows[n].get("tick", True) else "cross" if cross else "open"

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

    def _menu(self, event):
        """Right-click: turn it on or off, change it, or remove it."""
        at = self._at(event)
        if at is None:
            return
        row = self.rows[at[0]]
        menu = tk.Menu(self.canvas, tearoff=False)
        if row.get("tick", True):
            menu.add_command(label="Turn off" if row["on"] else "Turn on", command=lambda: self.toggle(row["id"]))
        menu.add_command(label="Change…", command=lambda: self.open(row["id"]))
        if self.remove is not None and row.get("cross", True):
            menu.add_separator()
            menu.add_command(label="Remove…", command=lambda: self.remove(row["id"]))
        menu.tk_popup(event.x_root, event.y_root)

    def _wheel(self, event):
        if self._high > self.canvas.winfo_height():
            self.canvas.yview_scroll(int(-event.delta / 120 * 40), "units")
        return "break"


class Filter:
    """Tabs above a list, and a box to search in it. changed() is called when the user chose something. below: the frame that the box is in, if that isn't next to the tabs."""

    def __init__(self, colors, parent, names, changed, width=20, pad=12, below=None, size=10):
        self.colors, self.names, self.changed, self.tab, self.tabs = colors, names, changed, 0, []
        row = self.row = ttk.Frame(parent)
        row.pack(fill="x", pady=(0, 10))
        for n, name in enumerate(names):
            label = tk.Label(row, bg=colors["PANEL"], font=("Segoe UI", size), padx=pad, pady=4, cursor="hand2")
            label.pack(side="left", padx=(0, 5 if size == 10 else 3))
            label.bind("<Button-1>", lambda e, n=n: self.show(n))
            self.tabs.append(label)
        row = row if below is None else below
        self.search = entry(colors, row, "", width)
        self.search.pack(side="right", ipady=3)
        self.search.bind("<KeyRelease>", lambda e: changed())
        ttk.Label(row, text="Search", style="Muted.TLabel").pack(side="right", padx=8)

    def show(self, n):
        self.tab = n
        self.changed()

    def rows(self, rows):
        """rows: [(the name of its tab, what else can be searched for, a row)]. Returns the rows to show."""
        for n, (label, name) in enumerate(zip(self.tabs, self.names)):
            count = len([row for row in rows if not n or row[0] == name])
            label.configure(text=f"{name}  {count}", bg=self.colors["TRACK_BG" if n == self.tab else "PANEL"],
                            fg=self.colors["ACCENT" if n == self.tab else "FG"])
        typed = self.search.get().strip().casefold()
        return [row for source, also, row in rows if (not self.tab or source == self.names[self.tab]) and
                typed in f"{row['cells'][0]} {also} {row['cells'][1]}".casefold()]
