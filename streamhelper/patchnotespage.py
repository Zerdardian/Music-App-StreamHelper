"""The tab Settings › Patch notes: its own webhook, the title, what's collected, and the list that waits to be posted (see patchnotes.py)."""

import time
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from .patchnotes import HEADS, PARTS
from .textbox import entry

HALF = 290                      # pixels of text in a column
ROW, HEAD = 26, 24              # pixels of a line and of the name of a group, in the list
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
                          "Webhook URL. Keep it to yourself: it's kept encrypted on this PC.", 0, HALF)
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
        row = ttk.Frame(below)
        row.pack(fill="x", pady=(10, 0))
        self.post_button = ttk.Button(row, text="Post patch notes", style="Accent.TButton", takefocus=0, command=self._post)
        self.post_button.pack(side="left")
        ttk.Button(row, text="＋ A line of my own", takefocus=0, command=self._add_own).pack(side="left", padx=(8, 0))
        ttk.Button(row, text="Clear the list", takefocus=0, command=self._clear).pack(side="left", padx=(8, 0))
        self.posted = ttk.Label(row, style="Muted.TLabel")
        self.posted.pack(side="left", padx=10)
        ttk.Label(row, text="✎ other words  ·  ✕ leave it out", style="Muted.TLabel").pack(side="right")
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
        self.refresh(quiet=True)
        self._looking = self.win.after(LOOK, self._look)

    def refresh(self, quiet=False):
        notes = self.notes.saved
        rows = self.notes.shown()
        now = (rows, list(notes["own"]), notes["since"])
        if quiet and now == self._last:
            return
        self._last = now
        count = sum(not off for *_, off, _ in rows) + len(notes["own"])
        since = time.localtime(notes["since"]) if notes["since"] else None
        self.since.configure(text=(f"{count} change{'s' * (count != 1)}" if count else "Nothing yet") +
                             (f" since {since.tm_mday} {time.strftime('%b', since)}" if since else ""))
        last = notes["last"]
        if last and not self.posted.cget("text").startswith(("Posting", "Posted")):
            day = time.localtime(last["at"])
            self.posted.configure(text=f"Last posted {day.tm_mday} {time.strftime('%b', day)}: {last['count']} line{'s' * (last['count'] != 1)}")
        self._draw(rows)

    def _draw(self, rows=None):
        c, colors = self.canvas, self.colors
        if rows is None:
            rows = self._last[0] if self._last else []
        c.delete("all")
        width = c.winfo_width()
        if width <= 10:
            return
        own = self.notes.saved["own"]
        self._rows, y = [], 0
        for group in (*PARTS, "own"):
            items = [(key, sign, words, off, mine) for g, key, sign, words, off, mine in rows if g == group] if group != "own" else \
                [(f"own:{n}", "own", text, False, False) for n, text in enumerate(own)]
            if not items:
                continue
            c.create_text(12, y + HEAD // 2 + 2, text=HEADS[group].split(" ", 1)[1].upper(), anchor="w", fill=colors["MUTED"],
                          font=("Segoe UI Semibold", 8))
            y += HEAD
            for key, sign, words, off, mine in items:
                mark, color = SIGNS[sign]
                text = words.replace("\\", "").replace("**", "")
                fg = colors["MUTED"] if off else colors["FG"]
                c.create_line(0, y, width, y, fill=colors["TRACK_BG"])
                c.create_text(14, y + ROW // 2, text=mark, anchor="w", fill=colors["MUTED"] if off else color or colors["FG"],
                              font=("Segoe UI Semibold", 10))
                most = max(10, (width - 110) // 7)
                item = c.create_text(36, y + ROW // 2, text=text if len(text) <= most else text[:most - 1] + "…", anchor="w", fill=fg,
                                     font=("Segoe UI", 9, "overstrike") if off else ("Segoe UI", 9))
                if mine:
                    c.create_text(width - 62, y + ROW // 2, text="your words", anchor="e", fill=colors["MUTED"], font=("Segoe UI", 8))
                c.create_text(width - 40, y + ROW // 2, text="✎", anchor="center", fill=colors["MUTED"], font=("Segoe UI", 10), tags=("edit", key))
                c.create_text(width - 16, y + ROW // 2, text="↺" if off else "✕", anchor="center", fill=colors["MUTED"], font=("Segoe UI", 10),
                              tags=("off", key))
                self._rows.append((y, key, off, words))
                y += ROW
        if not self._rows:
            c.create_text(width // 2, 40, text="Nothing has changed since you last posted.\nNew, removed and changed sounds, commands and "
                          "rewards come here by themselves.", justify="center", fill=colors["MUTED"], font=("Segoe UI", 9))
        c.configure(scrollregion=(0, 0, width, max(c.winfo_height(), y)))

    def _at(self, event):
        """(what was clicked: "edit", "off" or "", the row) or None."""
        x, y = event.x, self.canvas.canvasy(event.y)
        row = next((row for row in self._rows if row[0] <= y < row[0] + ROW), None)
        if row is None:
            return None
        width = self.canvas.winfo_width()
        return ("edit" if width - 52 <= x < width - 28 else "off" if x >= width - 28 else ""), row

    def _hover(self, event):
        found = self._at(event)
        self.canvas.configure(cursor="hand2" if found and found[0] else "")

    def _click(self, event):
        found = self._at(event)
        if not found or not found[0]:
            return
        what, (_y, key, off, words) = found
        if key.startswith("own:"):
            index = int(key[4:])
            if what == "off":
                self.notes.change_own(index, "")
            else:
                text = simpledialog.askstring("Your line", "Your own line (empty: remove it):", initialvalue=words, parent=self.win)
                if text is not None:
                    self.notes.change_own(index, text)
        elif what == "off":
            self.notes.edit(key, off=not off)
        else:
            plain = words.replace("\\", "").replace("**", "")
            text = simpledialog.askstring("Other words", "The words of this line (empty: as it was made):", initialvalue=plain, parent=self.win)
            if text is not None:
                self.notes.edit(key, text=text)
        self.refresh()

    # ------------------------------------------------------------ the buttons
    def _add_own(self):
        text = simpledialog.askstring("A line of your own", "Such as a thank-you, or what's coming next:", parent=self.win)
        if text:
            self.notes.add_own(text)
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
                self.posted.configure(text=problem or f"Posted on Discord: {count} line{'s' * (count != 1)}")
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
