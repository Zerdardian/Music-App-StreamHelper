"""The page Songs › On stream in Settings: the songs of each stream (see streamlog.py), to copy as chapters for a VOD, and so on."""

import time
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, ttk

from .editor import Choice
from .streamlog import HOW, clock, day_name
from .table import Table

LEAST = {0: "Keep all of them", 10: "10 seconds", 30: "30 seconds", 60: "1 minute", 120: "2 minutes"}
LEFT = 236
RIGHT = 375                     # pixels of text on the right
ROW = 26                        # pixels of a row
SHOWN = {"soon": "Starting soon", "break": "Break"}


def hours(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 3600}:{seconds // 60 % 60:02}"


class StreamLogPage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.win = pages, pages.plugin, pages.win
        self.log, self.api, c = pages.plugin.stream_log, pages.plugin.api, pages.colors
        self.chosen = None              # the id of the stream that's shown
        self._ticks = {}
        both = ttk.Frame(page)
        both.pack(fill="both", expand=True)
        left = ttk.Frame(both, width=LEFT)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        right = ttk.Frame(both)
        right.pack(side="left", fill="both", expand=True, padx=(18, 0))

        pages._head(left, "YOUR STREAMS", 0)
        self.streams = Table(c, left, [("STREAM", 118), ("LONG", 44), ("SONGS", 0)], 150, None, self._choose, self._forget,
                             empty="No streams yet. The songs are kept from when you go live.", high=ROW)
        self.streams.frame.pack(fill="x")
        pages._note(left, "One list per stream: from when you go live (or with Starting soon) until you stop. The last 100 streams are kept.", 6, LEFT - 10)
        pages._head(left, "HOW THEY'RE KEPT")
        for name, text in (("on", "Keep the songs of my streams"), ("soon", "Count Starting soon and Break too")):
            var = self._ticks[name] = tk.BooleanVar(self.win, self.log.rule(name))
            ttk.Checkbutton(left, text=text, variable=var, takefocus=0,
                            command=lambda name=name, var=var: self.log.change_rule(name, bool(var.get()))).pack(anchor="w", pady=(0, 4))
        ttk.Label(left, text="Leave out songs shorter than").pack(anchor="w", pady=(4, 4))
        self.least = Choice(left, LEAST, self.log.rule("least"), 18, lambda: self.log.change_rule("least", self.least.value))
        self.least.pack(anchor="w")

        self.title = ttk.Label(right, style="Section.TLabel")
        self.title.pack(anchor="w", pady=(0, 6))
        self.songs = Table(c, right, [("AT", 62), ("SONG", 0), ("ARTIST", 96), ("BY", 96)], 300, None, lambda sid: None, None,
                           empty="", high=ROW)
        self.songs.frame.pack(fill="both", expand=True)
        self.songs.canvas.bind("<Double-Button-1>", self._play)
        self.songs.canvas.bind("<Button-3>", self._menu)
        pages._note(right, "“By”: who requested it (♥ channel points, ◆ Bits, ★ !sr), or Starting soon / Break. Grey: shorter than the "
                           "least, or skipped. Double-click: play it.", 6, RIGHT)
        rows = ttk.Frame(right), ttk.Frame(right)
        for row in rows:
            row.pack(fill="x", pady=(10, 0) if row is rows[0] else (6, 0))
        self.buttons = []
        for n, (text, does, main) in enumerate((("Copy as chapters", self._chapters, True), ("Copy as a list", self._list, False),
                                 ("Make a playlist", self._playlist, False), ("Save as a file…", self._file, False),
                                 ("Post to Discord", self._discord, False))):
            button = ttk.Button(rows[n // 3], text=text, takefocus=0, command=does, style="Accent.TButton" if main else "TButton")
            button.pack(side="left", padx=(0, 8))
            self.buttons.append(button)
        self.told = ttk.Label(right, style="Muted.TLabel", wraplength=RIGHT, justify="left")
        self.told.pack(anchor="w", pady=(8, 0))
        note = tk.Frame(right, bg=c["PANEL"])
        note.pack(fill="x", pady=(10, 0))
        tk.Frame(note, bg=c["ACCENT"], width=3).pack(side="left", fill="y")
        tk.Label(note, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 9), wraplength=RIGHT - 30, justify="left", padx=12, pady=7,
                 text="Copy as chapters: for the description of a VOD or a YouTube upload, “0:00:00 Title – Artist”, one line each. "
                      "Your VODs leave the music out, so this is how people find the song anyway.").pack(side="left")
        self.log.changed = self._changed
        self._waiting = False
        self.refresh()

    # ------------------------------------------------------------ showing
    def _changed(self):
        """(Every new song: not more than once a second.)"""
        if not self._waiting and self.win.winfo_exists():
            self._waiting = True
            self.win.after(1000, self.refresh)

    def refresh(self):
        self._waiting = False
        if not self.win.winfo_exists():
            return
        for name, var in self._ticks.items():
            var.set(self.log.rule(name))
        streams = self.log.streams
        if self.chosen is None or self.log.find(self.chosen) is None:
            self.chosen = streams[0]["id"] if streams else None
        self.streams.fill([{"id": s["id"], "on": s["id"] == self.chosen, "tick": False,
                            "cells": [day_name(s["live"] or s["began"]), hours(self.log.length(s)), str(len(self.log.songs(s)))]}
                           for s in streams])
        stream = self.log.find(self.chosen) if self.chosen else None
        for button in self.buttons:
            button.state(["!disabled" if stream and stream["songs"] else "disabled"])
        if stream is None:
            self.title.configure(text="")
            self.songs.fill([])
            return
        games = self.log.games(stream)
        on = " · NOW" if stream["ended"] is None else ""
        self.title.configure(text=f"{day_name(stream['live'] or stream['began']).upper()} · {hours(self.log.length(stream))}{on}"
                                  + (" · " + ", ".join(games).upper() if games else ""))
        counted = {id(s) for s in self.log.songs(stream)}
        rows = []
        for n, song in enumerate(stream["songs"]):
            at = self.log.at(stream, song)
            by = (f"{HOW.get(song['how'], '')} {song['by']}".strip() if song["by"] else SHOWN.get(song["how"], ""))
            by = " · ".join(filter(None, (by, "skipped" if song["skipped"] else "")))
            rows.append({"id": n, "on": id(song) in counted and not song["skipped"], "tick": False, "cross": False,
                         "cells": [clock(at) if at >= 0 else "before", song["title"], song["artist"], by]})
        self.songs.fill(rows)

    def shown(self):
        self.refresh()

    # ------------------------------------------------------------ the lists
    def _choose(self, sid):
        self.chosen = sid
        self.told.configure(text="")
        self.refresh()

    def _forget(self, sid):
        from tkinter import messagebox
        stream = self.log.find(sid)
        if stream and messagebox.askyesno("Forget this stream", f"Forget the songs of {day_name(stream['began'])}?", parent=self.win):
            self.log.forget(sid)

    def _song_at(self, event):
        y = int(self.songs.canvas.canvasy(event.y))
        n = y // (ROW + 4)
        stream = self.log.find(self.chosen) if self.chosen else None
        return stream["songs"][n] if stream and 0 <= n < len(stream["songs"]) else None

    def _play(self, event):
        song = self._song_at(event)
        if song and not self.api.play(song["path"]):
            self.told.configure(text="That song isn't in the library any more.")

    def _menu(self, event):
        song = self._song_at(event)
        if not song:
            return
        menu = tk.Menu(self.win, tearoff=False)
        menu.add_command(label="Play", command=lambda: self.api.play(song["path"]))
        menu.add_command(label="Add to Up next", command=lambda: self.api.add_to_up_next([song["path"]]))
        menu.tk_popup(event.x_root, event.y_root)

    # ------------------------------------------------------------ the buttons
    @property
    def stream(self):
        return self.log.find(self.chosen)

    def _copy(self, text, what):
        self.win.clipboard_clear()
        self.win.clipboard_append(text)
        self.told.configure(text=f"Copied: {what}.")

    def _chapters(self):
        text = self.log.chapters(self.stream)
        lines = text.count("\n") + 1 if text else 0
        self._copy(text, f"{lines} chapters" + (" (YouTube needs at least 3, of 10 seconds or longer)" if lines < 3 else ""))

    def _list(self):
        text = self.log.as_list(self.stream)
        self._copy(text, f"{text.count(chr(10)) + 1} songs")

    def _playlist(self):
        stream = self.stream
        name = f"Stream {datetime.fromtimestamp(stream['live'] or stream['began']):%d %b %Y %H.%M}"
        paths = [s["path"] for s in self.log.songs(stream)]
        self.api.save_playlist(name, paths)
        self.told.configure(text=f"Made the playlist “{name}” with {len(dict.fromkeys(paths))} songs.")

    def _file(self):
        stream = self.stream
        when = datetime.fromtimestamp(stream["live"] or stream["began"])
        path = filedialog.asksaveasfilename(parent=self.win, title="Save the songs of this stream", initialfile=f"Stream {when:%Y-%m-%d}",
                                            defaultextension=".txt", filetypes=[("Text", "*.txt"), ("For a spreadsheet (CSV)", "*.csv")])
        if not path:
            return
        text = self.log.as_csv(stream) if path.lower().endswith(".csv") else self.log.chapters(stream) + "\n\n" + self.log.as_list(stream) + "\n"
        try:
            with open(path, "w", encoding="utf-8-sig" if path.lower().endswith(".csv") else "utf-8", newline="") as f:
                f.write(text)
        except OSError as exc:
            self.told.configure(text=f"It can't be saved there: {exc.strerror or exc}")
            return
        self.told.configure(text="Saved.")

    def _discord(self):
        from . import webhook
        discord = self.plugin.discord
        if not discord.link:
            self.told.configure(text="Paste the link of a Discord webhook first, in Settings › Discord.")
            return
        posts = self.log.posts(self.stream)
        self.told.configure(text="Posting…")

        def send(n=0):
            if n >= len(posts):
                self.told.winfo_exists() and self.told.configure(text=f"Posted on Discord ({len(posts)} message{'s' * (len(posts) != 1)}).")
                return
            discord._send(lambda link: webhook.post(link, {"content": webhook.plain(posts[n]), "allowed_mentions": {"parse": []}}),
                          lambda answer: self.win.after(600, lambda: send(n + 1)),
                          lambda problem: problem and self.told.winfo_exists() and self.told.configure(text=f"Not posted: {problem}"))
        send()
