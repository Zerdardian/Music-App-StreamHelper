"""The tab Settings › Patch notes: its own webhook, the title, what's collected, and the list that waits to be posted (see patchnotes.py)."""

import time
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from .textbox import entry

HALF = 290                      # pixels of text in a column
ROW, HEAD, NOTE = 26, 24, 22    # pixels of a line, of the name of a section and of a note, in the list
LOOK = 2000                     # ms: while it's shown, how often it looks for changes made elsewhere
SIGNS = {"+": ("＋", "#3ecf6e"), "-": ("－", "#e05a5a"), "~": ("✎", "#e0b040"), "own": ("•", None)}
COLLECT = (("sounds", "Sound effects"), ("commands", "Chat commands"), ("rewards", "Rewards and Power-ups"))


class PatchNotesPage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.win, self.colors = pages, pages.plugin, pages.win, pages.colors
        self.notes, c = self.plugin.patch_notes, pages.colors
        self._rows = []                 # what's in the list: (y, row)
        self._looking = None
        self._last = None               # what the list showed the last time
        self._layout = []               # [(section, [line])] shown
        self._drag = self._target = None        # what's being dragged ("line" or "section", it), and where it would go
        self._typing = self._entry = None       # the key of the line whose note is being typed, and its box
        self._bottom = 0
        self.chosen = ""                # a picture file chosen, not yet on the webhook
        self._face = None               # (the PhotoImage shown)
        for column in (0, 1):
            page.columnconfigure(column, weight=1, uniform="half")
        page.rowconfigure(1, weight=1)
        left, right = ttk.Frame(page), ttk.Frame(page)
        for column, half in enumerate((left, right)):
            half.grid(row=0, column=column, sticky="new", padx=(0, 26) if not column else 0)

        pages._head(left, "ITS OWN WEBHOOK", 0)
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(0, 4))
        ttk.Label(row, text="Webhook").pack(side="left")
        self.link = entry(c, row, self.notes.link, 22)
        self.link.configure(show="•")
        self.link.pack(side="right", ipady=3)
        self.link.bind("<FocusOut>", lambda e: self._keep_link())
        self.link.bind("<Return>", lambda e: self._keep_link())
        pages._note(left, "For the channel you want them in, such as #patch-notes: a channel's settings › Integrations › Webhooks › Copy "
                          "Webhook URL. Keep it to yourself: it's kept encrypted on this PC. In a forum channel each post becomes a thread of its "
                          "own, named after the title.", 0, HALF)
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(8, 0))
        ttk.Button(row, text="Send a test", takefocus=0, command=self._test).pack(side="left")
        self.told = ttk.Label(row, style="Muted.TLabel", wraplength=HALF - 100, justify="left")
        self.told.pack(side="left", padx=10)

        pages._head(left, "ITS NAME AND PICTURE")
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(0, 6))
        self.face = tk.Label(row, bg="#9b7fe0", width=6, height=3)
        self.face.pack(side="left")
        side = ttk.Frame(row)
        side.pack(side="left", fill="x", expand=True, padx=(12, 0))
        ttk.Button(side, text="Choose a picture…", takefocus=0, command=self._choose).pack(anchor="w")
        line = ttk.Frame(side)
        line.pack(fill="x", pady=(6, 0))
        ttk.Label(line, text="Name").pack(side="left")
        self.name = entry(c, line, self.notes.saved.get("name", ""), 18)
        self.name.pack(side="right", ipady=3)
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(2, 0))
        ttk.Button(row, text="Put them on the webhook", takefocus=0, command=self._put_look).pack(side="left")
        ttk.Button(left, text="Same as the live message", takefocus=0, command=self._same_look).pack(anchor="w", pady=(6, 0))
        self.look_told = ttk.Label(left, style="Muted.TLabel", wraplength=HALF, justify="left")
        self.look_told.pack(anchor="w", pady=(4, 0))
        pages._note(left, "Discord shows them with every post of this webhook. “Same as the live message” uses those of Settings › Discord.",
                    2, HALF)
        self._show_face()

        pages._head(right, "THE MESSAGE", 0)
        row = ttk.Frame(right)
        row.pack(fill="x", pady=(0, 4))
        ttk.Label(row, text="Title").pack(side="left")
        self.title = entry(c, row, self.notes.saved["title"], 24)
        self.title.pack(side="right", ipady=3)
        self.title.bind("<FocusOut>", lambda e: self._keep_title())
        self.title.bind("<Return>", lambda e: self._keep_title())
        pages._note(right, "{date} is the day it's posted, {channel} your channel's name.", 0, HALF)
        ttk.Label(right, text="Collect").pack(anchor="w", pady=(10, 4))
        self.collect = {}
        for key, text in COLLECT:
            var = self.collect[key] = tk.BooleanVar(self.win, self.notes.saved["collect"].get(key, True))
            ttk.Checkbutton(right, text=text, variable=var, takefocus=0, command=lambda k=key: self._collect(k)).pack(anchor="w", pady=(0, 3))
        pages._note(right, "New, removed and renamed ones; also a sound's command, a command's text, a price, and on or off.", 2, HALF)

        below = ttk.Frame(page)
        below.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(16, 0))
        head = ttk.Frame(below)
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
        self.post_button = ttk.Button(row, text="Post patch notes", style="Accent.TButton", takefocus=0, command=self._post)
        self.post_button.pack(side="left")
        for text, command in (("＋ A line of my own", self._add_own), ("＋ A section", self._add_section),
                              ("Back to the standard order", self._standard), ("Clear the list", self._clear)):
            ttk.Button(row, text=text, takefocus=0, command=command).pack(side="left", padx=(8, 0))
        self.posted = ttk.Label(below, style="Muted.TLabel")
        self.posted.pack(anchor="w", pady=(6, 0))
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
        most = max(10, (width - 150) // 7)
        cut = lambda text, n=most: text if len(text) <= n else text[:n - 1] + "…"
        right = lambda x, y, text, tag, key, size=10: c.create_text(x, y, text=text, anchor="center", fill=colors["MUTED"],
                                                                     font=("Segoe UI", size), tags=(tag, key))
        anything = any(lines for _, lines in self._layout)
        for section, lines in self._layout:
            mine = bool(section.get("mine"))
            if not lines and not (mine and anything):
                continue
            middle = y + HEAD // 2 + 2
            c.create_rectangle(0, y, width, y + HEAD, fill=colors["PANEL"], outline="")
            c.create_text(8, middle, text="⋮⋮", anchor="w", fill=colors["MUTED"], font=("Segoe UI", 8))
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
            if not lines:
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
                c.create_text(44, middle, text=cut(text), anchor="w", fill=fg,
                              font=("Segoe UI", 9, "overstrike") if off else ("Segoe UI", 9))
                if not line["note"] and self._typing != key:
                    right(width - 76, middle, "＋ Note", "note", key, 8)
                if line["mine"] or line["sign"] == "own":
                    c.create_text(width - 104, middle, text="your words" if line["mine"] else "your own", anchor="e",
                                  fill=colors["MUTED"], font=("Segoe UI", 8))
                right(width - 40, middle, "✎", "edit", key)
                right(width - 16, middle, "↺" if off else "✕", "off", key)
                self._rows.append((y, ROW, "line", line))
                y += ROW
                if line["note"] or self._typing == key:
                    middle = y + NOTE // 2
                    c.create_text(48, middle, text="↳", anchor="w", fill=colors["MUTED"], font=("Segoe UI", 9))
                    if self._typing == key:
                        self._entry = box = entry(self.colors, c, line["note"], 40)
                        box.bind("<Return>", lambda e, k=key: self._noted(k))
                        box.bind("<Escape>", lambda e: self._noted(None))
                        box.bind("<FocusOut>", lambda e, k=key: self._noted(k))
                        c.create_window(64, middle, window=box, anchor="w", width=width - 64 - 60, height=NOTE - 2)
                        box.focus_set()
                    else:
                        c.create_text(64, middle, text=cut(line["note"], most - 4), anchor="w", fill=colors["MUTED"],
                                      font=("Segoe UI", 9, "italic"))
                        right(width - 40, middle, "✎", "note", key)
                        right(width - 16, middle, "✕", "unnote", key)
                    self._rows.append((y, NOTE, "note", line))
                    y += NOTE
        if not anything:
            c.create_text(width // 2, y + 40, text="Nothing has changed since you last posted.\nNew, removed and changed sounds, commands and "
                          "rewards come here by themselves.", justify="center", fill=colors["MUTED"], font=("Segoe UI", 9))
            y += 80
        self._bottom = y
        c.configure(scrollregion=(0, 0, width, max(c.winfo_height(), y)))

    def _at(self, event):
        """(what's under the mouse: "drag", "edit", "off", "note", "unnote", "rename", "drop" or "", the row) or None."""
        x, y = event.x, self.canvas.canvasy(event.y)
        row = next((row for row in self._rows if row[0] <= y < row[0] + row[1]), None)
        if row is None:
            return None
        width, kind = self.canvas.winfo_width(), row[2]
        if kind == "empty":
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
            else:
                mine = data.get("mine")
                text = simpledialog.askstring("The section's name", "Its name, with an emoji if you like" +
                                              ("" if mine else " (empty: as it was)") + ":", initialvalue=self.notes.name_of(data),
                                              parent=self.win)
                if text is not None:
                    self.notes.rename_section(data["id"], text)
            self.refresh()
            return
        key = data["key"]
        if what in ("note", "unnote"):
            if what == "unnote":
                self.notes.note(key, "")
                self.refresh()
            else:
                self._typing = key
                self._draw()
            return
        if key.startswith("own:"):
            if what == "off":
                self.notes.change_own(key, "")
            else:
                text = simpledialog.askstring("Your line", "Your own line (empty: remove it):", initialvalue=data["words"], parent=self.win)
                if text is not None:
                    self.notes.change_own(key, text)
        elif what == "off":
            self.notes.edit(key, off=not data["off"])
        else:
            plain = data["words"].replace("\\", "").replace("**", "")
            text = simpledialog.askstring("Other words", "The words of this line (empty: as it was made):", initialvalue=plain, parent=self.win)
            if text is not None:
                self.notes.edit(key, text=text)
        self.refresh()

    def _noted(self, key):
        """The note being typed is done (key None: not kept)."""
        if self._typing is None:
            return
        typing, box = self._typing, self._entry
        self._typing = None
        if key is not None and box is not None and box.winfo_exists():
            self.notes.note(typing, box.get())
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
                bottom = y + height + (NOTE if data["note"] or self._typing == data["key"] else 0)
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
        text = simpledialog.askstring("A line of your own", "Such as a thank-you, or what's coming next:", parent=self.win)
        if text:
            self.notes.add_own(text)
            self.refresh()

    def _add_section(self):
        text = simpledialog.askstring("A section of your own", "Its name, with an emoji if you like (such as 🆕 New this week). "
                                      "Then drag lines into it.", parent=self.win)
        if text and self.notes.add_section(text):
            self.refresh()

    def _standard(self):
        self.notes.standard_order()
        self.refresh()

    def _clear(self):
        if self.notes.count() and not messagebox.askyesno("Clear the list", "Start a new list from how everything is now, without posting "
                                                          "this one?", parent=self.win):
            return
        self.notes.clear()
        self.refresh()

    def _post(self):
        self._keep_link()
        self._keep_title()
        self.posted.configure(text="Posting…")

        def told(problem, count):
            if self.posted.winfo_exists():
                thread = not problem and self.notes.saved["last"].get("thread")
                self.posted.configure(text=problem or f"Posted on Discord{' as a new thread' if thread else ''}: "
                                                      f"{count} line{'s' * (count != 1)}")
                self.refresh()
        self.notes.post(told)

    def _keep_link(self):
        why = self.notes.set_link(self.link.get())
        self.told.configure(text=why or ("Kept, encrypted on this PC." if self.notes.link else ""))

    def _keep_title(self):
        title = " ".join(self.title.get().split())[:200]
        if title and title != self.notes.saved["title"]:
            self.notes.saved["title"] = title
            self.plugin.save()

    def _collect(self, key):
        self.notes.saved["collect"][key] = bool(self.collect[key].get())
        self.plugin.save()
        self.refresh()

    # ------------------------------------------------------------ its name and picture
    def _show_face(self):
        path = self.chosen or self.notes.picture
        picture = None
        if path:
            try:
                from PIL import Image, ImageDraw, ImageOps, ImageTk
                with Image.open(path) as image:
                    image = ImageOps.fit(ImageOps.exif_transpose(image).convert("RGBA"), (168, 168), Image.LANCZOS)
                mask = Image.new("L", image.size, 0)
                ImageDraw.Draw(mask).ellipse((0, 0, *image.size), fill=255)
                back = Image.new("RGBA", image.size, (0, 0, 0, 0))
                back.paste(image, mask=mask)
                picture = self._face = ImageTk.PhotoImage(back.resize((56, 56), Image.LANCZOS), master=self.win)
            except Exception:
                picture = None
        if picture is not None:
            self.face.configure(image=picture, width=56, height=56, bg=self.colors["BG"])
        else:
            self.face.configure(image="", width=6, height=3, bg="#9b7fe0")

    def _choose(self):
        path = filedialog.askopenfilename(parent=self.win, title="A picture for the webhook",
                                          filetypes=[("Pictures", "*.png *.jpg *.jpeg *.gif *.webp *.bmp"), ("All files", "*.*")])
        if path:
            self.chosen = path
            self._show_face()
            self.look_told.configure(text="Not on the webhook yet.")

    def _looked(self, problem, done):
        if not self.look_told.winfo_exists():
            return
        self.look_told.configure(text=problem or done)
        if not problem:
            self.chosen = ""
            self.name.delete(0, "end")
            self.name.insert(0, self.notes.saved.get("name", ""))
        self._show_face()

    def _put_look(self):
        self._keep_link()
        self.look_told.configure(text="Sending…")
        self.notes.set_look(self.name.get(), self.chosen, lambda problem: self._looked(problem, "Done: Discord shows them with the next post."))

    def _same_look(self):
        self._keep_link()
        self.look_told.configure(text="Sending…")
        self.notes.same_look(lambda problem: self._looked(problem, "Done: the same name and picture as the live message."))

    def _test(self):
        self._keep_link()
        if not self.notes.link:
            self.told.configure(text="Paste the link first.")
            return
        self.told.configure(text="Sending…")
        self.notes.test(lambda problem: self.told.winfo_exists() and self.told.configure(text=problem))
