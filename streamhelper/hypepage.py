"""The window of a hype train (Stream helper › Alerts › A hype train): a tab for each moment (Begins, New level, Ends, Record), the bar in
OBS, and Try. See hype.py."""

import time
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from .editor import Choice
from .alerts import STAYS
from .hype import LOUDER, PICKS, SECONDS, SHOWS, STAGES, WHERE, WORDS, day
from .tabs import TabBar
from .textbox import TextBox, entry

ORANGE, YELLOW = "#e0a030", "#f2b84b"
WIDE = 560


class HypeWindow:
    def __init__(self, plugin):
        self.plugin, self.hype, api = plugin, plugin.hype, plugin.api
        hype = self.hype
        if hype.window is not None and hype.window.win.winfo_exists():
            hype.window.win.lift()
            return
        hype.window = self
        c = self.colors = api.colors()
        win = self.win = api.open_window("A hype train", "700x790")
        win.minsize(600, 520)
        win.protocol("WM_DELETE_WINDOW", self.close)
        rules = hype.rules
        top = tk.Frame(win, bg=c["BG"])
        top.pack(fill="x", padx=18, pady=(14, 4))
        tk.Label(top, text="A hype train", bg=c["BG"], fg=c["FG"], font=("Segoe UI Semibold", 15)).pack(side="left")
        self.on = tk.BooleanVar(win, rules["on"])
        ttk.Checkbutton(top, text="On", variable=self.on, takefocus=0).pack(side="right")
        self.needs = tk.Frame(win, bg=c["BG"])
        self.needs_text = tk.Label(self.needs, bg=c["BG"], fg=ORANGE, font=("Segoe UI", 9), wraplength=WIDE - 120, justify="left")
        self.needs_text.pack(side="left")
        self.allow = ttk.Button(self.needs, text="Allow…", takefocus=0, command=self._allow)
        self.allow.pack(side="right")

        bottom = tk.Frame(win, bg=c["BG"])
        bottom.pack(side="bottom", fill="x", padx=18, pady=(6, 12))
        ttk.Button(bottom, text="Save", style="Accent.TButton", command=self.save).pack(side="right")
        ttk.Button(bottom, text="Cancel", command=self.close).pack(side="right", padx=8)
        ttk.Button(bottom, text="Try a hype train", command=self.try_it).pack(side="left")
        tk.Label(bottom, text="to", bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9)).pack(side="left", padx=6)
        self.try_level = Choice(bottom, self._try_levels(), rules["try_level"], 22)
        self.try_level.pack(side="left")
        self.told = tk.Label(win, bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9), wraplength=WIDE, justify="left", anchor="w")
        self.told.pack(side="bottom", fill="x", padx=18)

        holder = tk.Frame(win, bg=c["BG"])
        holder.pack(fill="x", padx=18, pady=(8, 0))
        self.tab_bar = TabBar(holder, list(STAGES.values()), c, lambda name: self.show(next(s for s, n in STAGES.items() if n == name)))
        self.tab_bar.bar.pack_configure(pady=(0, 6))
        self.pages = {}
        self.parts = {stage: self._tab(holder, stage) for stage in STAGES}
        self.show("begin")

        bar = rules["bar"]
        self._head(win, "THE BAR IN OBS")
        row = tk.Frame(win, bg=c["BG"])
        row.pack(fill="x", padx=18)
        self.bar_on = tk.BooleanVar(win, bar["on"])
        ttk.Checkbutton(row, text="Show the bar while a hype train runs", variable=self.bar_on, takefocus=0).pack(side="left")
        row = tk.Frame(win, bg=c["BG"])
        row.pack(fill="x", padx=18, pady=(6, 0))
        tk.Label(row, text="Where", bg=c["BG"], fg=c["FG"], font=("Segoe UI", 10)).pack(side="left")
        self.where = Choice(row, WHERE, bar["where"], 15)
        self.where.pack(side="left", padx=(8, 18))
        tk.Label(row, text="Shows", bg=c["BG"], fg=c["FG"], font=("Segoe UI", 10)).pack(side="left")
        self.shows = Choice(row, SHOWS, bar["shows"], 20)
        self.shows.pack(side="left", padx=8)
        self.box = self.bar_box = None
        boxes = {box["number"]: f"Box {box['number']} · {box['name']}" for box in self.plugin.alert_list.boxes}
        if len(boxes) > 1:                  # (more than one source in OBS: Alerts › Boxes)
            row = tk.Frame(win, bg=c["BG"])
            row.pack(fill="x", padx=18, pady=(6, 0))
            tk.Label(row, text="The bar shows in", bg=c["BG"], fg=c["FG"], font=("Segoe UI", 10)).pack(side="left")
            self.bar_box = Choice(row, boxes, bar.get("box", 1), 18, unknown=lambda value: "Box 1 · Main")
            self.bar_box.pack(side="left", padx=(8, 18))
            tk.Label(row, text="Its alerts show in", bg=c["BG"], fg=c["FG"], font=("Segoe UI", 10)).pack(side="left")
            self.box = Choice(row, boxes, rules.get("box", 1), 18, unknown=lambda value: "Box 1 · Main")
            self.box.pack(side="left", padx=8)
        tk.Label(win, text="At the top of Stream helper's alert source (/events), or the box you choose (box 1 while that one isn't in a scene): nothing new in OBS. A link with ?hype=off never shows it; "
                           "Styling › Events, .hype, for your own CSS.", bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9), wraplength=WIDE,
                 justify="left").pack(anchor="w", padx=18, pady=(4, 0))
        tk.Label(win, text="Words: " + " ".join("{" + name + "}" for name, _ in WORDS), bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 8),
                 wraplength=WIDE, justify="left").pack(anchor="w", padx=18, pady=(6, 0))
        self.refresh()
        self._tick()

    # ------------------------------------------------------------ parts
    def _head(self, parent, text, top=12):
        tk.Label(parent, text=text, bg=self.colors["BG"], fg=self.colors["MUTED"], font=("Segoe UI", 8, "bold")).pack(
            anchor="w", padx=18 if parent is self.win else 0, pady=(top, 4))

    def _try_levels(self):
        best = self.hype.best["level"]
        return {n: f"level {n}" + (" (a new record)" if n > best > 0 else "") for n in range(2, 11)}

    def show(self, stage):
        self.tab = stage
        self.tab_bar.mark(STAGES[stage])
        for one, page in self.pages.items():
            if one == stage:
                page.pack(fill="x")
            else:
                page.pack_forget()

    def _tab(self, holder, stage):
        c, one, alerts = self.colors, self.hype.rule(stage), self.plugin.alert_list
        page = self.pages[stage] = tk.Frame(holder, bg=c["BG"], padx=4)
        part = {}
        if stage == "record":
            part["best"] = tk.Label(page, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10), anchor="w", padx=10, pady=6)
            part["best"].pack(fill="x", pady=(4, 0))
            part["from"] = tk.Label(page, bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 8), anchor="w")
            part["from"].pack(fill="x", pady=(2, 4))
            row = tk.Frame(page, bg=c["BG"])
            row.pack(fill="x")
            ttk.Button(row, text="Set it myself…", takefocus=0, command=self._set_best).pack(side="left")
            ttk.Button(row, text="Reset…", takefocus=0, command=self._reset_best).pack(side="left", padx=8)
        part["alert"] = tk.BooleanVar(self.win, one["alert"])
        ttk.Checkbutton(page, text="Show “NEW RECORD!” when a train passes it" if stage == "record" else "Show an alert",
                        variable=part["alert"], takefocus=0).pack(anchor="w", pady=(8, 4))
        row = self._row(page, "Text")
        part["text"] = entry(c, row, one["text"], 46)
        part["text"].pack(side="left", fill="x", expand=True, ipady=3)
        self.plugin.api.field_menu(part["text"], WORDS)
        row = self._row(page, "Sound")
        part["sound"] = Choice(row, alerts.sounds(), alerts.sound_of(one) or one["sound"], 22,
                               unknown=lambda v: v[5:] + " (not there)" if v.startswith("find:") else "A sound that's gone")
        part["sound"].pack(side="left")
        ttk.Button(row, text="Try", width=5, takefocus=0, command=lambda: self._try_sound(part)).pack(side="left", padx=6)
        tk.Label(row, text="Variation", bg=c["BG"], fg=c["FG"], font=("Segoe UI", 10)).pack(side="left", padx=(12, 8))
        part["look"] = Choice(row, alerts.looks(), one["look"], 14)
        part["look"].pack(side="left")
        row = self._row(page, "Stays")
        part["seconds"] = Choice(row, STAYS, one.get("seconds") or SECONDS, 22, unknown=lambda value: f"{value} seconds")
        part["seconds"].pack(side="left")
        part["chat"] = tk.BooleanVar(self.win, one["chat"])
        ttk.Checkbutton(page, text="Say in chat", variable=part["chat"], takefocus=0).pack(anchor="w", pady=(10, 4))
        tk.Label(page, text="Chat texts, one on each line", bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 8)).pack(anchor="w")
        part["texts"] = TextBox(c, page, [], 3)
        part["texts"].set("\n".join(one["texts"]))
        part["texts"].box.pack(fill="x")
        self.plugin.api.field_menu(part["texts"].box, WORDS)
        row = self._row(page, "Sends")
        part["pick"] = Choice(row, PICKS, one["pick"], 30)
        part["pick"].pack(side="left")
        if stage == "level":
            part["levels"] = dict(one.get("levels", {}))
            row = tk.Frame(page, bg=c["BG"])
            row.pack(fill="x", pady=(8, 0))
            ttk.Button(row, text="Own text for a level…", takefocus=0, command=self._own_level).pack(side="left")
            part["levels_list"] = tk.Frame(page, bg=c["BG"])
            part["levels_list"].pack(fill="x", pady=(4, 0))
        if stage == "begin":
            self.louder = tk.BooleanVar(self.win, self.hype.rule("louder"))
            ttk.Checkbutton(page, text=f"Music louder while it runs (+{LOUDER}%)", variable=self.louder, takefocus=0).pack(anchor="w", pady=(10, 0))
        if stage == "record":
            record = self.hype.rule("record")
            part["on_bar"] = tk.BooleanVar(self.win, record["on_bar"])
            ttk.Checkbutton(page, text="Show the record on the bar (“record 6”)", variable=part["on_bar"], takefocus=0).pack(anchor="w", pady=(8, 2))
            part["once"] = tk.BooleanVar(self.win, record["once"])
            ttk.Checkbutton(page, text="Only once per train (not again at each higher level)", variable=part["once"], takefocus=0).pack(anchor="w")
        return part

    def _row(self, page, text):
        c = self.colors
        row = tk.Frame(page, bg=c["BG"])
        row.pack(fill="x", pady=3)
        tk.Label(row, text=text, bg=c["BG"], fg=c["FG"], font=("Segoe UI", 10), width=7, anchor="w").pack(side="left")
        return row

    def _show_levels(self):
        c, part = self.colors, self.parts["level"]
        holder = part["levels_list"]
        for child in holder.winfo_children():
            child.destroy()
        for level in sorted(part["levels"], key=int):
            row = tk.Frame(holder, bg=c["BG"])
            row.pack(fill="x")
            tk.Label(row, text=f"level {level}: “{part['levels'][level]}”", bg=c["BG"], fg=c["FG"], font=("Segoe UI", 9), anchor="w").pack(side="left")
            ttk.Button(row, text="✕", width=3, takefocus=0, command=lambda n=level: self._drop_level(n)).pack(side="right")

    def _own_level(self):
        level = simpledialog.askinteger("Own text for a level", "Which level?", parent=self.win, minvalue=2, maxvalue=25)
        if not level:
            return
        part = self.parts["level"]
        text = simpledialog.askstring("Own text for a level", f"What's said in chat at level {level}:", parent=self.win,
                                      initialvalue=part["levels"].get(str(level), f"Level {level}! ") )
        if text and text.strip():
            part["levels"][str(level)] = " ".join(text.split())[:400]
            self._show_levels()

    def _drop_level(self, level):
        self.parts["level"]["levels"].pop(level, None)
        self._show_levels()

    def _try_sound(self, part):
        player, sound = self.plugin.player, part["sound"].value
        if player is not None and sound and not sound.startswith("find:"):
            player.play(sound, self.plugin.streamer, alert=True)

    # ------------------------------------------------------------ the record
    def _set_best(self):
        level = simpledialog.askinteger("Your record", "The highest level a hype train reached on your channel:", parent=self.win,
                                        minvalue=1, maxvalue=100, initialvalue=self.hype.best["level"] or None)
        if level:
            self.hype.set_best(level, 0, time.time(), "me")
            self.refresh()

    def _reset_best(self):
        if messagebox.askyesno("Reset the record", "Forget the record? The next train that ends becomes the record (or Twitch's, if it "
                               "tells one).", parent=self.win):
            self.hype.reset_best()
            self.refresh()

    # ------------------------------------------------------------ now
    def _allow(self):
        twitch = self.plugin.twitch
        if twitch is not None and hasattr(twitch, "ask_permission"):
            self.save(close=False)
            twitch.ask_permission()

    def refresh(self):
        if not self.win.winfo_exists():
            return
        missing = self.hype.missing() if self.on.get() else ""
        self.needs_text.configure(text=missing)
        if missing:
            self.needs.pack(fill="x", padx=18, pady=(0, 4), after=self.win.winfo_children()[0])
            if "permission" in missing:
                self.allow.pack(side="right")
            else:
                self.allow.pack_forget()
        else:
            self.needs.pack_forget()
        best = self.hype.best
        part = self.parts["record"]
        if best["level"]:
            points = f" · {best['total']:,} points".replace(",", " ") if best["total"] else ""
            part["best"].configure(text=f"Your record: level {best['level']}{points}" + (f" · {day(best['date'])}" if best["date"] else ""))
        else:
            part["best"].configure(text="No record yet: the first train that ends sets it")
        part["from"].configure(text={"twitch": "From Twitch (your channel's all-time high)", "own": "Kept by Stream helper, from the trains it saw",
                                     "me": "Set by you"}.get(best["from"], "From Twitch (all-time high) when a train begins, or kept by Stream helper"))
        self.try_level.refill(self._try_levels())
        self._show_levels()

    def _tick(self):
        if self.win.winfo_exists():
            missing = self.hype.missing() if self.on.get() else ""
            if missing != self.needs_text.cget("text"):
                self.refresh()
            self.win.after(1000, self._tick)

    def now(self):
        values = {"on": self.on.get(), "louder": self.louder.get(), "try_level": self.try_level.value,
                  "bar": {"on": self.bar_on.get(), "where": self.where.value, "shows": self.shows.value,
                          "box": self.bar_box.value if self.bar_box is not None else self.hype.rules["bar"].get("box", 1)}}
        if self.box is not None:
            values["box"] = self.box.value
        for stage, part in self.parts.items():
            one = {"alert": part["alert"].get(), "text": " ".join(part["text"].get().split())[:200], "sound": part["sound"].value,
                   "look": part["look"].value, "chat": part["chat"].get(), "texts": [text[:400] for text in part["texts"].get()][:20],
                   "pick": part["pick"].value, "seconds": part["seconds"].value}
            if stage == "level":
                one["levels"] = dict(part["levels"])
            if stage == "record":
                one["on_bar"], one["once"] = part["on_bar"].get(), part["once"].get()
            values[stage] = one
        return values

    def try_it(self):
        told = []

        def say(text):
            told.append(text)
            if self.win.winfo_exists():
                self.told.configure(text="\n".join(told[-3:]))
        self.hype.try_it(self.try_level.value, say, self.now())

    def save(self, close=True):
        self.hype.change(**self.now())
        if close:
            self.close()

    def close(self):
        self.hype.window = None
        if self.win.winfo_exists():
            self.win.destroy()
