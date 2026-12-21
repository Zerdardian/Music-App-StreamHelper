"""The tool Polls, in the Tools panel or a window of its own: a poll, a prediction, and how they look in OBS (see polls.py)."""

import time
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageTk

from .editor import Choice
from .polleditor import PollEditor
from .polls import FINAL, LONGEST_ANSWER, MOST, long, percent, problem, total
from .textbox import entry
from .words import POLL

TABS = {"poll": "Poll", "prediction": "Prediction", "obs": "In OBS"}
GAP, BOTH = 32, 700             # pixels: between the two sides, and from what width they're next to each other
PURPLE, RED, ORANGE = "#9b7fe0", "#ff6b6b", "#e0a030"
SIDES = ("#4b8dff", "#f5509b")  # of a prediction with two answers, as on Twitch
TAKES = {30: "30 seconds", 60: "1 minute", 120: "2 minutes", 180: "3 minutes", 300: "5 minutes", 600: "10 minutes", 900: "15 minutes", 1800: "30 minutes"}
KEEP = {5: "5 seconds", 10: "10 seconds", 15: "15 seconds", 30: "30 seconds", 60: "1 minute", 0: "Take it away at once"}
WHERE = {"left": "Left", "center": "In the middle", "right": "Right"}
TICKS = (("show_poll", "Show polls"), ("show_prediction", "Show predictions"), ("votes", "Show the votes while it runs"), ("wait", "Keep a prediction there while I play"))
SAYS = {"poll": (("tell", "text", "Say the result in chat"),),
        "prediction": (("open_on", "open", "Say in chat that it started"), ("closed_on", "closed", "And that it's closed"), ("won_on", "won", "And who won"))}
STEPS = {"open": "1. Viewers choose", "closed": "2. Closed, you play", "won": "3. You tell who won"}
TILE = (158, 66)
DEFAULT_POINTS = 100


class PollTool:
    def __init__(self, plugin, host):
        self.plugin, self.polls, self.api, self.host = plugin, plugin.polls, plugin.api, host
        c, win = self.api.colors(), host.frame
        self.win, self.colors = win, c
        self.tab, self._both, self._soon, self._drawn, self._saved_drawn = "poll", None, False, None, None
        self.drafts = {kind: {"title": "", "answers": ["", ""], "seconds": 120, "points": 0} for kind in ("poll", "prediction")}
        looks = ttk.Style(win)
        looks.configure("Poll.TButton", background=c["TRACK_BG"])
        self.bar = ttk.Scrollbar(win, orient="vertical")
        self.canvas = tk.Canvas(win, bg=c["BG"], highlightthickness=0, width=10, height=10, yscrollincrement=1, yscrollcommand=self.bar.set)
        self.bar.configure(command=self.canvas.yview)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inside = ttk.Frame(self.canvas)
        self._inside = self.canvas.create_window(0, 0, anchor="nw", window=self.inside)
        for widget in (self.inside, self.canvas):
            widget.bind("<Configure>", lambda e: self._fit())
        self.needs = tk.Frame(self.inside, bg=c["PANEL"])
        tk.Frame(self.needs, bg=ORANGE, width=3).pack(side="left", fill="y")
        self.allow = ttk.Button(self.needs, text="Allow…", takefocus=0, command=lambda: self.plugin.twitch is not None and self.plugin.twitch.ask_permission())
        self.allow.pack(side="right", padx=10, pady=8)
        self.needs_text = tk.Label(self.needs, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10), justify="left", anchor="w")
        self.needs_text.pack(side="left", fill="x", expand=True, padx=12, pady=8)
        self.needs_text.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(120, e.width - 6)))
        self.top = ttk.Frame(self.inside)
        self.top.pack(fill="x", pady=(0, 14))
        self.tabs = {}
        for name, text in TABS.items():
            label = self.tabs[name] = tk.Label(self.top, text=text, font=("Segoe UI", 10), padx=12, pady=4, cursor="hand2")
            label.pack(side="left", padx=(0, 5))
            label.bind("<Button-1>", lambda e, name=name: self.show(name))
        self.page = ttk.Frame(self.inside)
        self.page.pack(fill="both", expand=True)
        self.polls.tool = self
        self.show("prediction" if self.polls.running("prediction") is not None and self.polls.running("poll") is None else "poll")

    # ------------------------------------------------------------ for the player (see add_tool)
    def shown(self):
        effects = self.plugin.effects
        if effects is not None:
            effects.use(self, True)         # (for “Add to OBS”)
        self.refresh()

    def hidden(self):
        effects = self.plugin.effects
        if effects is not None:
            effects.use(self, False)

    def closed(self):
        self.hidden()
        if self.polls.tool is self:
            self.polls.tool = None

    # ------------------------------------------------------------ the page
    def show(self, tab):
        self._keep_draft()
        c, self.tab = self.colors, tab
        for name, label in self.tabs.items():
            label.configure(bg=c["TRACK_BG" if name == tab else "PANEL"], fg=c["ACCENT" if name == tab else "FG"])
        for child in self.page.winfo_children():
            child.destroy()
        self.left, self.right = ttk.Frame(self.page), ttk.Frame(self.page)
        self._drawn = self._saved_drawn = self._both = self.told = None
        if tab == "obs":
            self._obs()
        else:
            self._running(tab)
            self._after(tab)
            self._new(tab)
        self._rolls(self.page)
        self._place()
        self.canvas.yview_moveto(0)
        self._draw()

    def _head(self, page, text, top=18):
        label = ttk.Label(page, text=text, style="Section.TLabel")
        label.pack(anchor="w", pady=(top, 6))
        return label

    def _note(self, page, text, top=6):
        label = ttk.Label(page, text=text, style="Muted.TLabel", justify="left")
        label.pack(fill="x", pady=(top, 0))
        label.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(120, e.width - 4)))
        return label

    def _tick(self, page, name, text, does=None):
        var = tk.BooleanVar(self.win, self.polls.rule(name))
        tick = ttk.Checkbutton(page, text=text, variable=var, takefocus=0, command=lambda: self.polls.change_rule(name, bool(var.get())))
        tick.var = var
        return tick

    def _choice(self, page, text, choices, now, changed, unknown=str):
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(8, 0))
        ttk.Label(row, text=text).pack(side="left")
        box = Choice(row, choices, now, 22, lambda: changed(box.value), unknown)
        box.pack(side="right")
        return box

    # ------------------------------------------------------------ the one that's on now
    def _running(self, kind):
        self.steps = ttk.Frame(self.left)
        if kind == "prediction":
            self.steps.pack(fill="x", pady=(0, 10))
            self.step_labels = {}
            for n, (state, text) in enumerate(STEPS.items()):
                self.steps.columnconfigure(n, weight=1, uniform="step")
                label = self.step_labels[state] = tk.Label(self.steps, text=text, font=("Segoe UI", 9), pady=5)
                label.grid(row=0, column=n, sticky="ew", padx=(0, 4 if n < 2 else 0))
        self.now_head = self._head(self.left, "RUNNING NOW", 0)
        self.box = tk.Frame(self.left, bg=self.colors["PANEL"], padx=15, pady=12)
        self.box.pack(fill="x")

    def _draw_running(self, kind):
        c, one = self.colors, self.polls.now[kind]
        if kind == "prediction":
            state = one["state"] if one is not None else ""
            for name, label in self.step_labels.items():
                label.configure(bg=c["TRACK_BG" if name == state else "PANEL"], fg=c["ACCENT" if name == state else "MUTED"])
        self.now_head.configure(text="THE LAST ONE" if one is not None and one["state"] in FINAL else "RUNNING NOW")
        drawn = kind, one and (one["id"], one["state"], len(one["answers"])), kind in self.polls.starting
        if drawn != self._drawn:
            self._drawn = drawn
            for child in self.box.winfo_children():
                child.destroy()
            self.rows, self.time = [], None
            if one is None:
                text = "Twitch is asked to start it…" if kind in self.polls.starting else f"There's no {kind} now. One that you or a mod starts on Twitch itself shows up here too."
                label = tk.Label(self.box, text=text, bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 10), justify="left", anchor="w")
                label.pack(fill="x")
                label.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(120, e.width - 4)))
            else:
                self._build_running(kind, one)
            self._rolls(self.box)
        if one is None:
            return
        votes = total(one)
        for answer, (bar, part, many) in zip(one["answers"], self.rows):
            share = answer["votes"] / votes if votes else 0
            if bar is not None:
                bar.place_configure(relwidth=share)
            part.configure(text=f"{percent(one, answer)}%")
            many.configure(text=f"{answer['votes']:,} points\n{answer['viewers']:,} viewer{'s' * (answer['viewers'] != 1)}" if bar is None else
                           f"{answer['votes']:,} {'vote' if kind == 'poll' else 'point'}{'s' * (answer['votes'] != 1)}")
        self.time_passed()

    def _build_running(self, kind, one):
        c, bg, state = self.colors, self.colors["PANEL"], one["state"]
        head = tk.Frame(self.box, bg=bg)
        head.pack(fill="x", pady=(0, 6))
        self.time = tk.Label(head, bg=bg, fg=c["ACCENT"], font=("Segoe UI", 11))
        self.time.pack(side="right", anchor="n")
        title = tk.Label(head, text=one["title"], bg=bg, fg=c["FG"], font=("Segoe UI", 11, "bold"), justify="left", anchor="w")
        title.pack(side="left", fill="x", expand=True)
        title.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(80, e.width - 4)))
        two = kind == "prediction" and len(one["answers"]) == 2
        sides = tk.Frame(self.box, bg=bg)
        sides.pack(fill="x")
        for n, answer in enumerate(one["answers"]):
            won = answer["id"] in one["wins"]
            name, bold = ("✓ " if won else "") + answer["title"], ("Segoe UI", 10, "bold") if won else ("Segoe UI", 10)
            if two:
                sides.columnconfigure(n, weight=1, uniform="side")
                card = tk.Frame(sides, bg=c["BG"])
                card.grid(row=0, column=n, sticky="nsew", padx=(0, 5) if not n else (5, 0))
                tk.Frame(card, bg=SIDES[n], height=3).pack(fill="x")
                tk.Label(card, text=name, bg=c["BG"], fg=c["FG"], font=bold, anchor="w").pack(fill="x", padx=12, pady=(8, 0))
                part = tk.Label(card, bg=c["BG"], fg=SIDES[n], font=("Segoe UI", 17, "bold"), anchor="w")
                part.pack(fill="x", padx=12)
                many = tk.Label(card, bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9), justify="left", anchor="w")
                many.pack(fill="x", padx=12, pady=(0, 9))
                self.rows.append((None, part, many))
                continue
            row = tk.Frame(sides, bg=bg)
            row.pack(fill="x", pady=(6, 2))
            if kind == "prediction" and state == "closed":
                self._button(row, "It won", lambda answer=answer: self._won(one, answer)).pack(side="right", padx=(10, 0))
            tk.Label(row, text=name, bg=bg, fg=c["FG"], font=bold, anchor="w").pack(side="left")
            part = tk.Label(row, bg=bg, fg=c["FG"], font=("Segoe UI", 10, "bold"), width=5, anchor="e")
            part.pack(side="right")
            many = tk.Label(row, bg=bg, fg=c["MUTED"], font=("Segoe UI", 10))
            many.pack(side="right")
            track = tk.Frame(sides, bg=c["TRACK_BG"], height=8)
            track.pack(fill="x")
            bar = tk.Frame(track, bg=PURPLE)
            bar.place(x=0, y=0, relheight=1, relwidth=0)
            self.rows.append((bar, part, many))
        if state in FINAL:
            if state in ("back", "gone"):
                tk.Label(self.box, text="Everybody got their points back." if state == "back" else "It was thrown away.", bg=bg, fg=c["MUTED"], font=("Segoe UI", 9)).pack(
                    anchor="w", pady=(8, 0))
            return
        if kind == "prediction" and state == "closed":
            tk.Label(self.box, text="WHAT HAPPENED?", bg=bg, fg=c["MUTED"], font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(12, 0))
        row = tk.Frame(self.box, bg=bg)
        row.pack(fill="x", pady=(10 if state == "open" else 5, 0))
        if kind == "poll":
            self._button(row, "Stop now", lambda: self._end("poll", "stop")).pack(side="left")
            self._button(row, "Throw it away…", self._throw).pack(side="left", padx=8)
            return
        if state == "open":
            self._button(row, "Close it now", lambda: self._end("prediction", "close")).pack(side="left")
        elif two:
            for answer in one["answers"]:
                self._button(row, f"“{answer['title'][:14]}” won", lambda answer=answer: self._won(one, answer), "Accent.TButton").pack(side="left", padx=(0, 7))
            row = tk.Frame(self.box, bg=bg)
            row.pack(fill="x", pady=(7, 0))
        self._button(row, "Give the points back…", lambda: self._back(one)).pack(side="right" if state == "open" else "left")

    @staticmethod
    def _button(row, text, does, style="Poll.TButton"):
        return ttk.Button(row, text=text, style=style, takefocus=0, command=does)

    def _end(self, kind, how, winner=""):
        self.polls.end(kind, how, winner, self._say)

    def _throw(self):
        if messagebox.askyesno("Throw it away", "End the poll and show nobody how it ended, also not on Twitch?", parent=self.win):
            self._end("poll", "gone")

    def _won(self, one, answer):
        if messagebox.askyesno("Who won?", f"Are you sure? “{answer['title']}” won, and Twitch pays the points right away. That can't be undone.", parent=self.win):
            self._end("prediction", "won", answer["id"])

    def _back(self, one):
        if messagebox.askyesno("Give the points back", f"Stop “{one['title']}”, and give everybody their channel points back?", parent=self.win):
            self._end("prediction", "back")

    # ------------------------------------------------------------ what happens with it
    def _after(self, kind):
        c = self.colors
        self._head(self.left, "WHEN IT'S OVER" if kind == "poll" else "IN CHAT")
        for tick, name, text in SAYS[kind]:
            self._tick(self.left, tick, text).pack(anchor="w")
            box = entry(c, self.left, self.polls.rule(name))
            box.pack(fill="x", ipady=4, pady=(3, 8))
            self.api.field_menu(box, self.words(kind, name))
            for event in ("<FocusOut>", "<Return>", "<Destroy>"):
                box.bind(event, lambda e, box=box, name=name: self._text(name, box), add="+")
            box.last = box.get()
            box.bind("<KeyRelease>", lambda e: setattr(e.widget, "last", e.widget.get()), add="+")
        item = self.polls.item(kind)
        row = ttk.Frame(self.left)
        row.pack(fill="x", pady=(2, 0))
        self.also = tk.BooleanVar(self.win, item["on"] and bool(item["do"]))
        ttk.Checkbutton(row, text="Do something with it" if kind == "poll" else "Do something when somebody won", variable=self.also, takefocus=0,
                        command=lambda: self._also(kind)).pack(side="left")
        self.more = ttk.Button(row, text="Change…" if item["do"] else "Add…", takefocus=0, command=lambda: self._edit(kind))
        self.more.pack(side="right")
        self._head(self.left, "IN CHAT, BY MODS AND YOU" if kind == "poll" else "BY MODS AND YOU")
        name = self.plugin.ours.name
        self._note(self.left, f"{name('poll')} Which game next? | Celeste | Mario Kart World\n{name('endpoll')}" if kind == "poll" else
                   f"{name('predict')} Do we win? | Yes | No\n{name('predict')} close,  {name('predict')} won 1,  {name('predict')} back", 0)

    @staticmethod
    def words(kind, name):
        them = dict(POLL)
        if kind == "poll":
            return [(word, them[word]) for word in ("poll", "winner", "percent", "votes")]
        return [("poll", them["poll"]), *([("minutes", "how long they can choose")] if name == "open" else [
            (word, them[word]) for word in ("winner", "percent", "points", "viewers")])]

    def _text(self, name, box):
        text = " ".join(getattr(box, "last", "").split())[:400]
        if text and text != self.polls.rule(name):
            self.polls.change_rule(name, text)

    def _also(self, kind):
        item = self.polls.item(kind)
        item["on"] = bool(self.also.get())
        if item["on"] and not item["do"]:
            self._edit(kind)
        self.plugin.changed()

    def _edit(self, kind):
        PollEditor(self.plugin, self.win.winfo_toplevel(), kind, self._edited)

    def _edited(self):
        if self.win.winfo_exists() and self.tab in self.drafts:
            item = self.polls.item(self.tab)
            self.also.set(item["on"] and bool(item["do"]))
            self.more.configure(text="Change…" if item["do"] else "Add…")

    # ------------------------------------------------------------ a new one
    def _new(self, kind):
        draft = self.drafts[kind]
        self._head(self.right, f"A NEW {kind.upper()}", 0)
        self.question = entry(self.colors, self.right, draft["title"])
        self.question.pack(fill="x", ipady=5)
        self._hint(self.question, "The question")
        self.lines = ttk.Frame(self.right)
        self.lines.pack(fill="x")
        self.answers = []
        for text in draft["answers"]:
            self._answer(text)
        self.another = ttk.Button(self.right, text="+ An answer", takefocus=0, command=lambda: self._answer("", True))
        self.another.pack(anchor="w", pady=(6, 0))
        self.takes = self._choice(self.right, "Takes" if kind == "poll" else "Viewers can choose for", TAKES, draft["seconds"], lambda value: None, long)
        self.paid = tk.BooleanVar(self.win, bool(draft["points"]))
        self.points = None
        if kind == "poll":
            row = ttk.Frame(self.right)
            row.pack(fill="x", pady=(8, 0))
            ttk.Checkbutton(row, text="More votes for channel points", variable=self.paid, takefocus=0, command=self._points).pack(side="left")
            self.each = ttk.Label(row, text="for each")
            self.points = entry(self.colors, row, str(draft["points"] or DEFAULT_POINTS), 7)
            self._points()
        row = ttk.Frame(self.right)
        row.pack(fill="x", pady=(10, 0))
        self.start = ttk.Button(row, text="Start", style="Accent.TButton", takefocus=0, command=self._start)
        self.start.pack(side="left")
        ttk.Button(row, text="Save for later", takefocus=0, command=self._save).pack(side="left", padx=8)
        self.told = self._note(self.right, "", 4)
        self.saved_head = self._head(self.right, "SAVED", 12)
        self.saved = ttk.Frame(self.right)
        self.saved.pack(fill="x")
        self._note(self.right, f"It's a real Twitch poll, so viewers vote with a click. Twitch allows 2 to {MOST['poll']} answers of at most {LONGEST_ANSWER} letters, and one poll at a "
                   "time." if kind == "poll" else "Forgotten? After 24 hours Twitch gives all points back. If you end your stream while one is open, the player reminds you.", 10)
        self._refit_answers()

    def _points(self):
        if self.paid.get():
            self.points.pack(side="right", ipady=2)
            self.each.pack(side="right", padx=8)
        else:
            self.points.pack_forget()
            self.each.pack_forget()

    def _answer(self, text, focus=False):
        row = ttk.Frame(self.lines)
        row.pack(fill="x", pady=(5, 0))
        gone = tk.Label(row, text="✕", bg=self.colors["BG"], fg=self.colors["MUTED"], font=("Segoe UI", 10), cursor="hand2", padx=6)
        gone.pack(side="right")
        box = entry(self.colors, row, text)
        box.pack(side="left", fill="x", expand=True, ipady=5)
        self._hint(box, "An answer")
        one = row, box
        gone.bind("<Button-1>", lambda e: self._take_out(one))
        box.bind("<Return>", lambda e: self._next(one))
        self.answers.append(one)
        self._rolls(row)
        if focus:
            box.focus_set()
            self._refit_answers()

    def _hint(self, box, text):
        """What to type, as long as nothing is there."""
        hint = tk.Label(box, text=text, bg=self.colors["PANEL"], fg=self.colors["MUTED"], font=("Segoe UI", 10), cursor="xterm", padx=0, pady=0)

        def show(event=None):
            if not box.winfo_exists():
                return
            if box.get():
                hint.place_forget()
            else:
                hint.place(x=6, rely=.5, anchor="w")
        hint.bind("<Button-1>", lambda e: box.focus_set())
        typed = box.register(lambda: (box.after_idle(show), True)[1])
        box.configure(validate="key", validatecommand=typed)            # (also for a paste)
        show()

    def _next(self, one):
        """Enter goes to the next answer, and makes one after the last."""
        at = self.answers.index(one) + 1
        if at < len(self.answers):
            self.answers[at][1].focus_set()
        elif one[1].get().strip() and len(self.answers) < MOST[self.tab]:
            self._answer("", True)

    def _take_out(self, one):
        if len(self.answers) > 2:
            self.answers.remove(one)
            one[0].destroy()
        else:
            one[0].destroy()
            self.answers.remove(one)
            self._answer("")
        self._refit_answers()

    def _refit_answers(self):
        self.another.state(["disabled" if len(self.answers) >= MOST[self.tab] else "!disabled"])

    def _draft(self):
        digits = "".join(c for c in self.points.get() if c in "0123456789")[:7] if self.points is not None and self.paid.get() else ""
        return {"title": " ".join(self.question.get().split()), "answers": [" ".join(box.get().split()) for _, box in self.answers], "seconds": self.takes.value,
                "points": int(digits or 0)}

    def _keep_draft(self):
        """(It's still there after looking at another tab.)"""
        if self.tab in self.drafts and getattr(self, "question", None) is not None and self.question.winfo_exists():
            self.drafts[self.tab] = self._draft()

    def _say(self, why):
        if self.told is not None and self.told.winfo_exists():
            self.told.configure(text=why, foreground=RED if why else self.colors["MUTED"])

    def _start(self):
        kind, now = self.tab, self._draft()

        def done(why):
            self._say(why)
            if not why:
                self._clear(kind)
        self._say("")
        self.polls.start(kind, now["title"], now["answers"], now["seconds"], now["points"], done)

    def _save(self):
        kind, now = self.tab, self._draft()
        answers = [answer for answer in now["answers"] if answer]
        why = problem(kind, now["title"], answers)
        self._say(why)
        if not why:
            self.polls.save(kind, now["title"], answers, now["seconds"], now["points"])
            self._clear(kind)

    def _clear(self, kind):
        self.drafts[kind] = {"title": "", "answers": ["", ""], "seconds": 120, "points": 0}
        if self.tab == kind and self.win.winfo_exists():
            self.question = None
            self.show(kind)

    def _draw_saved(self, kind):
        them, busy = self.polls.of(kind), self.polls.running(kind) is not None or kind in self.polls.starting
        self.start.state(["disabled" if busy else "!disabled"])
        drawn = busy, [dict(one) for one in them]
        if drawn == self._saved_drawn:
            return
        self._saved_drawn, c = drawn, self.colors
        for child in self.saved.winfo_children():
            child.destroy()
        if not them:
            self._note(self.saved, "Nothing yet. A saved one starts with one click, or with a command, reward or timer of yours: Add… › Polls.", 0)
        for one in them:
            card = tk.Frame(self.saved, bg=c["PANEL"], padx=12, pady=6)
            card.pack(fill="x", pady=(0, 5))
            gone = tk.Label(card, text="✕", bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 10), cursor="hand2", padx=4)
            gone.pack(side="right", padx=(6, 0))
            gone.bind("<Button-1>", lambda e, one=one: self._forget(one))
            start = self._button(card, "Start", lambda one=one: self.polls.start_saved(one, self._say))
            start.state(["disabled" if busy else "!disabled"])
            start.pack(side="right")
            names = ", ".join(one["answers"])
            about = (names if len(names) <= 30 else f"{len(one['answers'])} answers") + f" · {long(one['seconds'])}" + (f" · {one['points']} points for more votes" if one["points"] else "")
            words = tk.Frame(card, bg=c["PANEL"], cursor="hand2")
            words.pack(side="left", fill="x", expand=True)
            for text, font, color in ((one["title"], ("Segoe UI", 10), c["FG"]), (about, ("Segoe UI", 9), c["MUTED"])):
                label = tk.Label(words, text=text, bg=c["PANEL"], fg=color, font=font, anchor="w", width=10)
                label.pack(fill="x")
                label.bind("<Button-1>", lambda e, one=one: self._open(one))
        self._rolls(self.saved)

    def _open(self, one):
        """Put a saved one in the boxes, to change it."""
        self.drafts[one["kind"]] = {**{key: one[key] for key in ("title", "seconds", "points")}, "answers": list(one["answers"])}
        self.question = None
        self.show(one["kind"])

    def _forget(self, one):
        if messagebox.askyesno("Remove it", f"Remove “{one['title']}” from the saved ones?", parent=self.win):
            self.polls.forget(one)

    # ------------------------------------------------------------ in OBS
    def _obs(self):
        c, obs = self.colors, self.polls.obs
        self.tiles = {}
        self._head(self.left, "LOOK", 0)
        grid = tk.Frame(self.left, bg=c["BG"])
        grid.pack(anchor="w")
        for n, (look, (name, file)) in enumerate(getattr(obs, "looks", {}).items()):
            tile = tk.Frame(grid, bg=c["PANEL"], highlightthickness=2, highlightbackground=c["PANEL"], cursor="hand2")
            tile.grid(row=n // 2, column=n % 2, padx=(0, 7), pady=(0, 7))
            try:
                with Image.open(file) as image:
                    tile.image = ImageTk.PhotoImage(image.convert("RGB").resize(TILE, Image.LANCZOS), master=self.win)
            except OSError:
                tile.image = ""
            picture = tk.Label(tile, image=tile.image, bd=0)
            picture.pack()
            title = tk.Label(tile, text=name, bg=c["PANEL"], font=("Segoe UI", 9), anchor="w")
            title.pack(fill="x", padx=6, pady=(1, 2))
            for part in (tile, picture, title):
                part.bind("<Button-1>", lambda e, look=look: self.polls.change_rule("look", look))
            self.tiles[look] = tile, title
        if obs is None:
            self._note(self.left, "Turn on the plugin OBS overlay (1.6.0 or newer) to show them on your stream.", 0)
        self._note(self.left, "Without a poll or prediction there's nothing to see. ?look= and ?style= after the link work too.")
        self._head(self.right, "THE SOURCE IN OBS", 0)
        if obs is not None:
            self._choice(self.right, "Style", obs.styles, obs.style if obs.style in obs.styles else "", lambda sid: setattr(obs, "style", sid))
        self._choice(self.right, "Side", WHERE, self.polls.rule("side"), lambda value: self.polls.change_rule("side", value))
        self._choice(self.right, "How it ended stays for", KEEP, self.polls.rule("keep"), lambda value: self.polls.change_rule("keep", value), long)
        for n, (name, text) in enumerate(TICKS):
            self._tick(self.right, name, text).pack(anchor="w", pady=(10 if not n else 4, 0))
        row = ttk.Frame(self.right)
        row.pack(fill="x", pady=(12, 0))
        self.copy = ttk.Button(row, text="Copy the link", takefocus=0, command=self._copy)
        for button, does in ((ttk.Button(row, text="Add to OBS", style="Accent.TButton", takefocus=0), self._add), (self.copy, self._copy),
                             (ttk.Button(row, text="CSS…", takefocus=0), lambda: obs.edit_css())):
            button.configure(command=does)
            button.state(["!disabled" if obs is not None else "disabled"])
            button.pack(side="left", padx=(0, 8))
        self.told = self._note(self.right, "", 6)
        self.told.configure(text="“Add to OBS” puts it in the scene that's on now in OBS.")

    def _copy(self):
        obs = self.polls.obs
        if obs is not None:
            self.win.clipboard_clear()
            self.win.clipboard_append(obs.link)
            self.copy.configure(text="Copied")
            self.win.after(1500, lambda: self.copy.winfo_exists() and self.copy.configure(text="Copy the link"))

    def _add(self):
        def done(why):
            self._say(why)
            if not why and self.tab == "obs":
                self.told.configure(text="It's in OBS now, in the scene that's on. Drag it to where you like it.")
        self.polls.add_to_obs(done)

    # ------------------------------------------------------------ how it fits
    def _place(self):
        wide = self.canvas.winfo_width()
        both = wide >= BOTH
        if both != self._both and wide > 50:
            self._both = both
            self.left.grid(row=0, column=0, sticky="new")
            self.right.grid(row=0 if both else 1, column=1 if both else 0, sticky="new", padx=(GAP, 0) if both else 0, pady=0 if both else (20, 0))
            self.page.columnconfigure(0, weight=1, uniform="half" if both else "")
            self.page.columnconfigure(1, weight=1 if both else 0, uniform="half" if both else "")

    def _fit(self):
        wide, high = self.canvas.winfo_width(), self.inside.winfo_reqheight()
        self._place()
        self.canvas.itemconfigure(self._inside, width=wide)
        self.canvas.configure(scrollregion=(0, 0, 10, max(high, 1)))
        if high > self.canvas.winfo_height() > 10:
            self.bar.pack(side="right", fill="y", before=self.canvas, padx=(8, 0))
        else:
            self.bar.pack_forget()
            self.canvas.yview_moveto(0)

    def _wheel(self, event):
        if self.inside.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.yview_scroll(int(-event.delta / 120 * 40), "units")
        return "break"

    def _rolls(self, widget):
        widget.bind("<MouseWheel>", self._wheel)
        for child in widget.winfo_children():
            self._rolls(child)

    # ------------------------------------------------------------ now
    def refresh(self):
        if not self._soon and self.win.winfo_exists():
            self._soon = True
            self.win.after(60, self._draw)

    def _draw(self):
        self._soon = False
        if not self.win.winfo_exists():
            return
        twitch, kinds = self.plugin.twitch, [kind for kind in ("poll", "prediction") if not self.polls.can(kind)]
        if kinds:
            text = "Turn on the plugin Twitch (1.8.0 or newer) for polls and predictions." if self.polls.channel is None else twitch.allowing or \
                f"Twitch still has to allow {' and '.join(kind + 's' for kind in kinds)}. They're only for Affiliates and Partners."
            self.needs_text.configure(text=text)
            self.allow.state(["!disabled" if self.polls.channel is not None else "disabled"])
            self.allow.configure(text="Open it again" if twitch is not None and twitch.allowing else "Allow…")
            self.needs.pack(fill="x", pady=(0, 12), before=self.top)
        else:
            self.needs.pack_forget()
        if self.tab == "obs":
            now = self.polls.rule("look")
            for look, (tile, title) in self.tiles.items():
                tile.configure(highlightbackground=self.colors["ACCENT" if look == now else "PANEL"])
                title.configure(fg=self.colors["ACCENT" if look == now else "FG"])
        else:
            self._draw_running(self.tab)
            self._draw_saved(self.tab)

    def time_passed(self):
        """(Each second.)"""
        one = self.polls.now.get(self.tab)
        if one is None or self._drawn is None or self.time is None or not self.time.winfo_exists():
            return
        left = max(0, round(one["ends"] - time.time()))
        self.time.configure(text=f"{left // 60}:{left % 60:02}" if one["state"] == "open" else {"closed": "Closed", "gone": "", "back": ""}.get(one["state"], "Over"))
