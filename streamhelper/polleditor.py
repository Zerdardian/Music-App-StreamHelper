"""The window for what else happens once it's known how a poll or prediction ended (see polls.py)."""

import tkinter as tk
from tkinter import ttk

from .actions import Run
from .editor import LEFT, MENU, Editor
from .words import POLL

EXAMPLE = {"poll": "Which game next?", "winner": "Celeste", "percent": 48, "votes": "65", "points": "29,300", "viewers": "24 viewers"}


class PollEditor(Editor):
    WHAT, VIEWER, REPLY, START, BEGIN = "poll", False, False, "WHEN", ()
    MENU = tuple(kinds for kinds in MENU if "count" not in kinds) + (("wait",),)

    def __init__(self, plugin, over, kind, changed):
        self.kind, self.changed = kind, changed
        super().__init__(plugin, over, plugin.polls.item(kind))

    @property
    def words(self):
        known = dict(POLL)
        return [*((name, about) for name, about in POLL if self.kind == "prediction" or name not in ("points", "viewers")),
                *((name, about) for name, about in super().words if name not in known and name != "count")]

    def _starts(self, page):
        self.on = tk.BooleanVar(self.win, True)
        self.name = ttk.Checkbutton(page, text="Do this every time", variable=self.on, takefocus=0)
        self.name.pack(anchor="w", pady=(0, 9))
        ttk.Label(page, style="Muted.TLabel", wraplength=LEFT - 10, justify="left", text=(
            "Once a poll is over and somebody voted. Not if you throw it away." if self.kind == "poll" else "Once you or a mod told who won. Not if the points go back.") +
            " Also for one that was started on Twitch itself.\n\nSomething else for each answer? Use an If: {winner} is Celeste.").pack(anchor="w")

    def _more(self, left):
        ttk.Label(left, style="Muted.TLabel", text="Type { in a text for the words you can use, such as {winner}.").pack(anchor="w", pady=(16, 0))

    def _left_button(self, buttons):
        ttk.Button(buttons, text="Take everything out", command=self._empty).pack(side="left")

    def _empty(self):
        for card in list(self.cards):
            self.take_out(card)

    def now(self):
        does = [card.get() for card in self.cards]
        return {"on": bool(self.on.get()) and bool(does), "do": does}

    def try_it(self):
        self.wrong.configure(text="")
        told, now = [], self.now()

        def say(text):
            told.append(text)
            if self.win.winfo_exists():
                self.told.configure(text="\n".join(told[-4:]))
        self.told.configure(text="")
        Run(self.plugin, {**self.item, **now}, test=True, told=say, values=EXAMPLE).start()
        if not told:
            say("Done." if now["do"] else "Nothing is added yet.")

    def save(self):
        problem = next(filter(None, (card.problem() for card in self.cards)), "")
        if problem:
            self.wrong.configure(text=problem)
            return
        now = self.now()
        self.close()
        self.item.update(now)
        self.plugin.changed()
        self.changed()
