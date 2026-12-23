"""The page Settings › Microphone: the music softer while you talk (see duck.py), with a meter of the microphone as OBS hears it,
and while sounds play (sources in OBS, such as the SFX channel of Wave Link), with a meter of their own.
Also the microphone that OBS overlay mutes during “Starting soon…” and a break: the same setting as on its page Scene switches."""

import tkinter as tk
from tkinter import ttk

from .duck import AFTER, TO
from .editor import Choice

HALF = 290                      # pixels of a column
GREEN, ORANGE, LINE_COLOR = "#1db954", "#e0a030", "#ffffff"
VOICE = [0, 0, 0, 0, 18, 26, 22, 30, 24, 20, 28, 16, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 22, 30, 26, 18, 24]


class Meter:
    """A meter as OBS hears it (0 to 1, see duck.shown) with a white line to drag: above it counts. The line is the rule `rule`."""

    def __init__(self, owner, parent, rule):
        self.owner, self.duck, self.rule, c = owner, owner.duck, rule, owner.colors
        self.canvas = tk.Canvas(parent, width=HALF, height=18, bg=c["BG"], highlightthickness=1, highlightbackground=c["TRACK_BG"],
                                cursor="sb_h_double_arrow")
        self.canvas.pack(anchor="w", pady=(6, 0))
        for event in ("<Button-1>", "<B1-Motion>"):
            self.canvas.bind(event, self._drag)
        self.canvas.bind("<ButtonRelease-1>", lambda e: self.duck.change_rule(rule, self.line))
        ends = ttk.Frame(parent, width=HALF)
        ends.pack(anchor="w", fill="x")
        ttk.Label(ends, text="quiet", style="Muted.TLabel").pack(side="left")
        ttk.Label(ends, text="loud", style="Muted.TLabel").pack(side="right", padx=(0, 6))
        self.line = self.duck.rule(rule)

    def _drag(self, event):
        self.line = max(0.05, min(0.98, event.x / max(1, self.canvas.winfo_width())))
        self.draw(self.owner._level(self.rule))

    def draw(self, now):
        """Show now (or None); is it above the line?"""
        width = max(1, self.canvas.winfo_width())
        self.canvas.delete("all")
        above = now is not None and now >= self.line
        if now:
            self.canvas.create_rectangle(0, 0, width * now, 20, fill=GREEN if not above or now < .9 else ORANGE, outline="")
        x = width * self.line
        self.canvas.create_rectangle(x - 1, 0, x + 2, 20, fill=LINE_COLOR, outline="")
        return above


class MicPage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.win, self.colors = pages, pages.plugin, pages.win, pages.colors
        self.page, self.duck, c = page, self.plugin.duck, pages.colors
        self._ticks, self._mics, self._mutes, self._sounds = {}, None, None, None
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
        self.talk_meter = Meter(self, left, "line")
        self.meter = self.talk_meter.canvas
        self.now = ttk.Label(left, wraplength=HALF, justify="left")
        self.now.pack(anchor="w", pady=(4, 0))
        pages._note(left, "Drag the white line: above it is talking. Your mic now is the green bar, so you can try it out.", 4, HALF)
        self._tick(left, "live_only", "Only while I'm streaming", top=8)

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
        pages._head(right, "WHILE SOUNDS PLAY")
        self._tick(right, "sounds_on", "Also softer while these play")
        self.sound_list = ttk.Frame(right)
        self.sound_list.pack(anchor="w", fill="x", padx=(20, 0))
        self.sound_meter = Meter(self, right, "sound_line")
        self.sound_now = ttk.Label(right, wraplength=HALF, justify="left")
        self.sound_now.pack(anchor="w", pady=(4, 0))
        pages._note(right, "Sources in OBS, such as the SFX channel of Wave Link or a browser source with alerts. Never the one with "
                           "the music itself: then the music makes itself softer.", 4, HALF)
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

    def _level(self, rule):
        return self.duck.now if rule == "line" else self.duck.sound_now

    def _sound_choices(self):
        effects = self.plugin.effects
        found = effects.sounds() if effects is not None and hasattr(effects, "sounds") else self._choices()
        return [name for name in found if name != self.duck.rule("mic")]

    def _chose_sound(self, name, var):
        chosen = [n for n in self.duck.rule("sounds") if n != name]
        self.duck.change_rule("sounds", chosen + [name] if var.get() else chosen)

    # ------------------------------------------------------------ now
    def _draw(self):
        c, duck = self.colors, self.duck
        talking = self.talk_meter.draw(duck.now)
        playing = self.sound_meter.draw(duck.sound_now)
        if duck.why:
            text, color = duck.why, c["MUTED"]
        elif duck.ducked and duck.heard == "talk":
            text, color = f"●  You're talking now: the music is at {duck.rule('to')}%", GREEN
        elif talking:
            text, color = "●  That counts as talking" + ("" if duck.rule("on") else " (it's turned off now)"), GREEN
        else:
            text, color = "○  Quiet: the music is as loud as you set it", c["MUTED"]
        if self.now.cget("text") != text:
            self.now.configure(text=text, foreground=color)
        if not duck.rule("sounds"):
            text, color = "Tick the sources to listen to.", c["MUTED"]
        elif duck.sound_now is None:
            text, color = "OBS doesn't tell how loud they are yet.", c["MUTED"]
        elif duck.ducked and duck.heard == "sound":
            text, color = f"●  A sound plays: the music is at {duck.rule('to')}%", GREEN
        elif playing:
            text, color = "●  That counts as a sound" + ("" if duck.rule("sounds_on") else " (it's turned off now)"), GREEN
        else:
            text, color = "○  No sound now", c["MUTED"]
        if self.sound_now.cget("text") != text:
            self.sound_now.configure(text=text, foreground=color)

    def _tick_meter(self):
        if not self.meter.winfo_exists():
            return
        if self.seen():
            self.duck.look()
            self._draw()
            if not self._mics and self._choices() or self._sounds is not None and set(self._sound_choices()) - set(self._sounds):
                self.refresh()                          # (OBS told which microphones and sounds there are)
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
        sounds = self._sound_choices()
        sounds += [name for name in duck.rule("sounds") if name not in sounds and name != duck.rule("mic")]
        if sounds != self._sounds:
            self._sounds = sounds
            for child in self.sound_list.winfo_children():
                child.destroy()
            for name in sounds:
                var = tk.BooleanVar(self.win, name in duck.rule("sounds"))
                ttk.Checkbutton(self.sound_list, text=name, variable=var, takefocus=0,
                                command=lambda n=name, v=var: self._chose_sound(n, v)).pack(anchor="w")
            if not sounds:
                ttk.Label(self.sound_list, text="OBS isn't connected" if effects is None or not effects.connected else "No sounds in OBS",
                          style="Muted.TLabel").pack(anchor="w")
        self.talk_meter.line, self.sound_meter.line = duck.rule("line"), duck.rule("sound_line")
        self._draw()
