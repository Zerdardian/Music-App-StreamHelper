"""The page Events in Settings, and the block Events for the player's window (see events.py)."""

import time
import tkinter as tk
from tkinter import messagebox, ttk

from .events import COLORS, LABELS, OBS_MOST
from .editor import Choice
from .rewards import ago
from .table import Filter
from .textbox import entry

TABS = ("All", "Follows", "Subs", "Bits", "Raids", "Rewards")
TAB_OF = {"follow": "Follows", "sub": "Subs", "gift": "Subs", "bits": "Bits", "raid": "Raids", "reward": "Rewards", "sound": "Rewards"}
MOST_ROWS = 100                 # on the page; the search finds the others
WIDTH = 600
LOOK = 1000                     # ms between looking at the block


def clock(at):
    return time.strftime("%H:%M", time.localtime(at))


class EventsPage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.win, self.colors = pages, pages.plugin, pages.win, pages.colors
        self.events, self._soon = self.plugin.event_log, False
        c = self.colors
        low = ttk.Frame(page)
        low.pack(side="bottom", fill="x")
        self.filter = Filter(c, page, TABS, self.fill, 14, 10)
        box = ttk.Frame(page)
        box.pack(fill="both", expand=True)
        self.bar = ttk.Scrollbar(box, orient="vertical")
        self.canvas = tk.Canvas(box, bg=c["BG"], highlightthickness=0, height=200, yscrollincrement=1, yscrollcommand=self.bar.set)
        self.bar.configure(command=self.canvas.yview)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inside = tk.Frame(self.canvas, bg=c["BG"])
        self._inside = self.canvas.create_window(0, 0, anchor="nw", window=self.inside)
        for widget in (self.inside, self.canvas):
            widget.bind("<Configure>", lambda e: self._fit())
        self.canvas.bind("<MouseWheel>", self._wheel)
        self.inside.bind("<MouseWheel>", self._wheel)

        columns = ttk.Frame(low)
        columns.pack(fill="x", pady=(12, 0))
        columns.columnconfigure((0, 1), weight=1, uniform="half")
        keep, obs = ttk.Frame(columns), ttk.Frame(columns)
        keep.grid(row=0, column=0, sticky="nw")
        obs.grid(row=0, column=1, sticky="nw")
        ttk.Label(keep, text="KEEP", style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        self.ticks = {}
        for name, text in (("keep", "The last 500, also when the player closes"), ("rewards", "Also rewards and sounds"),
                           ("commands", "Also commands in chat")):
            var = self.ticks[name] = tk.BooleanVar(self.win, self.events.rule(name))
            ttk.Checkbutton(keep, text=text, variable=var, takefocus=0, command=lambda n=name, v=var: self.events.change_rule(n, v.get())
                            ).pack(anchor="w", pady=(0, 3))
        ttk.Button(keep, text="Empty the list…", takefocus=0, command=self._empty).pack(anchor="w", pady=(6, 0))
        ttk.Label(keep, style="Muted.TLabel", wraplength=280, justify="left",
                  text="In the player's window: the block Events, at the side or below (Settings › Layout).").pack(anchor="w", pady=(10, 0))
        ttk.Label(obs, text="IN OBS TOO (IF YOU LIKE)", style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        row = ttk.Frame(obs)
        row.pack(fill="x")
        self.link = entry(c, row, "", 26)
        self.link.configure(readonlybackground=c["BG"], font=("Consolas", 9))
        self.link.pack(side="left", ipady=3)
        self.copy = ttk.Button(row, text="Copy link", takefocus=0, command=self._copy)
        self.copy.pack(side="left", padx=(8, 0))
        row = ttk.Frame(obs)
        row.pack(fill="x", pady=(8, 0))
        ttk.Label(row, text="Shows the last").pack(side="left")
        self.most = Choice(row, {n: str(n) for n in OBS_MOST}, self.events.rule("obs_most"), 4,
                           lambda: self.events.change_rule("obs_most", self.most.value))
        self.most.pack(side="left", padx=8)
        self.style = ttk.Button(row, text="Style…", takefocus=0, command=self._style)
        self.style.pack(side="left")
        self.obs_note = ttk.Label(obs, style="Muted.TLabel", wraplength=280, justify="left")
        self.obs_note.pack(anchor="w", pady=(6, 0))
        self.told = ttk.Label(low, style="Muted.TLabel", wraplength=WIDTH, justify="left")
        self.told.pack(anchor="w", pady=(8, 0))
        self.fill()

    # ------------------------------------------------------------ the list
    def events_changed(self):
        if not self._soon:
            self._soon = True
            self.win.after(300, self._later)

    def _later(self):
        self._soon = False
        if self.canvas.winfo_exists():
            self.fill()

    def fill(self):
        c = self.colors
        rows = [(TAB_OF.get(one["kind"], ""), LABELS[one["kind"]], {"cells": [one["user"], one["text"]], "one": one}) for one in self.events.all]
        shown = self.filter.rows(rows)
        for child in self.inside.winfo_children():
            child.destroy()
        if not shown:
            tk.Label(self.inside, text="Nothing here yet." if not self.events.all else "Nothing found.", bg=c["BG"], fg=c["MUTED"],
                     font=("Segoe UI", 10)).pack(anchor="w", pady=10)
        for row in shown[:MOST_ROWS]:
            self._row(row["one"])
        self.win.update_idletasks()
        self._fit()
        self.refresh()

    def _row(self, one):
        c, kind = self.colors, one["kind"]
        row = tk.Frame(self.inside, bg=c["PANEL"])
        row.pack(fill="x", pady=(0, 4))
        tk.Frame(row, bg=COLORS[kind], width=3).pack(side="left", fill="y")
        inside = tk.Frame(row, bg=c["PANEL"], padx=10, pady=5)
        inside.pack(side="left", fill="both", expand=True)
        tk.Label(inside, text=clock(one["at"]), bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9), width=6, anchor="w").pack(side="left")
        tk.Label(inside, text=LABELS[kind], bg=c["PANEL"], fg=COLORS[kind], font=("Segoe UI", 9), width=9, anchor="w").pack(side="left")
        tk.Label(inside, text=one["user"], bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10, "bold"), width=16, anchor="w").pack(side="left")
        ttk.Button(inside, text="Show again", takefocus=0, command=lambda: self._again(one)).pack(side="right")
        if kind == "raid" and one.get("user_id"):
            ttk.Button(inside, text="Shoutout", takefocus=0, command=lambda: self._shoutout(one)).pack(side="right", padx=(0, 6))
        tk.Label(inside, text=one["text"], bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10), anchor="w").pack(side="left", fill="x", expand=True)
        for widget in (row, inside, *inside.winfo_children()):
            widget.bind("<MouseWheel>", self._wheel, add="+")

    def _fit(self):
        self.canvas.itemconfigure(self._inside, width=self.canvas.winfo_width())
        high = self.inside.winfo_reqheight()
        self.canvas.configure(scrollregion=(0, 0, 10, max(high, 1)))
        if high > self.canvas.winfo_height() > 10:
            self.bar.pack(side="right", fill="y", before=self.canvas, padx=(6, 0))
        else:
            self.bar.pack_forget()
            self.canvas.yview_moveto(0)

    def _wheel(self, event):
        if self.inside.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.yview_scroll(int(-event.delta / 120 * 40), "units")
        return "break"

    def _again(self, one):
        self.events.show_again(one)
        self.told.configure(text=f"Shown again: {LABELS[one['kind']]} of {one['user']}.")

    def _shoutout(self, one):
        self.events.shoutout(one, lambda problem: self.told.winfo_exists() and self.told.configure(
            text=problem or f"A shoutout for {one['user']}."))

    def _empty(self):
        if messagebox.askyesno("Empty the list", "Take everything out of the list of events?", parent=self.win):
            self.events.empty()

    # ------------------------------------------------------------ OBS
    def _copy(self):
        self.win.clipboard_clear()
        self.win.clipboard_append(self.link.get())
        self.copy.configure(text="Copied")
        self.win.after(1500, lambda: self.copy.winfo_exists() and self.copy.configure(text="Copy link"))

    def _style(self):
        obs = self.events.obs
        if obs is not None:
            obs.edit_css()

    def refresh(self):
        for name, var in self.ticks.items():
            if var.get() != self.events.rule(name):
                var.set(self.events.rule(name))
        obs = self.events.obs
        link = obs.link if obs is not None else "Turn on the plugin OBS overlay (1.6.0 or newer)"
        if self.link.get() != link:
            self.link.configure(state="normal")
            self.link.delete(0, "end")
            self.link.insert(0, link)
        self.link.configure(state="readonly" if obs is not None else "disabled")
        for button in (self.copy, self.style):
            button.state(["!disabled" if obs is not None else "disabled"])
        self.obs_note.configure(text="Add it in OBS as a Browser source, such as 400 × 300. Its own source and style; it looks like the "
                                     "queue." + (" Seen in OBS now." if obs is not None and obs.watched else ""))


class EventsBlock:
    """In the player's window: the newest ones, as many as fit."""

    def __init__(self, plugin, block):
        self.plugin, self.block, self._now = plugin, block, None
        self._look()

    def _look(self):
        self.draw()
        self.block.after(LOOK, self._look)

    def draw(self):
        frame, c, fonts = self.block.frame, self.plugin.api.colors(), self.plugin.api.fonts()
        wide, high, them = frame.winfo_width(), frame.winfo_height(), self.plugin.event_log.all
        if wide < 40 or high < 10:
            return
        now = (wide, high, self.block.bg, c["FG"], [(one["id"], ago(time.time() - one["at"])) for one in them[:30]])
        if now == self._now:
            return
        self._now, bg = now, self.block.bg
        for child in frame.winfo_children():
            child.destroy()
        if not them:
            tk.Label(frame, text="Nothing happened yet", bg=bg, fg=c["MUTED"], font=fonts["normal"]).pack(anchor="nw")
            return
        used, line = 0, fonts["normal"]
        for one in them[:30]:
            row = tk.Frame(frame, bg=bg)
            row.pack(fill="x", pady=(0, 3))
            tk.Label(row, text="●", bg=bg, fg=COLORS[one["kind"]], font=fonts["small"]).pack(side="left")
            when = tk.Label(row, text=ago(time.time() - one["at"]), bg=bg, fg=c["MUTED"], font=fonts["small"])
            when.pack(side="right")
            row.update_idletasks()
            room = max(20, wide - when.winfo_reqwidth() - 30)
            name = self.block.short(one["user"], fonts["bold"], room * 2 // 3)
            tk.Label(row, text=name, bg=bg, fg=c["FG"], font=fonts["bold"]).pack(side="left", padx=(4, 4))
            row.update_idletasks()
            rest = room - row.winfo_reqwidth() + when.winfo_reqwidth()
            if rest > 30:
                tk.Label(row, text=self.block.short(one["short"], line, rest), bg=bg, fg=c["FG"], font=line).pack(side="left")
            row.update_idletasks()
            used += row.winfo_reqheight() + 3
            if used > high and used > row.winfo_reqheight() + 3:
                row.destroy()
                return
