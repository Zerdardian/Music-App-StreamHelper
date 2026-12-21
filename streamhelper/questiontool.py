"""The tool Questions, in the Tools panel or a window of its own (see questions.py)."""

import time
import tkinter as tk
from tkinter import messagebox, ttk

from .chatlog import GOLD, readable
from .chatview import blend
from .editor import Choice
from .questions import EACH, ORDERS

SIDE, BOTH = 280, 720           # pixels: the width of the right side, and from what width it's next to the rest
MOST_SHOWN = 60


class QuestionTool:
    def __init__(self, plugin, host):
        self.plugin, self.questions, self.api, self.host = plugin, plugin.questions, plugin.api, host
        self._soon, self._both, self._drawn, self._done = False, None, None, False
        c, win = self.api.colors(), host.frame
        self.win, self.colors = win, c
        self.dark = sum(int(c["BG"][n:n + 2], 16) for n in (1, 3, 5)) < 384
        self.main, self.side = ttk.Frame(win), ttk.Frame(win, width=SIDE)
        win.columnconfigure(0, weight=1)
        win.rowconfigure(0, weight=1)
        row = ttk.Frame(self.main)
        row.pack(fill="x", pady=(0, 10))
        self.ticks = {}
        self._tick(row, "open", "Questions are open").pack(side="left")
        self.empty = ttk.Button(row, text="Empty the list…", takefocus=0, command=self._empty)
        self.empty.pack(side="right")
        self.next = ttk.Button(row, text="Next one, at random", takefocus=0, command=self.questions.next)
        self.next.pack(side="right", padx=8)
        self.bar = ttk.Scrollbar(self.main, orient="vertical")
        self.canvas = tk.Canvas(self.main, bg=c["BG"], highlightthickness=0, width=10, height=10, yscrollincrement=1, yscrollcommand=self.bar.set)
        self.bar.configure(command=self.canvas.yview)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inside = tk.Frame(self.canvas, bg=c["BG"])
        self._inside = self.canvas.create_window(0, 0, anchor="nw", window=self.inside)
        for widget in (self.inside, self.canvas):
            widget.bind("<Configure>", lambda e: self._fit())
        self._sides()
        win.bind("<Configure>", lambda e: e.widget is win and self._place())
        self.questions.tool = self
        self._draw()

    # ------------------------------------------------------------ for the player (see add_tool)
    def shown(self):
        self.refresh()

    def closed(self):
        if self.questions.tool is self:
            self.questions.tool = None

    # ------------------------------------------------------------ the right side
    def _tick(self, parent, name, text):
        var = self.ticks[name] = tk.BooleanVar(self.win, self.questions.rule(name))
        return ttk.Checkbutton(parent, text=text, variable=var, takefocus=0, command=lambda: self.questions.change_rule(name, bool(var.get())))

    def _sides(self):
        side = self.side
        ttk.Label(side, text="IN OBS", style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        self.about = ttk.Label(side, style="Muted.TLabel", wraplength=SIDE - 4, justify="left")
        self.about.pack(anchor="w")
        self.copy = ttk.Button(side, text="Copy its link", takefocus=0, command=self._copy)
        self.copy.pack(anchor="w", pady=(8, 0))
        ttk.Label(side, text="HOW", style="Section.TLabel").pack(anchor="w", pady=(18, 6))
        self.choices = {}
        for name, text, choices in (("each", "Each viewer can have", EACH), ("order", "Order", ORDERS)):
            row = ttk.Frame(side)
            row.pack(fill="x", pady=(0, 6))
            ttk.Label(row, text=text).pack(side="left")
            box = self.choices[name] = Choice(row, choices, self.questions.rule(name), 18, lambda name=name: self.questions.change_rule(name, self.choices[name].value))
            box.pack(side="right")
        self._tick(side, "close", "Close them when the stream ends").pack(anchor="w", pady=(2, 4))
        self._tick(side, "keep", "Keep the list for the next stream").pack(anchor="w")
        self.how = ttk.Label(side, style="Muted.TLabel", wraplength=SIDE - 4, justify="left")
        self.how.pack(anchor="w", pady=(10, 0))

    def _copy(self):
        obs = self.plugin.chat_log.obs
        if obs is not None:
            self.win.clipboard_clear()
            self.win.clipboard_append(obs.one_link)
            self.copy.configure(text="Copied")
            self.win.after(1500, lambda: self.copy.winfo_exists() and self.copy.configure(text="Copy its link"))

    def _place(self):
        wide = self.win.winfo_width()
        both = wide >= BOTH
        if both != self._both and wide > 50:
            self._both = both
            self.main.grid(row=0, column=0, sticky="nsew")
            self.side.grid(row=0 if both else 1, column=1 if both else 0, sticky="nw" if both else "ew", padx=(28, 0) if both else 0, pady=0 if both else (14, 0))
            self.win.columnconfigure(1, minsize=SIDE + 28 if both else 0)

    # ------------------------------------------------------------ the list
    def _fit(self):
        wide, high = self.canvas.winfo_width(), self.inside.winfo_reqheight()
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

    def refresh(self):
        if not self._soon and self.win.winfo_exists():
            self._soon = True
            self.win.after(60, self._draw)

    def _empty(self):
        n = len(self.questions.all)
        if n and messagebox.askyesno("Empty the list", f"Take all {n} questions out of the list, also the answered ones?" if n > 1 else "Take the question out of the list?",
                                     parent=self.win):
            self.questions.empty()

    def _draw(self):
        self._soon = False
        if not self.win.winfo_exists():
            return
        questions, c = self.questions, self.colors
        for name, var in self.ticks.items():
            if var.get() != questions.rule(name):
                var.set(questions.rule(name))
        obs = self.plugin.chat_log.obs
        self.about.configure(text="Turn on the plugin OBS overlay to show one on your stream." if obs is None else
                             "It uses the source “One message, large” of the chat." + ("" if obs.one_watched else " That isn't in the scene that's on in OBS now."))
        self.copy.state(["!disabled" if obs is not None else "disabled"])
        name = self.plugin.ours.name("ask")
        self.how.configure(text=(f"Viewers type {name} and their question." if self.plugin.ours.is_on("ask") else f"{name} is off: see the page Commands.") +
                           " Would you rather have it for points? “Put it in the question list” is under Add… › Chat, for a reward of your own.\n\n"
                           "AutoMod and your own rules look at a question first, and a timeout takes theirs away.")
        waiting, answered, now = questions.waiting[:MOST_SHOWN], questions.answered[:MOST_SHOWN], questions.on_stream
        self.next.state(["!disabled" if any(one is not now for one in waiting) else "disabled"])
        self.empty.state(["!disabled" if questions.all else "disabled"])
        drawn = self._done, questions.rule("open"), now and now["id"], [(one["id"], one["done"]) for one in waiting + answered]
        if drawn == self._drawn:
            return
        self._drawn = drawn
        for child in self.inside.winfo_children():
            child.destroy()
        if not waiting:
            tk.Label(self.inside, text="No questions now." if questions.rule("open") else "Questions are closed, and there are none in the list.", bg=c["BG"], fg=c["MUTED"],
                     font=("Segoe UI", 10)).pack(anchor="w", pady=(0, 6))
        for one in waiting:
            self._card(one, one is now)
        if answered:
            more = tk.Label(self.inside, text=f"ANSWERED: {len(questions.answered)}  {'▾' if self._done else '▸'}", bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9), cursor="hand2")
            more.pack(anchor="w", pady=(4, 6))
            more.bind("<Button-1>", lambda e: self._show_done())
            for one in answered if self._done else ():
                self._card(one, one is now)
        self._rolls(self.inside)
        self.win.update_idletasks()
        self._fit()

    def _show_done(self):
        self._done = not self._done
        self._draw()

    def _card(self, one, on):
        c, questions, log = self.colors, self.questions, self.plugin.chat_log
        bg = blend(c["PANEL"], GOLD, .12) if on else c["PANEL"]
        card = tk.Frame(self.inside, bg=bg)
        card.pack(fill="x", pady=(0, 6))
        tk.Frame(card, bg=GOLD if on else c["TRACK_BG"], width=3).pack(side="left", fill="y")
        inside = tk.Frame(card, bg=bg, padx=13, pady=8)
        inside.pack(side="left", fill="both", expand=True)
        head = tk.Frame(inside, bg=bg)
        head.pack(fill="x")
        for name in one["badges"]:
            link = log.badge({"from": ""}, name)
            photo = self.plugin.pictures.get(link, 16, self._redraw) if link else None
            if photo is not None:
                label = tk.Label(head, image=photo, bg=bg, borderwidth=0)
                label.photo = photo
                label.pack(side="left", padx=(0, 5))
        name = tk.Label(head, text=one["user"], bg=bg, fg=readable(one["color"], self.dark) if one["color"] else c["FG"], font=("Segoe UI", 10, "bold"), cursor="hand2")
        name.pack(side="left")
        name.bind("<Button-1>", lambda e: self.plugin.show_viewer(one["user"]))
        at = one["done"] or one["at"]
        when = ("answered " if one["done"] else "") + time.strftime("%H:%M" if time.time() - at < 43200 else "%d-%m %H:%M", time.localtime(at)) + (" · in OBS now" if on else "")
        tk.Label(head, text=when, bg=bg, fg=c["MUTED"], font=("Segoe UI", 9)).pack(side="right")
        text = tk.Label(inside, text=one["text"], bg=bg, fg=c["FG"] if not one["done"] else c["MUTED"], font=("Segoe UI", 10), anchor="w", justify="left")
        text.pack(fill="x", pady=(2, 6))
        text.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(80, e.width - 4)))
        row = tk.Frame(inside, bg=bg)
        row.pack(fill="x")
        if on:
            buttons = [("Take it off", lambda: questions.show(None), "TButton")]
        else:
            buttons = [("Show in OBS", lambda: questions.show(one), "TButton" if one["done"] else "Accent.TButton")] if log.obs is not None else []
        buttons.append(("Not answered yet", lambda: questions.answer(one, False), "TButton") if one["done"] else ("Answered", lambda: questions.answer(one), "TButton"))
        if not on:
            buttons.append(("Remove", lambda: questions.remove(one), "TButton"))
        looks = ttk.Style(self.win)
        looks.configure("Question.TButton", background=c["TRACK_BG"])
        looks.map("Question.TButton", background=[("active", blend(c["TRACK_BG"], c["FG"], .12))])
        for text, does, style in buttons:
            style = "Question.TButton" if style == "TButton" else style
            ttk.Button(row, text=text, style=style, takefocus=0, command=does).pack(side="left", padx=(0, 6))

    def _redraw(self):
        self._drawn = None
        self.refresh()
