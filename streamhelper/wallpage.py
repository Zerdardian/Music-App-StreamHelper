"""The page Chat › Emote wall in Settings: the link of its source in OBS, and how the emotes come (see wall.py)."""

import tkinter as tk
from tkinter import ttk

from .editor import Choice
from .textbox import entry
from .wall import COMBO_WHERE, FROM, HOWS, MOST, PER_MESSAGE, SIZES, STAYS, WHERE, WHOSE, WITHIN

HALF = 290                      # pixels of text in a column
OFF = "Turn on the plugin OBS overlay (1.7.0 or newer)"


class WallPage:
    def __init__(self, chat, page):
        """chat: the ChatPage (chatpage.py), which has the parts."""
        self.chat, self.pages, self.plugin, self.win = chat, chat.pages, chat.plugin, chat.win
        self.wall, c, pages = self.plugin.wall, chat.colors, chat.pages
        self._ticks, self._choices = {}, {}
        row = ttk.Frame(page)
        row.pack(fill="x")
        self.link = entry(c, row, "", 34)
        self.link.configure(readonlybackground=c["BG"], font=("Consolas", 9))
        self.link.pack(side="left", ipady=4)
        self.copy = ttk.Button(row, text="Copy link", takefocus=0, command=self._copy)
        self.copy.pack(side="left", padx=8)
        self.test = ttk.Button(row, text="Try it", takefocus=0, command=self._try)
        self.test.pack(side="right")
        self.status = ttk.Label(page, style="Muted.TLabel", wraplength=600, justify="left")
        self.status.pack(anchor="w", pady=(6, 8))
        self._tick(page, "on", "The emote wall is on")
        both = ttk.Frame(page)
        both.pack(fill="x", pady=(8, 0))
        left, right = chat._halves(both)

        pages._head(left, "HOW", 0)
        for name, text, choices in (("how", "They", HOWS), ("size", "Size", SIZES), ("stays", "Each stays", STAYS), ("most", "Most at once", MOST),
                                    ("where", "Where", WHERE)):
            self._choice(left, name, text, choices)
        pages._head(left, "BURST", 16)
        self._tick(left, "burst", "A combo when many use the same one")
        self._choice(left, "burst_from", "From", FROM, 16)
        self._choice(left, "burst_within", "Within", WITHIN, 16)
        self._choice(left, "combo_where", "Where", COMBO_WHERE, 16)
        self.counting = self._tick(left, "combo_count", "Count up while more join")
        pages._note(left, "Off: one combo with the number at that moment.", 0, HALF)

        pages._head(right, "WHOSE", 0)
        self._choice(right, "whose", "From", WHOSE, 20)
        self._choice(right, "per_message", "Most from one message", PER_MESSAGE, 8)
        self._tick(right, "once", "Same emote in one message counts once for a burst")
        pages._note(right, "Never from your bot, or from the names in Chat › Chat, “Never these names”. Emotes in “Never show these” of "
                    "Chat › Emotes don't come either.", 2, HALF)
        pages._head(right, "NOT NOW", 16)
        self._tick(right, "scenes_on", "Show it only in these scenes:", self._scenes_on)
        self.scenes = ttk.Button(right, takefocus=0, command=self._scenes)
        self.scenes.pack(fill="x", pady=(0, 6))
        self._tick(right, "on_break", "Also during “Break…”")
        pages._note(right, "In the other scenes only combos show, not the other emotes.", 0, HALF)
        note = tk.Frame(right, bg=c["PANEL"])
        note.pack(fill="x", pady=(12, 0))
        tk.Frame(note, bg=c["ACCENT"], width=3).pack(side="left", fill="y")
        tk.Label(note, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 9), wraplength=HALF - 20, justify="left", padx=12, pady=7,
                 text="You can also start it yourself: “Emotes over the screen” is new under Add… › Chat, for commands and rewards. "
                      "Such as a reward “Emote rain” with 40 at once.").pack(side="left")
        self.refresh()

    # ------------------------------------------------------------ parts
    def _tick(self, page, name, text, does=None):
        var = self._ticks[name] = tk.BooleanVar(self.win, self.wall.rule(name))
        tick = ttk.Checkbutton(page, text=text, variable=var, takefocus=0, command=does or (lambda: self._change(name, bool(var.get()))))
        tick.pack(anchor="w", pady=(0, 4))
        return tick

    def _choice(self, page, name, text, choices, width=20):
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(0, 6))
        ttk.Label(row, text=text).pack(side="left")
        box = self._choices[name] = Choice(row, choices, self.wall.rule(name), width, lambda: self._change(name, box.value))
        box.pack(side="right")

    def _change(self, name, value):
        self.wall.change_rule(name, value)
        self.refresh()

    def _copy(self):
        obs = self.wall.obs
        if obs is None:
            return
        self.win.clipboard_clear()
        self.win.clipboard_append(obs.link)
        self.copy.configure(text="Copied")
        self.win.after(1500, lambda: self.copy.winfo_exists() and self.copy.configure(text="Copy link"))

    def _try(self):
        why = self.wall.try_it()
        self.status.configure(text=why or "On your stream now: 14 emotes and a combo.")

    def _scenes_on(self):
        """(The first time: all of them, so nothing is hidden by surprise.)"""
        on = bool(self._ticks["scenes_on"].get())
        if on and not self.wall.rule("scenes"):
            self.plugin.settings["wall"]["scenes"] = self.plugin.chat_log.scenes[0]
        self._change("scenes_on", on)

    def _scenes(self):
        chosen, there = list(self.wall.rule("scenes")), self.plugin.chat_log.scenes[0]
        menu = self._menu = tk.Menu(self.win, tearoff=False)
        self._chosen = {}
        for name in [*there, *(name for name in chosen if name not in there)]:
            var = self._chosen[name] = tk.BooleanVar(self.win, name in chosen)
            menu.add_checkbutton(label=name, variable=var, command=lambda: self._change("scenes", [n for n, v in self._chosen.items() if v.get()]))
        if not self._chosen:
            menu.add_command(label="OBS isn't connected now", state="disabled")
        menu.tk_popup(self.scenes.winfo_rootx(), self.scenes.winfo_rooty() + self.scenes.winfo_height())

    # ------------------------------------------------------------ now
    def refresh(self):
        wall, obs = self.wall, self.wall.obs
        for name, var in self._ticks.items():
            if var.get() != wall.rule(name):
                var.set(wall.rule(name))
        for name, box in self._choices.items():
            if box.value != wall.rule(name) and wall.rule(name) in box.choices:
                box.current(box.choices.index(wall.rule(name)))
        link = obs.link if obs is not None else OFF
        if self.link.get() != link:
            self.link.configure(state="normal")
            self.link.delete(0, "end")
            self.link.insert(0, link)
        self.link.configure(state="readonly" if obs is not None else "disabled")
        for button in (self.copy, self.test):
            button.state(["!disabled" if obs is not None else "disabled"])
        chosen = wall.rule("scenes")
        self.scenes.configure(text=(", ".join(chosen) if len(", ".join(chosen)) < 40 else f"{len(chosen)} scenes") + "  ▾" if chosen else "Choose the scenes  ▾")
        self.scenes.state(["!disabled" if wall.rule("scenes_on") else "disabled"])
        for name in ("burst_from", "burst_within", "combo_where"):
            self._choices[name].state(["!disabled" if wall.rule("burst") else "disabled"])
        self.counting.state(["!disabled" if wall.rule("burst") else "disabled"])
        self.time_passed()

    def time_passed(self):
        obs = self.wall.obs
        if obs is None:
            self.status.configure(text="")
            return
        if self.status.cget("text").startswith(("On your stream now", "It isn't seen", "Its source", "Turn on")) and getattr(self, "_told", 0) < 5:
            self._told = getattr(self, "_told", 0) + 1          # (what Try it said stays a few seconds)
            return
        self._told, why = 0, self.wall.why_hidden()
        self.status.configure(text="In OBS: + › Browser, paste the link, 1920 × 1080, and put it above your game. " + (
            f"Nothing comes now: {why}." if why else "It's on stream now." if obs.watched else "Its source isn't in the scene that's on now."))
