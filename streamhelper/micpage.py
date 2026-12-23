"""The page Settings › Microphone: the music softer while you talk (see duck.py), with a meter of the microphone as OBS hears it.
Also the microphone that OBS overlay mutes during “Starting soon…” and a break: the same setting as on its page Scene switches."""

import tkinter as tk
from tkinter import ttk

from .duck import AFTER, TO
from .editor import Choice

HALF = 290                      # pixels of a column
GREEN, ORANGE, LINE_COLOR = "#1db954", "#e0a030", "#ffffff"
VOICE = [0, 0, 0, 0, 18, 26, 22, 30, 24, 20, 28, 16, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 22, 30, 26, 18, 24]


class MicPage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.win, self.colors = pages, pages.plugin, pages.win, pages.colors
        self.page, self.duck, c = page, self.plugin.duck, pages.colors
        self._ticks, self._mics, self._mutes = {}, None, None
        for column in (0, 1):
            page.columnconfigure(column, weight=1, uniform="half")
        left, right = ttk.Frame(page), ttk.Frame(page)
        for column, half in enumerate((left, right)):
            half.grid(row=0, column=column, sticky="new", padx=(0, 26) if not column else 0)

        pages._head(left, "WHILE YOU TALK", 0)
        self._tick(left, "on", "Make the music softer while I talk")
        row = self._row(left, "Microphone")
        self.mic = ttk.Combobox(row, state="readonly", width=24)
        self.mic.pack(side="right")
        self.mic.bind("<<ComboboxSelected>>", lambda e: self._chose_mic())
        self.mic.bind("<MouseWheel>", lambda e: "break")
        pages._note(left, "The microphones in OBS.", 0, HALF)
        pages._head(left, "HOW")
        self.to = Choice(self._row(left, "Softer, to"), TO, self.duck.rule("to"), 16, lambda: self.duck.change_rule("to", self.to.value))
        self.to.pack(side="right")
        self.after = Choice(self._row(left, "Back after a silence of"), AFTER, self.duck.rule("after"), 16,
                            lambda: self.duck.change_rule("after", self.after.value), unknown=lambda n: f"{n} seconds")
        self.after.pack(side="right")
        pages._note(left, "It goes down fast (a fifth of a second) and back up slowly, so it doesn't pump.", 0, HALF)
        pages._head(left, "WHEN IT COUNTS AS TALKING")
        self.meter = tk.Canvas(left, width=HALF, height=18, bg=c["BG"], highlightthickness=1, highlightbackground=c["TRACK_BG"], cursor="sb_h_double_arrow")
        self.meter.pack(anchor="w", pady=(6, 0))
        for event in ("<Button-1>", "<B1-Motion>"):
            self.meter.bind(event, self._drag)
        self.meter.bind("<ButtonRelease-1>", lambda e: self.duck.change_rule("line", self._line))
        ends = ttk.Frame(left, width=HALF)
        ends.pack(anchor="w", fill="x")
        ttk.Label(ends, text="quiet", style="Muted.TLabel").pack(side="left")
        ttk.Label(ends, text="loud", style="Muted.TLabel").pack(side="right", padx=(0, 6))
        self.now = ttk.Label(left, wraplength=HALF, justify="left")
        self.now.pack(anchor="w", pady=(4, 0))
        pages._note(left, "Drag the white line: above it is talking. Your mic now is the green bar, so you can try it out.", 4, HALF)
        self._tick(left, "live_only", "Only while I'm streaming", top=8)
        self._line = self.duck.rule("line")

        pages._head(right, "WHAT IT DOES", 0)
        self._timeline(right)
        pages._note(right, "The green line is the music, the grey bars your voice.", 4, HALF)
        for title, text, color in (("Nothing is recorded", "OBS tells the player how loud your microphone is, as OBS hears it, about 20 times a second. "
                                    "The player never opens your microphone itself. So OBS has to be open (it connects as for Scenes), and a muted mic "
                                    "is never “talking”.", c["ACCENT"]),
                                   ("Together with alerts", "An alert makes the music softer too, and so does Read aloud: they add up, 30% of 40% is 12%. "
                                    "Your own volume stays as you set it.", GREEN)):
            note = tk.Frame(right, bg=c["PANEL"])
            note.pack(fill="x", pady=(12, 0))
            tk.Frame(note, bg=color, width=3).pack(side="left", fill="y")
            inside = tk.Frame(note, bg=c["PANEL"], padx=12, pady=7)
            inside.pack(side="left", fill="x", expand=True)
            tk.Label(inside, text=title, bg=c["PANEL"], fg=color, font=("Segoe UI", 9, "bold")).pack(anchor="w")
            tk.Label(inside, text=text, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 9), wraplength=HALF - 30, justify="left").pack(anchor="w")
        pages._head(right, "ALSO HERE")
        row = self._row(right, "During “Starting soon…” and a break, mute")
        self.mute = ttk.Combobox(row, state="readonly", width=16)
        self.mute.pack(side="right")
        self.mute.bind("<<ComboboxSelected>>", lambda e: self._chose_mute())
        self.mute.bind("<MouseWheel>", lambda e: "break")
        pages._note(right, "The same setting as in OBS overlay › Scene switches.", 0, HALF)
        self.refresh()
        self._tick_meter()

    # ------------------------------------------------------------ parts
    def _row(self, page, text):
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(0, 6))
        ttk.Label(row, text=text).pack(side="left")
        return row

    def _tick(self, page, name, text, top=0):
        var = self._ticks[name] = tk.BooleanVar(self.win, self.duck.rule(name))
        ttk.Checkbutton(page, text=text, variable=var, takefocus=0, command=lambda: self.duck.change_rule(name, bool(var.get()))
                        ).pack(anchor="w", pady=(top, 4))

    def _timeline(self, page):
        c = self.colors
        canvas = tk.Canvas(page, width=HALF, height=96, bg=c["BG"], highlightthickness=1, highlightbackground=c["TRACK_BG"])
        canvas.pack(anchor="w")
        for n, high in enumerate(VOICE):
            if high:
                canvas.create_rectangle(20 + 8 * n, 84 - high, 25 + 8 * n, 84, fill=c["TRACK_BG"], outline="")
        canvas.create_line(8, 20, 50, 20, 56, 58, 118, 58, 140, 20, 226, 20, 232, 58, 262, 58, 282, 20, fill=c["ACCENT"], width=2.5)
        canvas.create_text(10, 10, text="music", anchor="w", fill=c["MUTED"], font=("Segoe UI", 8))
        canvas.create_text(10, 90, text="your voice", anchor="w", fill=c["MUTED"], font=("Segoe UI", 8))
        canvas.create_text(62, 50, text="30%", anchor="w", fill=c["FG"], font=("Segoe UI", 8))

    def seen(self):
        """Is the page shown now? (Then OBS tells how loud the microphone is, for the meter.)"""
        try:
            return bool(self.page.winfo_viewable())
        except tk.TclError:
            return False

    # ------------------------------------------------------------ changes
    def _choices(self):
        effects = self.plugin.effects
        mics = list(effects.mics()) if effects is not None and hasattr(effects, "mics") else []
        return mics

    def _chose_mic(self):
        at = self.mic.current()
        self.mic.selection_clear()
        self.duck.change_rule("mic", self._mics[at])

    def _chose_mute(self):
        effects, at = self.plugin.effects, self.mute.current()
        self.mute.selection_clear()
        if effects is not None:
            effects.plugin.change(mute_mic=self._mutes[at - 1] if at > 0 else "")

    def _drag(self, event):
        self._line = max(0.05, min(0.98, event.x / max(1, self.meter.winfo_width())))
        self._draw()

    # ------------------------------------------------------------ now
    def _draw(self):
        c, width, now = self.colors, max(1, self.meter.winfo_width()), self.duck.now
        self.meter.delete("all")
        talking = now is not None and now >= self._line
        if now:
            self.meter.create_rectangle(0, 0, width * now, 20, fill=GREEN if not talking or now < .9 else ORANGE, outline="")
        x = width * self._line
        self.meter.create_rectangle(x - 1, 0, x + 2, 20, fill=LINE_COLOR, outline="")
        duck = self.duck
        if duck.why:
            text, color = duck.why, c["MUTED"]
        elif duck.ducked:
            text, color = f"●  You're talking now: the music is at {duck.rule('to')}%", GREEN
        elif talking:
            text, color = "●  That counts as talking" + ("" if duck.rule("on") else " (it's turned off now)"), GREEN
        else:
            text, color = "○  Quiet: the music is as loud as you set it", c["MUTED"]
        if self.now.cget("text") != text:
            self.now.configure(text=text, foreground=color)

    def _tick_meter(self):
        if not self.meter.winfo_exists():
            return
        if self.seen():
            self.duck.look()
            self._draw()
            if not self._mics and self._choices():      # (OBS told which microphones there are)
                self.refresh()
        self.win.after(100, self._tick_meter)

    def refresh(self):
        duck, effects = self.duck, self.plugin.effects
        for name, var in self._ticks.items():
            if var.get() != duck.rule(name):
                var.set(duck.rule(name))
        for box, name in ((self.to, "to"), (self.after, "after")):
            if box.value != duck.rule(name) and duck.rule(name) in box.choices:
                box.current(box.choices.index(duck.rule(name)))
        mics, chosen = self._choices(), duck.rule("mic")
        if chosen and chosen not in mics:
            mics.append(chosen)
        if mics != self._mics:
            self._mics = mics
            self.mic.configure(values=mics or ["OBS isn't connected"])
        if chosen in mics:
            self.mic.current(mics.index(chosen))
        elif not mics:
            self.mic.current(0)
        else:
            self.mic.set("Choose…")
        self.mic.configure(state="readonly" if mics else "disabled")
        muted = effects.plugin.settings.get("mute_mic", "") if effects is not None else ""
        mutes = self._choices()
        if muted and muted not in mutes:
            mutes.append(muted)
        if mutes != self._mutes:
            self._mutes = mutes
            self.mute.configure(values=["Don't mute"] + mutes)
        self.mute.current(mutes.index(muted) + 1 if muted in mutes else 0)
        self.mute.configure(state="readonly" if effects is not None else "disabled")
        self._line = duck.rule("line")
        self._draw()
