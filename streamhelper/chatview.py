"""The list of messages itself, for the tool Chat and its block (chattool.py), and the pictures in it."""

import io
import time
import tkinter as tk
import urllib.request
from tkinter import font as tkfont
from tkinter import ttk

from PIL import Image, ImageChops, ImageDraw, ImageSequence, ImageTk

from .chatlog import GOLD, readable
from .events import COLORS as EVENT_COLORS
from .moderation import SECONDS, links

ROWS = 200                      # shown at once
TIMEOUTS = (10, 60, 300, 600, 3600, 86400)
TICK, LOOK = 60, 600            # ms: between two steps of what moves, and between looking which ones are seen
MOST_PICTURES, MOST_FRAMES, BIGGEST = 600, 80, 4_000_000
RED = "#ff6b6b"
SIZES = {"small": ("Small", 9), "normal": ("Normal", 10), "large": ("Large", 12), "huge": ("Very large", 15)}


def download(link):
    """[(a picture, how many ms it's shown)]"""
    with urllib.request.urlopen(urllib.request.Request(link, headers={"User-Agent": "music-player"}), timeout=15) as answer:
        data = answer.read(BIGGEST + 1)
    if len(data) > BIGGEST:
        raise ValueError("too big")
    found, image = [], Image.open(io.BytesIO(data))
    for frame in ImageSequence.Iterator(image):
        found.append((frame.convert("RGBA"), max(20, int(frame.info.get("duration") or 100))))
        if len(found) >= MOST_FRAMES:
            break
    return found


class Pictures:
    """Badges and emotes, by their link. They're only kept while the player is open."""

    def __init__(self, api):
        self.api = api
        self._frames, self._photos, self._waiting, self._failed = {}, {}, {}, {}
        self._running = False
        self.seen = {}                  # a view -> the names of the pictures that move and are seen there

    def get(self, link, high, then, round=False):
        """A picture for tk, this high (round: cut out as a circle), or None: then it's looked up, and then() is called once it's there."""
        photo = self._photos.get((link, high, round))
        if photo is not None:
            return photo[0]
        if link in self._frames:
            frames = [(self._fit(frame, high, round), ms) for frame, ms in self._frames[link]]
            photo = ImageTk.PhotoImage(frames[0][0])
            self._photos[link, high, round] = photo, frames, sum(ms for _, ms in frames)
            return photo
        if time.monotonic() - self._failed.get(link, -1e9) < 60:
            return None
        if link not in self._waiting:
            self._waiting[link] = []

            def done(frames, error):
                waiting = self._waiting.pop(link, [])
                if error is not None or not frames:
                    self._failed[link] = time.monotonic()
                    return
                self._frames[link] = frames
                for call in waiting:
                    call()
            self.api.run_in_background(lambda: download(link), done)
        self._waiting[link].append(then)
        return None

    @staticmethod
    def _fit(frame, high, circle=False):
        frame = frame.resize((max(1, round(frame.width * high / frame.height)), high), Image.LANCZOS)
        if circle:
            cut = Image.new("L", (frame.width * 4, high * 4))
            ImageDraw.Draw(cut).ellipse((0, 0, frame.width * 4 - 1, high * 4 - 1), fill=255)
            frame.putalpha(ImageChops.multiply(frame.getchannel("A"), cut.resize(frame.size, Image.LANCZOS)))
        return frame

    def tidy(self, used):
        """Forget the pictures that aren't in any list any more, if there are too many. used: their names."""
        if len(self._photos) > MOST_PICTURES:
            self._photos = {key: one for key, one in self._photos.items() if str(one[0]) in used}
            links_ = {link for link, _, _ in self._photos}
            self._frames = {link: frames for link, frames in self._frames.items() if link in links_}

    def look(self, view, names):
        """These are seen in this view now."""
        self.seen[view] = names
        if names and not self._running:
            self._running = True
            self._step({})

    def _step(self, now):
        names = set().union(*self.seen.values())
        if not names:
            self._running = False
            return
        at = int(time.monotonic() * 1000)
        for photo, frames, whole in list(self._photos.values()):
            name = str(photo)
            if len(frames) > 1 and name in names:
                left, n = at % whole, 0
                while left >= frames[n][1]:
                    left -= frames[n][1]
                    n += 1
                if now.get(name) != n:
                    now[name] = n
                    photo.paste(frames[n][0])
        self.api.after(TICK, lambda: self._step(now))

    def moving(self):
        """The names of those that can move."""
        return {str(photo) for photo, frames, _ in self._photos.values() if len(frames) > 1}


def blend(a, b, much):
    """much (0 to 1) of the colour b in a."""
    one, two = ([int(color[n:n + 2], 16) for n in (1, 3, 5)] for color in (a, b))
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * much) for x, y in zip(one, two))


class ChatView:
    """Shows the rows of the ChatLog. tool: the ChatTool, for its buttons; without it, there are none."""

    def __init__(self, plugin, parent, bg, tool=None):
        self.plugin, self.log, self.api, self.tool, self._bg = plugin, plugin.chat_log, plugin.api, tool, bg
        self.pictures = plugin.pictures
        self.rows = {}                  # number -> row
        self._under = None              # the row that the mouse is on, with buttons
        self._stuck = True              # does it follow the newest?
        self._missed = 0
        self.frame = tk.Frame(parent, bg=bg())
        self.bar = ttk.Scrollbar(self.frame, orient="vertical", command=self._dragged)
        self.text = tk.Text(self.frame, wrap="word", bg=bg(), relief="flat", borderwidth=0, highlightthickness=0, padx=0, pady=2, cursor="arrow", takefocus=0,
                            width=10, height=5, spacing1=3, spacing3=3, state="disabled", yscrollcommand=self.bar.set)
        self.bar.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)
        self.newest = ttk.Button(self.frame, takefocus=0, style="Accent.TButton", command=self.to_newest)
        self.buttons = tk.Frame(self.frame, bg=bg())
        self.text.bind("<Motion>", self._moved)
        for widget in (self.text, self.buttons):
            widget.bind("<Leave>", lambda e: self.frame.after(30, self._left))
        self.text.bind("<ButtonRelease-1>", self._clicked)
        self.text.bind("<MouseWheel>", self._wheel)
        self.text.bind("<Configure>", lambda e: self._sized())
        self.frame.bind("<Destroy>", lambda e: e.widget is self.frame and self.close())
        self.log.shows.append(self)
        self.refresh()
        self._look()

    def close(self):
        if self in self.log.shows:
            self.log.shows.remove(self)
        self.pictures.seen.pop(self, None)

    # ------------------------------------------------------------ how it looks
    def _dress(self):
        c, text, size, bg = self.api.colors(), self.text, SIZES[self.log.rule("tool_size")][1], self._bg()
        self.dark, self.colors, family = sum(int(bg[n:n + 2], 16) for n in (1, 3, 5)) < 384, c, "Segoe UI"
        font = tkfont.Font(font=(family, size))
        self.high = round(font.metrics("linespace") * 1.15)
        indent = font.measure("▎") + (tkfont.Font(font=(family, size - 1)).measure("00:00  ") if self.log.rule("time") else 0)
        text.configure(font=(family, size), fg=c["FG"], bg=bg, selectbackground=c["TRACK_BG"], selectforeground=c["FG"])
        for tag, how in {"line": {"lmargin2": indent}, "muted": {"foreground": c["MUTED"], "font": (family, size - 1)}, "none": {"foreground": bg},
                         "bold": {"font": (family, size, "bold")}, "over": {"foreground": c["MUTED"], "font": (family, size, "overstrike")},
                         "word": {"foreground": c["ACCENT"]}, "event": {"background": blend(bg, c["FG"], .06)},
                         "mine": {"background": blend(bg, GOLD, .13)}, "at": {"background": blend(bg, GOLD, .4), "font": (family, size, "bold")},
                         "hover": {"background": blend(bg, c["FG"], .09)}}.items():
            text.tag_configure(tag, **how)

    def _sized(self):
        self.text.tag_configure("line", tabs=(max(100, self.text.winfo_width() - 14), "right"))
        if self._stuck:
            self.text.yview_moveto(1)

    def shown(self, row):
        """Is it in this list, with what the user ticked?"""
        rule = self.log.rule
        if row["event"]:
            return rule("events")
        if row["gone"] and row["gone"] not in ("allowed", "not allowed") and not rule("gone"):
            return False
        return rule("bot") or not (row["ours"] or row["text"].startswith("!"))

    def refresh(self):
        self._dress()
        self._hide_buttons(False)
        at = None if self._stuck else self.text.yview()[0]
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        for n in self.rows:
            self.text.tag_delete(f"r{n}")
        self.rows.clear()
        for row in [row for row in self.log.rows if self.shown(row)][-ROWS:]:
            self._put(row, "end-1c")
        self.text.configure(state="disabled")
        self._sized()
        if at is None:
            self.to_newest()
        else:
            self.text.yview_moveto(at)

    # ------------------------------------------------------------ one row
    def _insert(self, text, *tags):
        self.text.insert("put", text, tags)

    def _picture(self, link, high, row, name=""):
        """Its picture; while that isn't here yet, its name."""
        photo = self.pictures.get(link, high, lambda: self._came(row["n"]))
        if photo is not None:
            self.text.image_create("put", image=photo, align="center", padx=1)
        elif name:
            self._insert(name)
        return photo is not None

    def _came(self, n):
        if self.frame.winfo_exists() and n in self.rows:
            self.changed(self.rows[n])

    def _put(self, row, at):
        text, rule, c, n = self.text, self.log.rule, self.colors, row["n"]
        text.mark_set("from", at)
        text.mark_gravity("from", "left")
        text.mark_set("put", at)
        text.mark_gravity("put", "right")
        event, mine, asked = row["event"], self.log.is_mine(row), row["ask"] is not None or row["gone"] in ("allowed", "not allowed")
        stripe = EVENT_COLORS[event] if event else GOLD if mine or row["ask"] else RED if row["gone"] and not asked else row["mark"]
        if stripe:
            text.tag_configure("s" + stripe, foreground=stripe)
        self._insert("▎", "s" + stripe if stripe else "none")
        if rule("time"):
            self._insert(time.strftime("%H:%M", time.localtime(row["at"])) + "  ", "muted")
        if row["from"]:
            self._insert(f"{row['from']} · ", "muted")
        for one in row["badges"] if not event and rule("tool_badges") else ():
            link = self.log.badge(row, one)
            if link and self._picture(link, round(self.high * .82), row):
                self._insert(" ")
        name = readable(row["color"], self.dark) if not event else c["FG"]
        text.tag_configure("c" + name, foreground=name)
        self._insert(row["user"], "c" + name, "bold", "name")
        if self.plugin.viewers.note(row["user_id"]):
            self._insert(" ✎", "muted", "name")
        if event:
            self._insert(" " + row["text"])
        elif asked:
            self._insert(" wants this " + ("large on stream" if row.get("large") else "highlighted") + f": “{row['text']}”  ")
            if row["ask"] is None:
                self._insert(row["gone"], "muted")
            elif self.tool is not None:
                for label, yes in (("Allow", True), ("No", False)):
                    button = ttk.Button(text, text=label, takefocus=0, cursor="hand2", style="Row.TButton", command=lambda yes=yes: self.log.answer(row, yes))
                    text.window_create("put", window=button, padx=3)
        else:
            self._insert(": ")
            if row.get("reply"):                # (the message it answers, short)
                said = row["reply"]["text"]
                self._insert(f"↪ {row['reply']['user']}: {said[:60] + '…' if len(said) > 60 else said}  ", "muted")
            self._said(row)
        if row["first"] and not row["gone"] and not asked:
            self._insert("\tfirst message" + (", not on stream" if rule("no_first") and not row["allowed"] else ""), "muted")
        self._insert("\n")
        for tag in ("line", f"r{n}", *(("event",) if event else ("mine",) if mine or row["ask"] else ())):
            text.tag_add(tag, "from", "put")
        for tag in ("event", "mine"):
            text.tag_lower(tag)
        self.rows[n] = row

    def _said(self, row):
        if row["gone"]:
            self._insert(row["text"], "over")
            self._insert("  " + (row["gone"] if row["gone"] in ("deleted", "timeout", "chat cleared") else f"deleted: {row['gone']}"), "muted")
            return
        parts, only = self.log.emotes.parts(row["pieces"])
        big = only and self.log.rule("large")
        if big:
            parts = self.log.emotes.parts(row["pieces"], large=True)[0]
        mine = self.log.mine if self.log.is_mine(row) else None
        for part in parts:
            if "e" in part:
                self._picture(part["e"], self.high * (2 if big else 1), row, part["n"])
                continue
            at = 0
            for found in mine.finditer(part["t"]) if mine is not None else ():
                self._words(part["t"][at:found.start()])
                self._insert(found[0], "at")
                at = found.end()
            self._words(part["t"][at:])

    def _words(self, text):
        for n, word in enumerate(text.split(" ")):
            if n:
                self._insert(" ")
            self._insert(word, *(("word",) if "." in word and links(word) else ()))

    # ------------------------------------------------------------ what happens
    def added(self, row):
        if not self.frame.winfo_exists() or not self.shown(row):
            return
        text = self.text
        text.configure(state="normal")
        self._put(row, "end-1c")
        while len(self.rows) > ROWS:
            self._take_out(next(iter(self.rows)))
        text.configure(state="disabled")
        self._follow()
        if not self._stuck:
            self._missed += 1
            self._show_newest()

    def _follow(self):
        """(Not while the mouse is on a message: its buttons would be for another one.)"""
        if self._stuck and self._under is None:
            self.text.yview_moveto(1)

    def _take_out(self, n):
        where = self.text.tag_ranges(f"r{n}")
        if where:
            self.text.delete(where[0], where[-1])
        self.text.tag_delete(f"r{n}")
        self.rows.pop(n, None)

    def changed(self, row):
        n, text = row["n"], self.text
        if not self.frame.winfo_exists() or n not in self.rows:
            return
        if self._under is row:
            self._hide_buttons()
        text.configure(state="normal")
        where = text.tag_ranges(f"r{n}")
        at = text.index(where[0])
        text.delete(where[0], where[-1])
        if self.shown(row):
            self._put(row, at)
        else:
            self._take_out(n)
        text.configure(state="disabled")
        self._follow()

    def one_changed(self):
        if self.tool is not None:
            self.tool.one_changed()

    # ------------------------------------------------------------ going up and down
    def _user_moved(self):
        self._stuck = self.text.yview()[1] > .9995
        if self._stuck:
            self._missed = 0
        self._hide_buttons()
        self._show_newest()

    def _dragged(self, *what):
        self.text.yview(*what)
        self._user_moved()

    def _wheel(self, event):
        self.text.yview_scroll(int(-event.delta / 120 * 48), "pixels")
        self._user_moved()
        return "break"

    def _show_newest(self):
        if self._stuck:
            self.newest.place_forget()
        else:
            self.newest.configure(text=f"↓  {self._missed} new" if self._missed else "↓  Newest")
            self.newest.place(relx=.5, rely=1, y=-8, anchor="s")
            self.newest.lift()

    def to_newest(self):
        self._stuck, self._missed = True, 0
        self.text.yview_moveto(1)
        self._show_newest()

    # ------------------------------------------------------------ the mouse
    def _row_at(self, x, y):
        line = self.text.dlineinfo(f"@{x},{y}")
        if line is None or not line[1] <= y <= line[1] + line[3]:
            return None
        return next((self.rows.get(int(tag[1:])) for tag in self.text.tag_names(f"@{x},{y}") if tag[0] == "r" and tag[1:].isdigit()), None)

    def _on_name(self, x, y):
        """(Not in what's right of the text.)"""
        box = self.text.bbox(f"@{x},{y}")
        return box is not None and box[0] <= x <= box[0] + box[2] and "name" in self.text.tag_names(f"@{x},{y}")

    def _moved(self, event):
        self.text.configure(cursor="hand2" if self._on_name(event.x, event.y) else "arrow")
        if self.tool is not None:
            row = self._row_at(event.x, event.y)
            if row is not self._under:
                self._hide_buttons(False)
                if row is not None:
                    self._show_buttons(row)

    def _left(self):
        if not self.frame.winfo_exists() or self._under is None:
            return
        x, y = self.frame.winfo_pointerxy()
        x, y = x - self.frame.winfo_rootx(), y - self.frame.winfo_rooty()
        if not (0 <= x < self.frame.winfo_width() and 0 <= y < self.frame.winfo_height()) or self._row_at(x, y) is None:
            self._hide_buttons()

    def _hide_buttons(self, follow=True):
        if self._under is not None:
            self.text.tag_remove("hover", "1.0", "end")
            self._under = None
            self.buttons.place_forget()
            if follow:
                self._follow()

    def _show_buttons(self, row):
        does = self.tool.does(row)
        if not does:
            return
        self._under = row
        where = self.text.tag_ranges(f"r{row['n']}")
        self.text.tag_add("hover", where[0], where[-1])
        self.text.tag_raise("hover")
        for child in self.buttons.winfo_children():
            child.destroy()
        self.buttons.configure(bg=self.text.tag_cget("hover", "background"))
        for label, does_it in does:
            button = ttk.Button(self.buttons, text=label, takefocus=0, cursor="hand2", style="Row.TButton")
            button.configure(command=lambda button=button, does_it=does_it: does_it(button))
            button.pack(side="left", padx=(4, 0))
        self.buttons.update_idletasks()
        line = self.text.dlineinfo(where[0]) or (0, 0, 0, 20)
        self.buttons.place(x=self.text.winfo_width() - 6, y=max(0, line[1] + (line[3] - self.buttons.winfo_reqheight()) // 2), anchor="ne")
        self.buttons.lift()

    def _clicked(self, event):
        if self._on_name(event.x, event.y) and not self.text.tag_ranges("sel"):
            row = self._row_at(event.x, event.y)
            if row is not None:
                self.plugin.show_viewer(row["user"])

    def timeouts(self, button, give):
        menu = tk.Menu(self.frame, tearoff=False)
        for seconds in TIMEOUTS:
            menu.add_command(label=SECONDS[seconds], command=lambda seconds=seconds: give(seconds))
        menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())

    # ------------------------------------------------------------ what moves
    def _look(self):
        """Which pictures that move are seen now?"""
        if not self.frame.winfo_exists():
            return
        seen, moving = set(), self.pictures.moving()
        if moving and self.frame.winfo_viewable() and self.log.rule("move"):
            seen = {name.partition("#")[0] for _, name, _ in self.text.dump("@0,0", f"@0,{self.text.winfo_height()} lineend", image=True)} & moving
        self.pictures.look(self, seen)
        used = {name.partition("#")[0] for one in self.log.shows for name in one.text.image_names()}
        self.pictures.tidy(used)
        self.frame.after(LOOK, self._look)
