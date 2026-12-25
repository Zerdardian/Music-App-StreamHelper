"""The page Screenshots in Settings (a tab of Alerts): the screenshots that commands, rewards, alerts and the Stream Deck took (see
screenshots.py), newest first, by stream; open, copy, post on Discord or remove one; how many are kept and where; and the slideshow
of them in OBS during a break."""

import io
import os
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .editor import Choice
from .screenshots import KEEPS, SLIDE_SECONDS
from .textbox import entry

TILE = (168, 94)                # pixels of a picture in the grid
COLUMNS = 4
SHOWN = 24                      # pictures at first; “Show more” adds as many
ALL = "all"


def when(at):
    day = time.strftime("%Y-%m-%d", time.localtime(at))
    today = time.strftime("%Y-%m-%d")
    yesterday = time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400))
    name = "Today" if day == today else "Yesterday" if day == yesterday else time.strftime("%a %d %b", time.localtime(at))
    return f"{name} {time.strftime('%H:%M', time.localtime(at))}"


def copy_picture(path):
    """Put the picture on the clipboard of Windows (as a bitmap). Returns what went wrong, or ""."""
    import ctypes
    from ctypes import wintypes
    from PIL import Image
    try:
        with Image.open(path) as image:
            out = io.BytesIO()
            image.convert("RGB").save(out, "BMP")
    except Exception:
        return "That picture can't be read."
    data = out.getvalue()[14:]                  # (without the file's header: a DIB)
    user, kernel = ctypes.windll.user32, ctypes.windll.kernel32
    kernel.GlobalAlloc.restype, kernel.GlobalAlloc.argtypes = wintypes.HGLOBAL, (wintypes.UINT, ctypes.c_size_t)
    kernel.GlobalLock.restype, kernel.GlobalLock.argtypes = ctypes.c_void_p, (wintypes.HGLOBAL,)
    kernel.GlobalUnlock.argtypes = (wintypes.HGLOBAL,)
    kernel.GlobalFree.argtypes = (wintypes.HGLOBAL,)
    user.SetClipboardData.restype, user.SetClipboardData.argtypes = wintypes.HANDLE, (wintypes.UINT, wintypes.HANDLE)
    user.OpenClipboard.argtypes = (wintypes.HWND,)
    memory = kernel.GlobalAlloc(0x0002, len(data))          # (GMEM_MOVEABLE)
    if not memory:
        return "There's not enough memory for it."
    pointer = kernel.GlobalLock(memory)
    ctypes.memmove(pointer, data, len(data))
    kernel.GlobalUnlock(memory)
    for _ in range(5):                          # (another program can have the clipboard open for a moment)
        if user.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        kernel.GlobalFree(memory)
        return "Another program is using the clipboard."
    try:
        user.EmptyClipboard()
        if not user.SetClipboardData(8, memory):            # (CF_DIB: Windows owns it now)
            kernel.GlobalFree(memory)
            return "Windows didn't take it."
    finally:
        user.CloseClipboard()
    return ""


class ScreenshotsPage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.win, c = pages, pages.plugin, pages.win, pages.colors
        self.api, self.shots, self.colors = self.plugin.api, self.plugin.screenshots, c
        self.shots.page = self
        self.chosen, self.most, self._thumbs, self._making = None, SHOWN, {}, set()
        self._ticks = {}

        top = ttk.Frame(page)
        top.pack(fill="x")
        self.search = entry(c, top, "", 26)
        self.search.pack(side="left", ipady=3)
        self.search.bind("<KeyRelease>", lambda e: self.refresh())
        tk.Label(top, text="🔍", bg=c["BG"], fg=c["MUTED"]).pack(side="left", padx=(4, 10))
        self.stream = Choice(top, {ALL: "All streams"}, ALL, 30, self.refresh)
        self.stream.pack(side="left")
        ttk.Button(top, text="Open folder", takefocus=0, command=self._open_folder).pack(side="right")
        self.heading = ttk.Label(page, style="Section.TLabel")
        self.heading.pack(anchor="w", pady=(12, 6))

        box = ttk.Frame(page)
        box.pack(fill="x")
        self.canvas = tk.Canvas(box, bg=c["BG"], highlightthickness=0, height=2 * (TILE[1] + 52), yscrollincrement=1)
        self.bar = ttk.Scrollbar(box, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self._set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.grid = tk.Frame(self.canvas, bg=c["BG"])
        self._inside = self.canvas.create_window(0, 0, anchor="nw", window=self.grid)
        self.grid.bind("<Configure>", lambda e: self._fit())
        self.canvas.bind("<Configure>", lambda e: self._fit())
        self.canvas.bind("<MouseWheel>", self._wheel)
        self.empty = ttk.Label(page, style="Muted.TLabel", wraplength=600, justify="left",
                               text="No screenshots yet. Add “OBS: a screenshot” to a command, reward or alert (In OBS › A screenshot), "
                                    "or use the key Screenshot on the Stream Deck. Each one is kept here, with who took it and with what.")
        self.more = ttk.Button(page, text="Show more", takefocus=0, command=self._show_more)

        self.below = ttk.Frame(page)
        self.below.pack(fill="x", pady=(10, 0))
        self.about = ttk.Label(self.below, wraplength=600, justify="left")
        self.about.pack(anchor="w")
        row = ttk.Frame(self.below)
        row.pack(fill="x", pady=(6, 0))
        self.buttons = []
        for text, does in (("Open", self._open), ("Copy", self._copy), ("Post on Discord", self._post), ("Remove…", self._remove)):
            button = ttk.Button(row, text=text, takefocus=0, command=does)
            button.pack(side="left", padx=(0, 6))
            self.buttons.append(button)
        self.told = ttk.Label(page, style="Muted.TLabel")
        self.told.pack(anchor="w")

        ttk.Label(page, text="KEEP", style="Section.TLabel").pack(anchor="w", pady=(14, 6))
        row = ttk.Frame(page)
        row.pack(fill="x")
        ttk.Label(row, text="Keep").pack(side="left")
        keep = Choice(row, KEEPS, self.shots.rule("keep"), 14, lambda: self._keep(keep.value), unknown=lambda n: f"The last {n}")
        keep.pack(side="left", padx=8)
        ttk.Label(row, text="in").pack(side="left")
        self.folder = ttk.Label(row, style="Muted.TLabel")
        self.folder.pack(side="left", padx=8)
        ttk.Button(row, text="Change…", takefocus=0, command=self._move).pack(side="left")

        ttk.Label(page, text="SLIDESHOW IN OBS", style="Section.TLabel").pack(anchor="w", pady=(18, 6))
        self._tick(page, "During “Break…” show the screenshots of this stream (while not live: the last 30)", "slides")
        row = ttk.Frame(page)
        row.pack(anchor="w", padx=(22, 0), pady=(0, 4))
        ttk.Label(row, text="Each one for").pack(side="left")
        seconds = Choice(row, {n: f"{n} seconds" for n in SLIDE_SECONDS}, self.shots.rule("slide_seconds"), 12,
                         lambda: self.shots.change_rule("slide_seconds", seconds.value), unknown=lambda n: f"{n} seconds")
        seconds.pack(side="left", padx=8)
        ttk.Label(row, text="with who took it", style="Muted.TLabel").pack(side="left")
        self._tick(page, "Also while the credits roll", "slides_end")
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(8, 0))
        self.link = entry(c, row, "", 46)
        self.link.configure(readonlybackground=c["BG"], font=("Consolas", 9))
        self.link.pack(side="left", ipady=3)
        self.copy_link = ttk.Button(row, text="Copy link", takefocus=0, command=self._copy_link)
        self.copy_link.pack(side="left", padx=(8, 0))
        self.add_obs = ttk.Button(row, text="Add to OBS", takefocus=0, command=self._add_to_obs)
        self.add_obs.pack(side="left", padx=(8, 0))
        self.obs_note = ttk.Label(page, style="Muted.TLabel", wraplength=600, justify="left")
        self.obs_note.pack(anchor="w", pady=(6, 0))
        self.refresh()

    # ------------------------------------------------------------ the parts
    def _tick(self, page, text, rule):
        var = tk.BooleanVar(self.win, self.shots.rule(rule))
        ttk.Checkbutton(page, text=text, variable=var, takefocus=0, command=lambda: self.shots.change_rule(rule, var.get())).pack(anchor="w", pady=(0, 4))
        self._ticks[rule] = var

    def _set(self, first, last):
        if self.bar.winfo_exists():
            self.bar.set(first, last)

    def _fit(self):
        if not self.bar.winfo_exists():
            return
        self.canvas.itemconfigure(self._inside, width=self.canvas.winfo_width())
        high = self.grid.winfo_reqheight()
        self.canvas.configure(scrollregion=(0, 0, 10, max(high, 1)))
        if high > self.canvas.winfo_height() > 10:
            self.bar.pack(side="right", fill="y", before=self.canvas)
        else:
            self.bar.pack_forget()
            self.canvas.yview_moveto(0)

    def _wheel(self, event):
        if self.grid.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.yview_scroll(-60 if event.delta > 0 else 60, "units")
        return "break"

    # ------------------------------------------------------------ what's shown
    def _found(self):
        stream, words = self.stream.value, self.search.get().strip().casefold()
        found = self.shots.all if stream == ALL else [one for one in self.shots.all if one.get("stream", 0) == stream]
        if words:
            found = [one for one in found if words in f"{one.get('who', '')} {one.get('how', '')} {one.get('scene', '')}".casefold()]
        return found

    def refresh(self):
        if not self.canvas.winfo_exists():
            return
        streams = {ALL: f"All streams · {len(self.shots.all)}"}
        for began, count in self.shots.streams():
            streams[began] = f"The stream of {when(began)} · {count}" if began else f"While not live · {count}"
        self.stream.refill(streams)
        found = self._found()
        live = self.shots.stream_now()
        self.heading.configure(text=("THIS STREAM" if self.stream.value == live and live else "ALL STREAMS" if self.stream.value == ALL else
                                     self.stream.get().rpartition(" · ")[0].upper()) + f" · {len(found)}")
        for child in self.grid.winfo_children():
            child.destroy()
        c = self.colors
        for n, one in enumerate(found[:self.most]):
            tile = tk.Frame(self.grid, bg=c["BG"], highlightthickness=2, cursor="hand2",
                            highlightbackground=c["ACCENT"] if self.chosen == one["id"] else c["BG"])
            tile.grid(row=n // COLUMNS, column=n % COLUMNS, padx=(0, 10), pady=(0, 10), sticky="nw")
            picture = tk.Label(tile, bg=c["PANEL"], width=TILE[0], height=TILE[1], bd=0, image=self._thumb(one))
            picture.pack()
            line = tk.Frame(tile, bg=c["BG"])
            line.pack(fill="x")
            tk.Label(line, text=one.get("who", ""), bg=c["BG"], fg=c["FG"], font=("Segoe UI", 9)).pack(side="left")
            tk.Label(line, text=" · " + one.get("how", ""), bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9)).pack(side="left")
            tk.Label(tile, text=when(one["at"]) + (" · on Discord" if one.get("discord") else "") + ("  (gone)" if not os.path.exists(self.shots.path(one)) else ""),
                     bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 8), anchor="w").pack(fill="x")
            for widget in (tile, picture, line, *line.winfo_children(), *tile.winfo_children()):
                widget.bind("<Button-1>", lambda e, one=one: self._choose(one))
                widget.bind("<Double-Button-1>", lambda e, one=one: (self._choose(one), self._open()))
                widget.bind("<MouseWheel>", self._wheel)
        if found:
            self.empty.pack_forget()
        else:
            self.empty.pack(anchor="w", pady=(0, 6), before=self.below)
        if len(found) > self.most:
            self.more.pack(anchor="w", pady=(4, 0), before=self.below)
        else:
            self.more.pack_forget()
        chosen = self._one()
        if chosen is None:
            self.about.configure(text="Click a screenshot to choose it; double-click opens it.")
        else:
            self.about.configure(text=f"{chosen.get('who', '')} · {chosen.get('how', '')} · {when(chosen['at'])}"
                                      + (f" · the scene “{chosen['scene']}”" if chosen.get("scene") else ""))
        for button in self.buttons:
            button.state(["!disabled"] if chosen is not None else ["disabled"])
        self.folder.configure(text=self.shots.folder)
        for rule, var in self._ticks.items():
            var.set(self.shots.rule(rule))
        self._obs()
        self.win.after_idle(self._fit)

    def _obs(self):
        slides = self.plugin.api.shared("obs", "slides")
        self.link.configure(state="normal")
        self.link.delete(0, "end")
        self.link.insert(0, slides.link if hasattr(slides, "link") else "")
        self.link.configure(state="readonly")
        for button in (self.copy_link, self.add_obs):
            button.state(["!disabled"] if hasattr(slides, "link") else ["disabled"])
        if not hasattr(slides, "link"):
            self.obs_note.configure(text="Turn on the plugin OBS overlay (1.11.0 or newer) for the slideshow and to take screenshots.")
        else:
            self.obs_note.configure(text="A source of its own in OBS (1920 × 1080, see-through): put it in your scene for breaks. "
                                         "It shows nothing at other times." + ("  ●  It's on now." if slides.showing else ""))

    def _thumb(self, one):
        """Its small picture, or an empty one while that's being made (in the background)."""
        found = self._thumbs.get(one["file"])
        if found is not None:
            return found
        if one["file"] not in self._making:
            self._making.add(one["file"])
            path = self.shots.path(one)

            def work():
                from PIL import Image, ImageOps
                with Image.open(path) as image:
                    small = ImageOps.fit(image.convert("RGB"), TILE, Image.LANCZOS)
                out = io.BytesIO()
                small.save(out, "PPM")
                return out.getvalue()

            def done(data, error):
                self._making.discard(one["file"])
                if data is None or not self.canvas.winfo_exists():
                    return
                self._thumbs[one["file"]] = tk.PhotoImage(master=self.win, data=data, format="PPM")
                if len(self._thumbs) > 300:
                    self._thumbs.pop(next(iter(self._thumbs)))
                self._later_refresh()
            self.api.run_in_background(work, done)
        if "" not in self._thumbs:
            self._thumbs[""] = tk.PhotoImage(master=self.win, width=TILE[0], height=TILE[1])
        return self._thumbs[""]

    def _later_refresh(self):
        """(Many small pictures come at once: one refresh for them.)"""
        if not getattr(self, "_soon", False):
            self._soon = True
            self.win.after(120, lambda: (setattr(self, "_soon", False), self.refresh()))

    # ------------------------------------------------------------ doing things
    def _one(self):
        return next((one for one in self.shots.all if one["id"] == self.chosen), None)

    def _choose(self, one):
        self.chosen = one["id"]
        self.refresh()

    def _show_more(self):
        self.most += SHOWN
        self.refresh()

    def _say(self, text):
        self.told.configure(text=text)
        self.win.after(4000, lambda: self.told.winfo_exists() and self.told.cget("text") == text and self.told.configure(text=""))

    def _open(self):
        one = self._one()
        if one is not None:
            try:
                os.startfile(self.shots.path(one))
            except OSError:
                self._say("That picture isn't there any more.")

    def _open_folder(self):
        try:
            os.makedirs(self.shots.folder, exist_ok=True)
            os.startfile(self.shots.folder)
        except OSError as exc:
            self._say(f"The folder can't be opened: {exc.strerror or exc}")

    def _copy(self):
        one = self._one()
        if one is not None:
            self._say(copy_picture(self.shots.path(one)) or "Copied: paste it anywhere.")

    def _post(self):
        one = self._one()
        if one is None:
            return
        self._say("Posting…")
        self.shots.post(one, f"📸 {one.get('who', '')} · {when(one['at'])}", lambda problem: self.told.winfo_exists() and self._say(
            problem or "Posted on Discord."))

    def _remove(self):
        one = self._one()
        if one is not None and messagebox.askyesno("Remove it", "Remove this screenshot? Its file is deleted too.", parent=self.win):
            self.chosen = None
            self.shots.remove(one)

    def _keep(self, keep):
        if keep and len(self.shots.all) > keep and not messagebox.askyesno(
                "Keep fewer", f"There are {len(self.shots.all)} screenshots now: the oldest {len(self.shots.all) - keep} are deleted. Go on?",
                parent=self.win):
            self.refresh()
            return
        self.shots.change_rule("keep", keep)

    def _move(self):
        folder = filedialog.askdirectory(parent=self.win, title="Where the screenshots go", initialdir=self.shots.folder)
        if folder:
            problem = self.shots.move_to(folder)
            if problem:
                messagebox.showwarning("Screenshots", problem, parent=self.win)
            self.refresh()

    def _copy_link(self):
        slides = self.plugin.api.shared("obs", "slides")
        if hasattr(slides, "link"):
            self.win.clipboard_clear()
            self.win.clipboard_append(slides.link)
            self.copy_link.configure(text="Copied")
            self.win.after(1500, lambda: self.copy_link.winfo_exists() and self.copy_link.configure(text="Copy link"))

    def _add_to_obs(self):
        slides = self.plugin.api.shared("obs", "slides")
        if hasattr(slides, "add"):
            slides.add(lambda problem: self.obs_note.winfo_exists() and self._say(f"Not added: {problem}" if problem else "It's in your scene in OBS now."))
