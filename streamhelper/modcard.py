"""The actions about moderation on a card of the editor (see editor.Card, which has these as a part). moderation.py does them."""

import tkinter as tk
from tkinter import ttk

BACK = {30: "30 seconds", 60: "1 minute", 120: "2 minutes", 300: "5 minutes", 600: "10 minutes", 1800: "30 minutes", 3600: "1 hour"}
SLOW = {3: "3 seconds", 5: "5 seconds", 10: "10 seconds", 20: "20 seconds", 30: "30 seconds", 60: "1 minute", 120: "2 minutes"}
FOLLOW = {0: "No matter how long", 10: "10 minutes", 30: "30 minutes", 60: "1 hour", 1440: "1 day", 10080: "1 week", 43200: "30 days"}


def mod_problem(action):
    """Why it can't stay like this, or ""."""
    if "who" in action and not action["who"]:
        return "Type who it's about, such as {target}, or take that out with ✕."
    return ""


class ModCard:
    """(A part of editor.Card.)"""

    def _mod_field(self, text, value):
        row = self._row(text)
        box = self._entry(row, value, 32)
        box.pack(side="right", ipady=3)
        return box

    def _mod_choice(self, text, choices, now, unknown=None):
        from .editor import Choice
        from .moderation import long
        row = self._row(text)
        choice = Choice(row, choices, now, 30, unknown=unknown or (lambda n: long(int(n))))
        choice.pack(side="right")
        return choice

    def _mod_tick(self, text, now):
        c, var = self.editor.colors, tk.BooleanVar(self.editor.win, now)
        style = "Card.TCheckbutton" if self.bg == c["PANEL"] else "TCheckbutton"
        ttk.Style(self.editor.win).configure("Card.TCheckbutton", background=c["PANEL"])
        ttk.Style(self.editor.win).map("Card.TCheckbutton", background=[("active", c["PANEL"])])
        ttk.Checkbutton(self.page, text=text, variable=var, takefocus=0, style=style).pack(anchor="w", pady=(6, 0))
        return var

    def _mod_note(self, text=""):
        moderation = self.editor.plugin.moderation
        if moderation.mode == "practice":
            text += ("\n" if text else "") + "Moderation is in practice: it's only in the list of the tool Moderator, nothing really happens."
        if text:
            self._note(text).pack(anchor="w", pady=(6, 0))

    def _person(self, seconds=False, reason=False, note=""):
        """Who it's about, and the rest that those have."""
        kind, action = self.action["do"], self.action
        who = self.box = self._mod_field("Who", action["who"])
        long = self._mod_choice("How long", self._timeouts(), action["seconds"]) if seconds else None
        why = self._mod_field("Reason", action["reason"]) if reason else None
        everybody = self._mod_tick("Also VIPs and subs", action.get("all", True)) if "all" in action else None
        tell = self._mod_tick("Say who can't be chosen, and why", action["tell"])
        self._mod_note(note)
        self.get = lambda: {"do": kind, "who": who.get().strip(), **({"seconds": long.value} if long is not None else {}),
                            **({"reason": " ".join(why.get().split())} if why is not None else {}),
                            **({"all": bool(everybody.get())} if everybody is not None else {}), "tell": bool(tell.get())}

    @staticmethod
    def _timeouts():
        from .moderation import SECONDS
        return SECONDS

    def _mod_timeout(self):
        self._person(True, True, "Never you, a mod, or somebody who didn't say anything in your chat. If it can't, a reward gives the points back and "
                                 "nothing after this happens. For your own way, use {did} in an If: it's yes or no.")

    def _mod_end(self):
        self._person(note="A ban ends too.")

    def _mod_delete(self):
        self._person(note="The last thing they said. In a command, that's the command itself.")

    def _mod_warn(self):
        self._person(False, True, "Twitch's own warning: they have to accept it before they can chat again.")

    def _for_a_while(self, more=None, note=""):
        """more: (the name of what else it has, its text, its choices)."""
        kind, other = self.action["do"], None
        if more is not None:
            other = self._mod_choice(more[1], more[2], self.action[more[0]])
        seconds = self._mod_choice("Goes back after", BACK, self.action["seconds"])
        self._mod_note(note)
        self.get = lambda: {"do": kind, **({more[0]: other.value} if other is not None else {}), "seconds": seconds.value}

    def _mod_slow(self):
        self._for_a_while(("wait", "Between two messages", SLOW))

    def _mod_followers(self):
        self._for_a_while(("minutes", "They follow for at least", FOLLOW))

    def _mod_subs(self):
        self._for_a_while()

    def _mod_emotes(self):
        self._for_a_while()

    def _mod_shield(self):
        self._for_a_while(note="Closes the chat the way you set up on Twitch (Shield Mode).")
