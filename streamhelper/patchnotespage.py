"""The tab Settings › Patch notes: its own webhook, the title, what's collected, and the list that waits to be posted (see patchnotes.py)."""

import os
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .editor import Choice
from .patchnotes import PICTURES, PING, WORDS
from .textbox import entry

HALF = 290                      # pixels of text in a column
ROW, HEAD, NOTE = 26, 24, 22    # pixels of a line, of the name of a section and of a note, in the list
LOOK = 2000                     # ms: while it's shown, how often it looks for changes made elsewhere
SIGNS = {"+": ("＋", "#3ecf6e"), "-": ("－", "#e05a5a"), "~": ("✎", "#e0b040"), "own": ("•", None)}
COLLECT = (("sounds", "🔊 Sound effects", ""), ("commands", "💬 Chat commands", ""), ("rewards", "🎁 Rewards", "and Power-ups"),
           ("emotes", "😺 Emotes", "Twitch's own (sub, follower, Bits) and the sites you turned on in Chat: 7TV, BetterTTV, FrankerFaceZ"),
           ("goals", "🎯 Goals", "a new goal, and a goal that was reached"),
           ("schedule", "📅 Schedule", "stream days added, moved or taken off (your Twitch schedule)"))


class PatchNotesPage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.win, self.colors = pages, pages.plugin, pages.win, pages.colors
        self.notes, c = self.plugin.patch_notes, pages.colors
        self._rows = []                 # what's in the list: (y, row)
        self._looking = None
        self._last = None               # what the list showed the last time
        self._layout = []               # [(section, [line])] shown
        self._drag = self._target = None        # what's being dragged ("line" or "section", it), and where it would go
        self._typing = self._entry = None       # what's being typed in the list: (what, key), see _type(); and its box
        self._typing_y = 0
        self._bottom = 0
        for column in (0, 1):
            page.columnconfigure(column, weight=1, uniform="half")
        page.rowconfigure(1, weight=1)
        left, right = ttk.Frame(page), ttk.Frame(page)
        for column, half in enumerate((left, right)):
            half.grid(row=0, column=column, sticky="new", padx=(0, 26) if not column else 0)

        from .webhookspage import WhereLine
        self.where = WhereLine(pages, left, "patch", HALF).pack(fill="x")
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(8, 0))
        ttk.Button(row, text="Send a test", takefocus=0, command=self._test).pack(side="left")
        self.told = ttk.Label(row, style="Muted.TLabel", wraplength=HALF - 100, justify="left")
        self.told.pack(side="left", padx=10)
        pages._note(left, "Its webhook, with its name and picture: Settings › Webhooks. In a forum channel each post becomes a thread of "
                          "its own, named after the title.", 4, HALF)

        pages._head(right, "THE MESSAGE", 0)
        row = ttk.Frame(right)
        row.pack(fill="x", pady=(0, 4))
        ttk.Label(row, text="Standard title").pack(side="left")
        self.title = entry(c, row, self.notes.saved["title"], 24)
        self.title.pack(side="right", ipady=3)
        self.title.bind("<FocusOut>", lambda e: self._keep_title())
        self.title.bind("<Return>", lambda e: self._keep_title())
        pages._note(right, "{date} is the day it's posted, {channel} your channel's name.", 0, HALF)
        self.texts, self._typing_in = {}, None      # {(which, once): entry}; the last one typed in, for Words…
        for which, text in (("intro", "Standard intro (above the cards)"), ("outro", "Standard sign-off (under the last card)")):
            ttk.Label(right, text=text).pack(anchor="w", pady=(6, 2))
            self._text_box(right, which, False).pack(fill="x", ipady=3)
        row = ttk.Frame(right)
        row.pack(fill="x", pady=(4, 0))
        self.words_button = ttk.Button(row, text="{ } Words…", takefocus=0, command=self._words_menu)
        self.words_button.pack(side="left")
        ttk.Label(row, text="{schedule.next}, {goal.1.left}, {date}, …  Empty: none.", style="Muted.TLabel").pack(side="left", padx=(8, 0))
        row = ttk.Frame(right)
        row.pack(fill="x", pady=(8, 0))
        ttk.Label(row, text="Ping").pack(side="left")
        self.role = entry(c, row, self.notes.saved["role"], 20)
        self.role.bind("<FocusOut>", lambda e: self._keep_ping())
        self.role.bind("<Return>", lambda e: self._keep_ping())
        self.ping = Choice(row, PING, self.notes.saved["ping"] if self.notes.saved["ping"] in PING else "", 12, self._keep_ping)
        self.ping.pack(side="right")
        self.ping_told = ttk.Label(right, style="Muted.TLabel", wraplength=HALF, justify="left")
        self.ping_told.pack(anchor="w")
        self._show_role()
        row = ttk.Frame(right)
        row.pack(fill="x", pady=(8, 0))
        ttk.Label(row, text="Picture on the first card").pack(side="left")
        self.banner_button = ttk.Button(row, text="Choose…", takefocus=0, command=self._choose_banner)
        self.picture = Choice(row, PICTURES, self.notes.saved["picture"] if self.notes.saved["picture"] in PICTURES else "", 26, self._keep_picture)
        self.picture.pack(side="right")
        self.picture_told = ttk.Label(right, style="Muted.TLabel", wraplength=HALF, justify="left")
        self.picture_told.pack(anchor="w")
        self._show_picture()
        ttk.Label(left, text="Collect by themselves").pack(anchor="w", pady=(14, 4))
        ticks = ttk.Frame(left)
        ticks.pack(fill="x")
        for column in (0, 1):
            ticks.columnconfigure(column, weight=1, uniform="tick")
        self.collect = {}
        for n, (key, text, about) in enumerate(COLLECT):
            cell = ttk.Frame(ticks)
            cell.grid(row=n // 2, column=n % 2, sticky="nw", pady=(0, 3))
            var = self.collect[key] = tk.BooleanVar(self.win, self.notes.saved["collect"].get(key, True))
            ttk.Checkbutton(cell, text=text, variable=var, takefocus=0, command=lambda k=key: self._collect(k)).pack(anchor="w")
            if about:
                ttk.Label(cell, text=about, style="Muted.TLabel", wraplength=HALF // 2 - 10, justify="left").pack(anchor="w", padx=(22, 0))
        pages._note(left, "New, removed and renamed ones; also a sound's command, a command's text, a price, and on or off. Emotes: "
                           "your channel's only, compared with the last post; the new ones go in one picture, side by side.", 2, HALF)

        below = ttk.Frame(page)
        below.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(16, 0))
        self.plan_box = tk.Frame(below, bg="#2a3550", highlightthickness=1, highlightbackground=c["ACCENT"], padx=10, pady=6)
        self.plan_line = tk.Label(self.plan_box, bg="#2a3550", fg=c["FG"], font=("Segoe UI Semibold", 10), anchor="w", justify="left")
        self.plan_line.grid(row=0, column=0, sticky="w")
        self.plan_more = tk.Label(self.plan_box, bg="#2a3550", fg=c["MUTED"], font=("Segoe UI", 9), anchor="w", justify="left", wraplength=HALF * 2 - 160)
        self.plan_more.grid(row=1, column=0, sticky="w")
        self.plan_box.columnconfigure(0, weight=1)
        ttk.Button(self.plan_box, text="Change…", takefocus=0, command=self._post_later).grid(row=0, column=1, rowspan=2, padx=(8, 0))
        ttk.Button(self.plan_box, text="Don't post", takefocus=0, command=self._drop_plan).grid(row=0, column=2, rowspan=2, padx=(8, 0))
        self._plan_shown = None
        head = ttk.Frame(below)
        self._below_head = head
        head.pack(fill="x")
        ttk.Label(head, text="WAITING TO BE POSTED", style="Section.TLabel").pack(side="left")
        self.since = ttk.Label(head, style="Muted.TLabel")
        self.since.pack(side="left", padx=10)
        ttk.Label(head, text="⋮⋮ drag  ·  ＋ Note  ·  ✎ other words  ·  ✕ leave out", style="Muted.TLabel").pack(side="right")
        box = tk.Frame(below, bg=c["TRACK_BG"], padx=1, pady=1)
        box.pack(fill="x", pady=(6, 0))
        self.bar = ttk.Scrollbar(box, orient="vertical")
        self.canvas = tk.Canvas(box, height=230, bg=c["BG"], highlightthickness=0, borderwidth=0, yscrollcommand=self.bar.set)
        self.bar.configure(command=self.canvas.yview)
        self.bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self._draw())
        self.canvas.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-e.delta / 120) * 2, "units"))
        self.canvas.bind("<Motion>", self._hover)
        self.canvas.bind("<Button-1>", self._click)
        self.canvas.bind("<B1-Motion>", self._dragging)
        self.canvas.bind("<ButtonRelease-1>", self._dropped)
        row = ttk.Frame(below)
        row.pack(fill="x", pady=(10, 0))
        ttk.Label(row, text="This time's title", width=18).pack(side="left")
        self.once = entry(c, row, self.notes.title(), 40)
        self.once.pack(side="left", padx=(8, 0), ipady=3)
        self.once.bind("<FocusOut>", lambda e: self._keep_once())
        self.once.bind("<Return>", lambda e: self._keep_once())
        ttk.Label(row, text="Only for the next post: after it, the standard ones again.", style="Muted.TLabel").pack(side="left", padx=(8, 0))
        for which, text in (("intro", "This time's intro"), ("outro", "This time's sign-off")):
            row = ttk.Frame(below)
            row.pack(fill="x", pady=(4, 0))
            ttk.Label(row, text=text, width=18).pack(side="left")
            self._text_box(row, which, True, 60).pack(side="left", padx=(8, 0), ipady=3)
        row = ttk.Frame(below)
        row.pack(fill="x", pady=(8, 0))
        self.post_button = ttk.Button(row, text="Post patch notes", style="Accent.TButton", takefocus=0, command=self._post)
        self.post_button.pack(side="left")
        ttk.Button(row, text="Preview…", takefocus=0, command=self._preview).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="Post later…", takefocus=0, command=self._post_later).pack(side="left", padx=(8, 0))
        for text, command in (("＋ A line of my own", self._add_own), ("＋ A section", self._add_section),
                              ("Back to the standard order", self._standard), ("Clear the list", self._clear)):
            ttk.Button(row, text=text, takefocus=0, command=command).pack(side="left", padx=(8, 0))
        self.always = tk.BooleanVar(self.win, bool(self.notes.saved["preview"]))
        ttk.Checkbutton(below, text="Always show the preview before posting", variable=self.always, takefocus=0,
                        command=self._keep_always).pack(anchor="w", pady=(8, 0))
        pages._note(below, "Post then opens the preview first; Post in it sends.", 0, HALF * 2)
        row = ttk.Frame(below)
        row.pack(fill="x", pady=(6, 0))
        ttk.Button(row, text="Posted…", takefocus=0, command=self._open_posted).pack(side="left")
        self.posted = ttk.Label(row, style="Muted.TLabel")
        self.posted.pack(side="left", padx=(10, 0))
        ttk.Label(row, text="change or remove what you posted", style="Muted.TLabel").pack(side="right")
        self._shown = None              # the preview, while it's open
        self.refresh()

    # ------------------------------------------------------------ the list
    def shown(self):
        """Its tab is shown: look again now, and every few seconds while it stays shown (changes can be made in other windows)."""
        self.refresh()
        if self._looking is None:
            self._look()

    def _look(self):
        self._looking = None
        if not self.canvas.winfo_exists() or not self.canvas.winfo_ismapped():
            return
        if self._drag is None and self._typing is None:
            self.refresh(quiet=True)
        self._looking = self.win.after(LOOK, self._look)

    def refresh(self, quiet=False):
        self.where.refresh()
        self.show_plan()
        notes = self.notes.saved
        layout = self.notes.layout()
        now = (repr(layout), notes["since"])
        if quiet and now == self._last:
            return
        self._last, self._layout = now, layout
        count = self.notes.count(layout)
        since = time.localtime(notes["since"]) if notes["since"] else None
        self.since.configure(text=(f"{count} change{'s' * (count != 1)}" if count else "Nothing yet") +
                             (f" since {since.tm_mday} {time.strftime('%b', since)}" if since else ""))
        last = notes["last"]
        if last and not self.posted.cget("text").startswith(("Posting", "Posted")):
            day = time.localtime(last["at"])
            self.posted.configure(text=f"Last posted {day.tm_mday} {time.strftime('%b', day)}: {last['count']} line{'s' * (last['count'] != 1)}"
                                  + (", as a new thread" if last.get("thread") else ""))
        self._draw()

    def _draw(self):
        c, colors = self.canvas, self.colors
        c.delete("all")
        if self._entry is not None:
            self._entry.destroy()
            self._entry = None
        width = c.winfo_width()
        if width <= 10:
            return
        self._rows, y = [], 0
        typing = self._typing or ("", None)
        most = max(10, (width - 150) // 7)
        cut = lambda text, n=most: text if len(text) <= n else text[:n - 1] + "…"
        right = lambda x, y, text, tag, key, size=10: c.create_text(x, y, text=text, anchor="center", fill=colors["MUTED"],
                                                                     font=("Segoe UI", size), tags=(tag, key))
        hint = lambda y: c.create_text(width - 10, y, text="Enter: keep  ·  Esc: not", anchor="e", fill=colors["MUTED"], font=("Segoe UI", 8))
        anything = any(lines for _, lines in self._layout)
        if typing[0] == "new_section":
            middle = y + HEAD // 2 + 2
            c.create_rectangle(0, y, width, y + HEAD, fill=colors["PANEL"], outline="")
            self._box(30, middle, width - 30 - 150, HEAD - 4, "")
            hint(middle)
            self._rows.append((y, HEAD, "typing", None))
            y += HEAD
        for section, lines in self._layout:
            mine = bool(section.get("mine"))
            adding = typing[0] == "new_own" and section["id"] == "own"
            if not lines and not adding and not (mine and anything):
                continue
            middle = y + HEAD // 2 + 2
            c.create_rectangle(0, y, width, y + HEAD, fill=colors["PANEL"], outline="")
            c.create_text(8, middle, text="⋮⋮", anchor="w", fill=colors["MUTED"], font=("Segoe UI", 8))
            if typing == ("name", section["id"]):
                self._box(30, middle, width - 30 - 150, HEAD - 4, self.notes.name_of(section))
                hint(middle)
            else:
                name = self.notes.name_of(section)
                if not mine and not section.get("name"):
                    name = name.split(" ", 1)[1]
                c.create_text(30, middle, text=cut(name.upper(), most - 10), anchor="w", fill=colors["MUTED"], font=("Segoe UI Semibold", 8))
                if mine:
                    c.create_text(width - 62, middle, text="your section", anchor="e", fill=colors["MUTED"], font=("Segoe UI", 8))
                    right(width - 16, middle, "✕", "drop", section["id"])
                right(width - 40, middle, "✎", "rename", section["id"])
            self._rows.append((y, HEAD, "section", section))
            y += HEAD
            if not lines and not adding:
                c.create_text(44, y + ROW // 2, text="Drag lines here", anchor="w", fill=colors["MUTED"], font=("Segoe UI", 9, "italic"))
                self._rows.append((y, ROW, "empty", section))
                y += ROW
            for line in lines:
                key, off = line["key"], line["off"]
                mark, color = SIGNS[line["sign"]]
                text = line["words"].replace("\\", "").replace("**", "")
                fg = colors["MUTED"] if off else colors["FG"]
                middle = y + ROW // 2
                c.create_line(0, y, width, y, fill=colors["TRACK_BG"])
                c.create_text(8, middle, text="⋮⋮", anchor="w", fill=colors["MUTED"], font=("Segoe UI", 8))
                c.create_text(26, middle, text=mark, anchor="w", fill=colors["MUTED"] if off else color or colors["FG"],
                              font=("Segoe UI Semibold", 10))
                if typing == ("words", key):
                    self._box(44, middle, width - 44 - 150, ROW - 4, text)
                    hint(middle)
                else:
                    c.create_text(44, middle, text=cut(text), anchor="w", fill=fg,
                                  font=("Segoe UI", 9, "overstrike") if off else ("Segoe UI", 9))
                    if not line["note"] and typing != ("note", key):
                        right(width - 76, middle, "＋ Note", "note", key, 8)
                    if line["mine"] or line["sign"] == "own":
                        c.create_text(width - 104, middle, text="your words" if line["mine"] else "your own", anchor="e",
                                      fill=colors["MUTED"], font=("Segoe UI", 8))
                    right(width - 40, middle, "✎", "edit", key)
                    right(width - 16, middle, "↺" if off else "✕", "off", key)
                self._rows.append((y, ROW, "line", line))
                y += ROW
                if line["note"] or typing == ("note", key):
                    middle = y + NOTE // 2
                    c.create_text(48, middle, text="↳", anchor="w", fill=colors["MUTED"], font=("Segoe UI", 9))
                    if typing == ("note", key):
                        self._box(64, middle, width - 64 - 150, NOTE - 2, line["note"])
                        hint(middle)
                    else:
                        c.create_text(64, middle, text=cut(line["note"], most - 4), anchor="w", fill=colors["MUTED"],
                                      font=("Segoe UI", 9, "italic"))
                        right(width - 40, middle, "✎", "note", key)
                        right(width - 16, middle, "✕", "unnote", key)
                    self._rows.append((y, NOTE, "note", line))
                    y += NOTE
            if adding:
                middle = y + ROW // 2
                c.create_line(0, y, width, y, fill=colors["TRACK_BG"])
                c.create_text(26, middle, text="•", anchor="w", fill=colors["FG"], font=("Segoe UI Semibold", 10))
                self._box(44, middle, width - 44 - 150, ROW - 4, "")
                hint(middle)
                self._rows.append((y, ROW, "typing", None))
                y += ROW
        if not anything and typing[0] not in ("new_own", "new_section"):
            c.create_text(width // 2, y + 40, text="Nothing has changed since you last posted.\nNew, removed and changed sounds, commands, "
                          "rewards and emotes, goals and the schedule come here by themselves.", justify="center", fill=colors["MUTED"],
                          font=("Segoe UI", 9))
            y += 80
        self._bottom = y
        c.configure(scrollregion=(0, 0, width, max(c.winfo_height(), y)))
        if self._entry is not None:             # (where it's typed in is in sight)
            top, bottom = self._typing_y - 30, self._typing_y + 30
            shown = c.canvasy(0), c.canvasy(c.winfo_height())
            if top < shown[0] or bottom > shown[1]:
                c.yview_moveto(max(0, top) / max(1, y))

    def _box(self, x, y, width, height, text):
        """The box where it's typed, in the list (what for: self._typing)."""
        self._entry = box = entry(self.colors, self.canvas, text, 40)
        box.bind("<Return>", lambda e: self._typed(box, True))
        box.bind("<KP_Enter>", lambda e: self._typed(box, True))
        box.bind("<Escape>", lambda e: self._typed(box, False))
        box.bind("<FocusOut>", lambda e: self._typed(box, True))
        self.canvas.create_window(x, y, window=box, anchor="w", width=max(80, width), height=height)
        self._typing_y = y
        box.icursor("end")
        box.focus_set()

    def _type(self, what, key=None):
        """Start typing: "note", "words" (of a line), "name" (of a section), "new_own" or "new_section"."""
        if self._typing is not None and self._entry is not None:
            self._typed(self._entry, True, redraw=False)
        self._typing = (what, key)
        self._draw()

    def _typed(self, box, keep, redraw=True):
        """Typing in that box is done: keep what's typed, or not."""
        if self._typing is None or box is not self._entry:
            return
        (what, key), text = self._typing, box.get()
        self._typing = None
        if keep:
            if what == "note":
                self.notes.note(key, text)
            elif what == "words" and key.startswith("own:"):
                self.notes.change_own(key, text)
            elif what == "words":
                self.notes.edit(key, text=text)
            elif what == "name":
                self.notes.rename_section(key, text)
            elif what == "new_own":
                self.notes.add_own(text)
            elif what == "new_section":
                self.notes.add_section(text)
        if redraw:
            self.refresh()

    def _at(self, event):
        """(what's under the mouse: "drag", "edit", "off", "note", "unnote", "rename", "drop" or "", the row) or None."""
        x, y = event.x, self.canvas.canvasy(event.y)
        row = next((row for row in self._rows if row[0] <= y < row[0] + row[1]), None)
        if row is None:
            return None
        width, kind = self.canvas.winfo_width(), row[2]
        if kind in ("empty", "typing"):
            return "", row
        if self._typing is not None and (self._typing[1] == (row[3]["id"] if kind == "section" else row[3]["key"])) and \
                (kind, self._typing[0]) in (("section", "name"), ("line", "words"), ("note", "note")):
            return "", row
        if x < 22 and kind in ("line", "section"):
            return "drag", row
        if x >= width - 28:
            return {"line": "off", "note": "unnote", "section": "drop" if row[3].get("mine") else ""}[kind], row
        if x >= width - 52:
            return {"line": "edit", "note": "note", "section": "rename"}[kind], row
        if kind == "line" and not row[3]["note"] and width - 100 <= x < width - 52:
            return "note", row
        return "", row

    def _hover(self, event):
        found = self._at(event)
        self.canvas.configure(cursor="fleur" if found and found[0] == "drag" else "hand2" if found and found[0] else "")

    def _click(self, event):
        found = self._at(event)
        if self._typing is not None and self._entry is not None:        # (a click elsewhere in the list: what's typed is kept)
            self._typed(self._entry, True)
            found = self._at(event)
        if not found or not found[0]:
            return
        what, (_y, _h, kind, data) = found
        if what == "drag":
            self._drag = (kind, data)
            self._target = None
            return
        if kind == "section":
            if what == "drop":
                if messagebox.askyesno("Remove the section", f"Remove “{self.notes.name_of(data)}”? Its lines go back to their own "
                                       "sections.", parent=self.win):
                    self.notes.remove_section(data["id"])
                self.refresh()
            else:
                self._type("name", data["id"])
            return
        key = data["key"]
        if what == "unnote":
            self.notes.note(key, "")
        elif what == "note":
            self._type("note", key)
            return
        elif what == "off":
            if key.startswith("own:"):
                self.notes.change_own(key, "")
            else:
                self.notes.edit(key, off=not data["off"])
        else:
            self._type("words", key)
            return
        self.refresh()

    # ------------------------------------------------------------ moving lines and sections
    def _places(self):
        """Where what's dragged can go: [(y of the blue line, section id, index)]."""
        kind = self._drag[0]
        places, n = [], 0
        for y, height, what, data in self._rows:
            if kind == "section":
                if what == "section":
                    places.append((y, data["id"], n))
                    n += 1
            elif what == "section":
                section, n = data, 0
                places.append((y + height, section["id"], 0))
            elif what == "line":
                n += 1
                bottom = y + height + (NOTE if data["note"] or self._typing == ("note", data["key"]) else 0)
                places.append((bottom, section["id"], n))
        if kind == "section":
            places.append((self._bottom, None, n))
        return places

    def _dragging(self, event):
        if self._drag is None:
            return
        y = self.canvas.canvasy(event.y)
        places = self._places()
        if not places:
            return
        self._target = place = min(places, key=lambda p: abs(p[0] - y))
        c = self.canvas
        c.delete("dragged")
        width = c.winfo_width()
        kind, data = self._drag
        words = self.notes.name_of(data).upper() if kind == "section" else data["words"].replace("\\", "").replace("**", "")
        c.create_rectangle(10, y - 11, min(width - 10, 60 + 7 * len(words)), y + 11, fill=self.colors["PANEL"],
                           outline="#4f8df7", tags="dragged")
        c.create_text(20, y, text="⋮⋮  " + words[:80], anchor="w", fill=self.colors["FG"], font=("Segoe UI", 9), tags="dragged")
        c.create_line(0, place[0], width, place[0], fill="#4f8df7", width=3, tags="dragged")
        if event.y < 10:
            c.yview_scroll(-1, "units")
        elif event.y > c.winfo_height() - 10:
            c.yview_scroll(1, "units")

    def _dropped(self, event):
        drag, place = self._drag, self._target
        self._drag = self._target = None
        if drag is None:
            return
        self.canvas.delete("dragged")
        if place is not None:
            kind, data = drag
            if kind == "section":
                ids = [one["id"] for one, _ in self._layout if one is not data]
                order = [one["id"] for _y, _h, what, one in self._rows if what == "section"]
                index = place[2]
                # (index among the shown sections, to the index among all of them, not counting the one that moves)
                after = order[index] if index < len(order) else None
                if after == data["id"]:
                    after = order[index + 1] if index + 1 < len(order) else None
                self.notes.move_section(data["id"], 0 if not index else ids.index(after) if after in ids else len(ids))
            else:
                sid, index = place[1], place[2]
                shown = [line["key"] for one, lines in self._layout if one["id"] == sid for line in lines]
                if data["key"] in shown and shown.index(data["key"]) < index:
                    index -= 1
                self.notes.move(data["key"], sid, index)
        self.refresh()

    # ------------------------------------------------------------ the buttons
    def _add_own(self):
        self._type("new_own")

    def _add_section(self):
        self._type("new_section")

    def _standard(self):
        self.notes.standard_order()
        self.refresh()

    def _clear(self):
        if self.notes.count() and not messagebox.askyesno("Clear the list", "Start a new list from how everything is now, without posting "
                                                          "this one?", parent=self.win):
            return
        self.notes.clear()
        self.refresh()

    def _keep_always(self):
        self.notes.saved["preview"] = bool(self.always.get())
        self.plugin.save()

    def _ready(self):
        """Keep what's typed; False if the ping isn't right yet."""
        self._keep_title()
        self._keep_once()
        for which, once in self.texts:
            self._keep_text(which, once)
        return not self._keep_ping()

    def _preview(self, then_post=False):
        """The post as Discord will show it (see patchnotespreview.py); Post in it sends."""
        if not self._ready():
            return
        if self._shown is not None and self._shown.win.winfo_exists():
            self._shown.win.destroy()
        self.posted.configure(text="Making the preview…")

        def done(layout, messages):
            if not self.posted.winfo_exists():
                return
            self.posted.configure(text="")
            from .patchnotespreview import Preview
            self._shown = Preview(self, layout, messages, self._send)
        self.notes.look(done)

    def _post(self):
        if not self._ready():
            return
        count = self.notes.count()
        if count and self.notes.where() and self.notes.saved["preview"]:
            self._preview()
            return
        if count and self.notes.where() and not messagebox.askyesno(
                "Post patch notes", f"Post “{self.notes.title()}” on Discord, with {count} line{'s' * (count != 1)}?\n\n{self.notes.ping_name()}",
                parent=self.win):
            return
        self._send()

    def _send(self):
        self.posted.configure(text="Posting…")

        def told(problem, count):
            if self.posted.winfo_exists():
                thread = not problem and self.notes.saved["last"].get("thread")
                self.posted.configure(text=problem or f"Posted on Discord{' as a new thread' if thread else ''}: "
                                                      f"{count} line{'s' * (count != 1)}")
                self._show_once()
                self.refresh()
        self.notes.post(told)

    # ------------------------------------------------------------ post later (220)
    def show_plan(self):
        """The planned post above the list, or nothing."""
        self.notes.told = self._plan_told
        shown = self.notes.plan_text()
        if shown == self._plan_shown or not self.plan_box.winfo_exists():
            return
        self._plan_shown = shown
        if shown is None:
            self.plan_box.pack_forget()
            return
        line, more, problem = shown
        color, edge = ("#3a2228", "#e05a5a") if problem else ("#2a3550", self.colors["ACCENT"])
        self.plan_box.configure(bg=color, highlightbackground=edge)
        self.plan_line.configure(text=line, bg=color, fg="#ff8a8a" if problem else self.colors["FG"])
        self.plan_more.configure(text=more, bg=color)
        self.plan_box.pack(fill="x", pady=(0, 10), before=self._below_head)

    def _plan_told(self, said, problem):
        if self.posted.winfo_exists():
            self.posted.configure(text=said)
            self.refresh()

    def _post_later(self):
        if not self._ready():
            return
        from .patchnoteslater import PlanWindow
        PlanWindow(self)

    def _drop_plan(self):
        plan = self.notes.plan()
        if plan and messagebox.askyesno("Post later", f"Don't post the patch notes planned for {self.notes.when_text(plan['at'])}?"
                                        + ("\n\nThe weekly plan stops too." if plan["weekly"] else ""), parent=self.win):
            self.notes.drop_plan()
            self.show_plan()

    def _open_posted(self):
        from .patchnotesposted import PostedWindow
        PostedWindow(self)

    def _keep_title(self):
        title = " ".join(self.title.get().split())[:200]
        if title and title != self.notes.saved["title"]:
            self.notes.saved["title"] = title
            self.plugin.save()
            self._show_once()

    def _keep_once(self):
        self.notes.set_once(self.once.get())

    def _show_once(self):
        """The title, intro and sign-off of the next post: the standard ones unless changed for this time."""
        if self.once.winfo_exists():
            self.once.delete(0, "end")
            self.once.insert(0, self.notes.title())
            for (which, once), box in self.texts.items():
                if once:
                    box.delete(0, "end")
                    box.insert(0, self.notes.words_of(which))

    # ------------------------------------------------------------ the intro and the sign-off (221)
    def _text_box(self, parent, which, once, width=36):
        box = entry(self.colors, parent, self.notes.words_of(which) if once else self.notes.saved[which], width)
        self.texts[which, once] = box
        box.bind("<FocusOut>", lambda e: self._keep_text(which, once), add="+")
        box.bind("<Return>", lambda e: self._keep_text(which, once), add="+")
        box.bind("<FocusIn>", lambda e: setattr(self, "_typing_in", box), add="+")
        self.plugin.api.field_menu(box, WORDS)
        return box

    def _keep_text(self, which, once):
        box = self.texts[which, once]
        if not box.winfo_exists():
            return
        before = self.notes.words_of(which)
        self.notes.set_text(which, box.get(), once)
        if not once and self.notes.words_of(which) != before or once and not self.notes.saved[which + "_once"]:
            self._show_once()           # (this time's shows the standard one again)

    def _words_menu(self):
        """{ } Words…: a word for the box typed in last (else the standard intro)."""
        box = self._typing_in if self._typing_in is not None and self._typing_in.winfo_exists() else self.texts["intro", False]
        menu = tk.Menu(self.win, tearoff=0)
        for name, about in WORDS:
            menu.add_command(label=f"{{{name}}}   {about}", command=lambda n=name: self._put_word(box, n))
        menu.tk_popup(self.words_button.winfo_rootx(), self.words_button.winfo_rooty() + self.words_button.winfo_height())

    def _put_word(self, box, name):
        box.insert("insert", "{%s}" % name)
        box.focus_set()
        for (which, once), one in self.texts.items():
            if one is box:
                self._keep_text(which, once)

    def _show_role(self):
        role = self.ping.value == "role"
        self.role.pack(side="right", padx=(0, 8), ipady=3) if role else self.role.pack_forget()
        self.ping_told.configure(text="The id of the role: only digits (Server Settings › Roles, right-click it › Copy Role ID)." if role else "")

    def _keep_ping(self):
        """Returns the problem, or ""."""
        self._show_role()
        if self.ping.value == "role" and not self.role.get().strip():
            return "Paste the id of the role first."            # (the hint under it says how)
        why = self.notes.set_ping(self.ping.value, self.role.get())
        if not why and self.ping.value == "role" and self.role.get() != self.notes.saved["role"]:
            self.role.delete(0, "end")
            self.role.insert(0, self.notes.saved["role"])
        self.ping_told.configure(text=why, foreground="#e0a030") if why else self.ping_told.configure(foreground="")
        return why

    def _show_picture(self):
        own = self.picture.value == "own"
        self.banner_button.pack(side="right", padx=(0, 8)) if own else self.banner_button.pack_forget()
        about = {"": "", "own": "Your own banner: 16:9 is best." if os.path.exists(self.notes.banner) else "Choose your picture first.",
                 "emotes": "When there are new emotes (else none).", "sound": "Of the newest sound in the list that has one (else none)."}
        self.picture_told.configure(text=about[self.picture.value])

    def _keep_picture(self):
        if self.picture.value == "own" and not os.path.exists(self.notes.banner):
            self._choose_banner()
        else:
            self.notes.set_picture(self.picture.value)
        self._show_picture()

    def _choose_banner(self):
        path = filedialog.askopenfilename(parent=self.win, title="A picture for the first card",
                                          filetypes=[("Pictures", "*.png *.jpg *.jpeg *.gif *.webp *.bmp"), ("All files", "*.*")])
        if not path:
            if not os.path.exists(self.notes.banner):
                self.picture.set_value(self.notes.saved["picture"] if self.notes.saved["picture"] != "own" else "")
            self._show_picture()
            return
        why = self.notes.set_banner(path)
        if why:
            messagebox.showinfo("Picture", why, parent=self.win)
        self.picture.set_value(self.notes.saved["picture"])
        self._show_picture()

    def _collect(self, key):
        self.notes.saved["collect"][key] = bool(self.collect[key].get())
        self.plugin.save()
        self.refresh()

    # ------------------------------------------------------------ its name and picture
    def _test(self):
        if not self.notes.where():
            self.told.configure(text="Give it a webhook first: Webhooks….")
            return
        self.told.configure(text="Sending…")
        self.notes.test(lambda problem: self.told.winfo_exists() and self.told.configure(text=problem))
