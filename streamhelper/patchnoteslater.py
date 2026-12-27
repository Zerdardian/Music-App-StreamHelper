"""Post later… (Settings › Patch notes): plan the patch notes for a day and a time, such as just before the stream (see
PatchNotes.plan_post())."""

import re
import time
import tkinter as tk
from datetime import datetime, timedelta
from tkinter import ttk

from .editor import Choice
from .patchnotes import DAYS, LATE
from .textbox import entry

AHEAD = 28                      # days that can be chosen
CLOCK = re.compile(r"\s*(\d{1,2})[:.h]?(\d{2})?\s*")


def day_name(day, today):
    gap = (day - today).days
    named = f"{DAYS[day.weekday()]} {day.day} {day:%B}"
    return {0: f"Today · {named}", 1: f"Tomorrow · {named}"}.get(gap, named)


class PlanWindow:
    def __init__(self, page):
        self.page, self.notes = page, page.notes
        c = self.colors = page.colors
        plan = self.notes.plan()
        win = self.win = page.plugin.api.open_window("Post later", "470x430")
        win.resizable(False, False)
        box = tk.Frame(win, bg=c["BG"], padx=18, pady=12)
        box.pack(fill="both", expand=True)
        today = datetime.now().date()
        self.days = {(today + timedelta(days=n)).isoformat(): day_name(today + timedelta(days=n), today) for n in range(AHEAD)}
        when = datetime.fromtimestamp(plan["at"]) if plan else None
        chosen = when.date().isoformat() if when and when.date().isoformat() in self.days else today.isoformat()
        label = lambda parent, text: tk.Label(parent, text=text, bg=c["BG"], fg=c["FG"], font=("Segoe UI", 10), width=6, anchor="w")
        row = tk.Frame(box, bg=c["BG"])
        row.pack(fill="x")
        label(row, "Day").pack(side="left")
        self.day = Choice(row, self.days, chosen, 30)
        self.day.pack(side="left")
        row = tk.Frame(box, bg=c["BG"])
        row.pack(fill="x", pady=(8, 0))
        label(row, "Time").pack(side="left")
        self.clock = entry(c, row, f"{when:%H:%M}" if when else "18:00", 8)
        self.clock.pack(side="left", ipady=3)
        tk.Label(row, text="such as 18:00", bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9)).pack(side="left", padx=8)

        head = lambda text: tk.Label(box, text=text, bg=c["BG"], fg=c["FG"], font=("Segoe UI Semibold", 10)).pack(anchor="w", pady=(14, 2))
        radio = lambda var, value, text: ttk.Radiobutton(box, text=text, variable=var, value=value, takefocus=0).pack(anchor="w", pady=1)
        muted = lambda text: tk.Label(box, text=text, bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9)).pack(anchor="w", padx=(22, 0))
        head("What gets posted")
        self.what = tk.StringVar(win, plan["what"] if plan else "then")
        radio(self.what, "then", "The list as it is then, with what's new by that time")
        muted("new lines are added up to the minute it posts")
        self.now_button = ttk.Radiobutton(box, text="Only what's in the list now", variable=self.what, value="now", takefocus=0)
        self.now_button.pack(anchor="w", pady=1)
        head("If the player isn't running then")
        self.late = tk.StringVar(win, plan["late"] if plan else "post")
        radio(self.late, "post", f"Post as soon as it starts (up to {LATE // 3600} hours late)")
        radio(self.late, "ask", "Ask me when it starts")
        self.weekly = tk.BooleanVar(win, bool(plan and plan["weekly"]))
        ttk.Checkbutton(box, text="Every week on this day and time, only when there's something new", variable=self.weekly, takefocus=0,
                        command=self._weekly).pack(anchor="w", pady=(10, 0))
        muted("a weekly patch notes day (always with what's new by then)")
        self._weekly()

        bottom = tk.Frame(win, bg=c["BG"], padx=18, pady=12)
        bottom.pack(side="bottom", fill="x")
        self.told = tk.Label(bottom, bg=c["BG"], fg="#e0a030", font=("Segoe UI", 9), wraplength=250, justify="left")
        self.told.pack(side="left")
        ttk.Button(bottom, text="Plan it", style="Accent.TButton", takefocus=0, command=self._plan).pack(side="right")
        ttk.Button(bottom, text="Cancel", takefocus=0, command=win.destroy).pack(side="right", padx=8)
        bottom.pack_forget()
        bottom.pack(side="bottom", fill="x", before=box)

    def _weekly(self):
        if self.weekly.get():
            self.what.set("then")
            self.now_button.state(["disabled"])
        else:
            self.now_button.state(["!disabled"])

    def moment(self):
        """time.time() of the chosen day and time, or None."""
        found = CLOCK.fullmatch(self.clock.get())
        if found is None:
            return None
        hour, minute = int(found[1]), int(found[2] or 0)
        if hour > 23 or minute > 59:
            return None
        day = datetime.fromisoformat(self.day.value)
        return time.mktime(day.replace(hour=hour, minute=minute).timetuple())

    def _plan(self):
        at = self.moment()
        if at is None:
            self.told.configure(text="Type a time such as 18:00.")
            return
        problem = self.notes.plan_post(at, self.what.get(), self.late.get(), self.weekly.get())
        if problem:
            self.told.configure(text=problem)
            return
        self.win.destroy()
        self.page.show_plan()
