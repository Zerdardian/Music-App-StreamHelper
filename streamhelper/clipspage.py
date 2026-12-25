"""The tab Alerts › Clips: clips of the channel during a break or Starting soon (breakclips.py), and a shoutout with a clip
(shoutclips.py), both in OBS overlay's Clips source. Changes are kept at once, as on the other pages. "Pick clips myself…" opens
PickClips."""

import tkinter as tk
from tkinter import ttk

from .breakclips import CORNERS, LONGEST, LOOKS, MUSIC, ORDER, WHEN, WHICH
from .editor import Choice
from . import shoutclips
from .textbox import entry

GREEN, ORANGE, YELLOW = "#1db954", "#e0a030", "#f2b84b"
WIDTH = 600
PERIODS = {"views7": "Last 7 days", "views30": "Last 30 days", "viewsall": "All time"}


def clock(seconds):
    seconds = int(round(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


class ClipsPage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.win, self.colors = pages, pages.plugin, pages.win, pages.colors
        self.clips = clips = self.plugin.break_clips
        c, rules = self.colors, clips.rules
        self.picker = None

        box = tk.Frame(page, bg=c["PANEL"])
        box.pack(fill="x")
        tk.Frame(box, bg=YELLOW, width=3).pack(side="left", fill="y")
        inside = tk.Frame(box, bg=c["PANEL"], padx=14, pady=10)
        inside.pack(side="left", fill="both", expand=True)
        inside.columnconfigure(1, weight=1)
        tk.Label(inside, text="The Clips source", bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 18))
        self.link = entry(c, inside, "", 30)
        self.link.configure(readonlybackground=c["BG"], font=("Consolas", 10))
        self.link.grid(row=0, column=1, sticky="ew", ipady=3)
        self.copying = ttk.Button(inside, text="Copy link", takefocus=0, command=self._copy)
        self.copying.grid(row=0, column=2, padx=(10, 0))
        self.adding = ttk.Button(inside, text="Add to the scene now", takefocus=0, command=self._add)
        self.adding.grid(row=0, column=3, padx=(8, 0))
        tk.Label(inside, text="Add it in OBS as a Browser source (1920 × 1080) in your Starting Soon and Break scenes, over the rest. "
                              "Your other sources stay as they are.", bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9),
                 wraplength=460, justify="left").grid(row=1, column=1, columnspan=3, sticky="w", pady=(6, 0))
        self.seen = tk.Label(inside, bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9))
        self.seen.grid(row=2, column=1, columnspan=3, sticky="w", pady=(2, 0))

        self.needs = ttk.Label(page, foreground=ORANGE, wraplength=WIDTH, justify="left")
        self.needs.pack(anchor="w", pady=(10, 0))
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(10, 4))
        self.on = tk.BooleanVar(self.win, rules["on"])
        ttk.Checkbutton(row, text="Play clips of my channel during", variable=self.on, takefocus=0,
                        command=lambda: clips.change(on=self.on.get())).pack(side="left")
        self.when = Choice(row, WHEN, rules["when"], 24, lambda: clips.change(when=self.when.value))
        self.when.pack(side="left", padx=8)

        grid = ttk.Frame(page)
        grid.pack(fill="x", pady=(6, 0))
        self.which = self._choice(grid, 0, "Which clips", WHICH, "which", 30)
        self.picked_note = ttk.Label(grid, style="Muted.TLabel")
        self.picked_note.grid(row=0, column=2, sticky="w", padx=8)
        self.order = self._choice(grid, 1, "Order", ORDER, "order", 30)
        self.longest = self._choice(grid, 2, "Longest clip", LONGEST, "longest", 30)
        self.look = self._choice(grid, 3, "Look", LOOKS, "look", 30, self._show_corner)
        self.corner = Choice(grid, CORNERS, rules["corner"], 14, lambda: clips.change(corner=self.corner.value))
        self.corner.grid(row=3, column=2, sticky="w", padx=8)
        self.ticks = {}
        for key, text in (("not_mine", "Leave out clips made by me"), ("once", "Not the same clip twice in one stream"),
                          ("label", "“Be right back” (or your break text) and the time left on top (Big and Clip wall)")):
            var = self.ticks[key] = tk.BooleanVar(self.win, rules[key])
            ttk.Checkbutton(page, text=text, variable=var, takefocus=0, command=lambda k=key, v=var: clips.change(**{k: v.get()})).pack(
                anchor="w", pady=(4, 0))
        ttk.Label(page, text="THE MUSIC WHILE A CLIP PLAYS", style="Section.TLabel").pack(anchor="w", pady=(14, 4))
        row = ttk.Frame(page)
        row.pack(fill="x")
        ttk.Label(row, text="Music", width=14).pack(side="left")
        self.music = Choice(row, MUSIC, rules["music"], 30, lambda: clips.change(music=self.music.value))
        self.music.pack(side="left")
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(16, 0))
        ttk.Button(row, text="Pick clips myself…", takefocus=0, command=self._pick).pack(side="left")
        ttk.Button(row, text="Try it in OBS", takefocus=0, command=self._try).pack(side="left", padx=8)
        self.stopping = ttk.Button(row, text="Stop", takefocus=0, command=clips.stop)
        self.stopping.pack(side="left")
        self.told = ttk.Label(page, style="Muted.TLabel", wraplength=WIDTH, justify="left")
        self.told.pack(anchor="w", pady=(8, 0))
        ttk.Label(page, style="Muted.TLabel", wraplength=WIDTH, justify="left",
                  text="The clips come from Twitch when a break starts, and again each hour. Twitch's own player plays them (no files are "
                       "downloaded). Stream Deck: the key “Next clip” skips one.").pack(anchor="w", pady=(10, 0))
        self._shoutouts(page)
        self.refresh()

    def _shoutouts(self, page):
        shout = self.shout = self.plugin.shout_clips
        rules = shout.rules
        ttk.Label(page, text="A SHOUTOUT WITH A CLIP", style="Section.TLabel").pack(anchor="w", pady=(18, 4))
        self.shout_on = tk.BooleanVar(self.win, rules["on"])
        ttk.Checkbutton(page, text="!so name also shows them on stream, with one of their clips", variable=self.shout_on, takefocus=0,
                        command=lambda: shout.change(on=self.shout_on.get())).pack(anchor="w")
        grid = ttk.Frame(page)
        grid.pack(fill="x", pady=(6, 0))
        self.shout_boxes = {}
        for row, (key, text, choices) in enumerate((("look", "Look", shoutclips.LOOKS), ("which", "Which clip", shoutclips.WHICH),
                                                    ("longest", "Longest", shoutclips.LONGEST), ("music", "Music", shoutclips.MUSIC))):
            ttk.Label(grid, text=text, width=14).grid(row=row, column=0, sticky="w", pady=3)
            box = self.shout_boxes[key] = Choice(grid, choices, rules[key], 30, lambda k=key: shout.change(**{k: self.shout_boxes[k].value}))
            box.grid(row=row, column=1, sticky="w", pady=3)
        self.shout_ticks = {}
        for key, text in (("sound", "With the clip's own sound"), ("wait", "Wait for alerts that show (one at a time)"),
                          ("raid", "Also with a raid's shoutout (Alerts › Raid, “With a shoutout”)"),
                          ("events", "Also with the Shoutout button in Events")):
            var = self.shout_ticks[key] = tk.BooleanVar(self.win, rules[key])
            ttk.Checkbutton(page, text=text, variable=var, takefocus=0, command=lambda k=key, v=var: shout.change(**{k: v.get()})).pack(
                anchor="w", pady=(4, 0))
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(12, 0))
        ttk.Label(row, text="Try with", width=14).pack(side="left")
        self.shout_name = entry(self.colors, row, "", 22)
        self.shout_name.pack(side="left", ipady=3)
        self.shout_name.bind("<Return>", lambda e: self._try_shout())
        ttk.Button(row, text="Try it in OBS", takefocus=0, command=self._try_shout).pack(side="left", padx=8)
        self.shout_told = ttk.Label(page, style="Muted.TLabel", wraplength=WIDTH, justify="left")
        self.shout_told.pack(anchor="w", pady=(8, 0))
        ttk.Label(page, style="Muted.TLabel", wraplength=WIDTH, justify="left",
                  text="Without clips, the card shows alone for 7 seconds. Not for your own channel.").pack(anchor="w", pady=(4, 0))

    def _try_shout(self):
        self.shout_told.configure(text="Asking Twitch…")
        self.shout.try_it(self.shout_name.get(), lambda text: self.shout_told.winfo_exists() and self.shout_told.configure(text=text))

    def _choice(self, grid, row, text, choices, key, width, also=None):
        ttk.Label(grid, text=text, width=14).grid(row=row, column=0, sticky="w", pady=3)

        def changed():
            self.clips.change(**{key: box.value})
            if also is not None:
                also()
        box = Choice(grid, choices, self.clips.rule(key), width, changed)
        box.grid(row=row, column=1, sticky="w", pady=3)
        return box

    def _show_corner(self):
        if self.look.value == "corner":
            self.corner.grid()
        else:
            self.corner.grid_remove()

    def _copy(self):
        self.win.clipboard_clear()
        self.win.clipboard_append(self.link.get())
        self.copying.configure(text="Copied")
        self.win.after(1500, lambda: self.copying.winfo_exists() and self.copying.configure(text="Copy link"))

    def _add(self):
        obs = self.clips.obs
        effects = self.plugin.effects
        if obs is None or effects is None or not effects.connected:
            self.told.configure(text="OBS isn't connected (OBS overlay › Scenes): copy the link and add it in OBS yourself.")
            return
        obs.add(lambda problem: self.told.configure(text=f"Not added: {problem}." if problem else
                                                    "Added to the scene that's on in OBS, as “Clips”."))

    def _try(self):
        self.told.configure(text="Asking Twitch for the clips…" if not self.clips.found and not self.clips.rule("picked") else "")
        self.clips.try_it(lambda text: self.told.configure(text=text))

    def _pick(self):
        if self.picker is not None and self.picker.win.winfo_exists():
            self.picker.win.lift()
            return
        self.picker = PickClips(self)

    def refresh(self):
        clips = self.clips
        obs = clips.obs
        link = obs.link if obs is not None else "Turn on the plugin OBS overlay (1.12.0 or newer)"
        if self.link.get() != link:
            self.link.configure(state="normal")
            self.link.delete(0, "end")
            self.link.insert(0, link)
        self.link.configure(state="readonly" if obs is not None else "disabled")
        for button in (self.copying, self.adding):
            button.state(["!disabled" if obs is not None else "disabled"])
        self.needs.configure(text=clips.missing() or clips.problem)
        rules = clips.rules
        self.on.set(rules["on"])
        for key, box in (("when", self.when), ("which", self.which), ("order", self.order), ("longest", self.longest),
                         ("look", self.look), ("corner", self.corner), ("music", self.music)):
            box.set_value(rules[key])
        for key, var in self.ticks.items():
            var.set(rules[key])
        picked = rules["picked"]
        self.which.state(["disabled" if picked else "!disabled"])
        self.picked_note.configure(text=f"{len(picked)} picked myself" if picked else "")
        self._show_corner()
        rules = self.shout.rules
        self.shout_on.set(rules["on"])
        for key, box in self.shout_boxes.items():
            box.set_value(rules[key])
        for key, var in self.shout_ticks.items():
            var.set(rules[key])
        self.time_passed()

    def time_passed(self):
        obs, clips = self.clips.obs, self.clips
        if obs is None:
            self.seen.configure(text="")
        elif obs.watched:
            self.seen.configure(text="●  Seen in OBS now", fg=GREEN)
        else:
            self.seen.configure(text="●  Not seen in OBS now: it shows in the scenes you put it in", fg=ORANGE)
        self.stopping.state(["!disabled" if clips.now is not None else "disabled"])


class PickClips:
    """Ticked clips are the only ones that play; untick all to go back to “Which clips”."""

    def __init__(self, page):
        self.page, self.clips, plugin = page, page.clips, page.plugin
        c = self.colors = page.colors
        win = self.win = plugin.api.open_window("Pick clips myself", "560x560")
        win.minsize(460, 360)
        top = tk.Frame(win, bg=c["BG"])
        top.pack(fill="x", padx=16, pady=(14, 6))
        tk.Label(top, text="Pick clips myself", bg=c["BG"], fg=c["FG"], font=("Segoe UI Semibold", 14)).pack(side="left")
        ttk.Button(top, text="Refresh", takefocus=0, command=self.fetch).pack(side="right")
        which = self.clips.rule("which")
        self.period = Choice(top, PERIODS, which if which in PERIODS else "views30", 14, self.fetch)
        self.period.pack(side="right", padx=8)
        bottom = tk.Frame(win, bg=c["BG"])
        bottom.pack(side="bottom", fill="x", padx=16, pady=12)
        ttk.Button(bottom, text="Save", style="Accent.TButton", command=self.save).pack(side="right")
        ttk.Button(bottom, text="Cancel", command=win.destroy).pack(side="right", padx=8)
        tk.Label(bottom, text="Ticked clips are the only ones that play. Untick all to go back to “Which clips”.", bg=c["BG"], fg=c["MUTED"],
                 font=("Segoe UI", 9), wraplength=330, justify="left").pack(side="left")
        holder = tk.Frame(win, bg=c["BG"])
        holder.pack(fill="both", expand=True, padx=16)
        self.canvas = tk.Canvas(holder, bg=c["BG"], highlightthickness=0)
        bar = ttk.Scrollbar(holder, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.rows = tk.Frame(self.canvas, bg=c["BG"])
        self.canvas.create_window(0, 0, window=self.rows, anchor="nw")
        self.rows.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(-e.delta // 120, "units"))
        self.found = {one["id"]: one for one in self.clips.rule("picked")}
        self.ticked = {iid: tk.BooleanVar(win, True) for iid in self.found}
        self.note = tk.Label(self.rows, text="Asking Twitch…", bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9))
        self.note.pack(anchor="w")
        self.fetch()

    def fetch(self):
        channel = self.clips.channel
        if channel is None:
            self.note.configure(text=self.clips.missing())
            return
        which = self.period.value
        channel.clips(self._got, days={"views7": 7, "views30": 30}.get(which, 0))

    def _got(self, found, problem):
        if not self.win.winfo_exists():
            return
        if problem:
            self.note.configure(text="Twitch didn't give the clips: " + problem)
            return
        for one in found or []:
            self.found.setdefault(one["id"], one)
        self.draw([one for one in self.found.values() if one["id"] in self.ticked and self.ticked[one["id"]].get()] +
                  [one for one in found or [] if not (one["id"] in self.ticked and self.ticked[one["id"]].get())])

    def draw(self, clips):
        c = self.colors
        for child in self.rows.winfo_children():
            child.destroy()
        if not clips:
            tk.Label(self.rows, text="No clips in that time.", bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9)).pack(anchor="w")
        for one in clips:
            var = self.ticked.setdefault(one["id"], tk.BooleanVar(self.win, False))
            row = tk.Frame(self.rows, bg=c["PANEL"], padx=8, pady=5)
            row.pack(fill="x", pady=2)
            ttk.Checkbutton(row, variable=var, takefocus=0).pack(side="left")
            tk.Label(row, text=one["title"] or "(no title)", bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10), anchor="w", width=34).pack(side="left", padx=6)
            tk.Label(row, text=clock(one["seconds"]), bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9), width=5).pack(side="right")
            tk.Label(row, text=f"{one['views']:,}".replace(",", " "), bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9), width=7).pack(side="right")
            tk.Label(row, text=one["by"], bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9), width=12, anchor="w").pack(side="right")

    def save(self):
        picked = [self.found[iid] for iid, var in self.ticked.items() if var.get() and iid in self.found]
        self.clips.change(picked=picked)
        self.win.destroy()
        self.page.refresh()
