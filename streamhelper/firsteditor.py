"""The window of the alert First-time chatter (see alerts.py): on the left when it happens, and the welcome back; on the right what
happens, the same list as for a command, and after it what's said to who comes back."""

import tkinter as tk
from tkinter import ttk

from .actions import PICKS, WAYS, new_action
from .alerteditor import AlertEditor
from .alerts import BACK_DAYS, EXAMPLE, WORDS
from .editor import LEFT, Choice
from .textbox import TextBox, entry
from .words import ALWAYS

ORANGE = "#e0a030"


class FirstEditor(AlertEditor):
    START, REPLY, NUMBER = "WHEN IT HAPPENS", True, 1
    BEGIN = ({**new_action("say"), "way": "reply"},)

    @property
    def words(self):
        return [*WORDS["first"], *ALWAYS, *self.more_words]

    # ------------------------------------------------------------ the left side
    def _starts(self, page):
        one = self.item
        self.on = tk.BooleanVar(self.win, one["on"])
        ttk.Checkbutton(page, text="On", variable=self.on, takefocus=0).pack(anchor="w", pady=(0, 4))
        ttk.Label(page, style="Muted.TLabel", wraplength=LEFT - 10, justify="left",
                  text="Somebody sends their very first message in your chat.").pack(anchor="w", pady=(0, 6))
        self.ticks = {}
        for key, text in (("live_only", "Only while I'm streaming"), ("not_names", "Not for names in “Never these names” (bots)"),
                          ("not_held", "Not when AutoMod holds the message")):
            var = self.ticks[key] = tk.BooleanVar(self.win, one[key])
            ttk.Checkbutton(page, text=text, variable=var, takefocus=0).pack(anchor="w", pady=(0, 3))

    def _more(self, left):
        one = self.item
        self._head(left, "WELCOME BACK, TOO")
        self.back = tk.BooleanVar(self.win, one["back"])
        ttk.Checkbutton(left, text="Also for somebody's first message in a stream", variable=self.back, takefocus=0,
                        command=self._order).pack(anchor="w", pady=(0, 5))
        self.days = Choice(self._row(left, "If they were away at least"), {n: f"{n} day{'s' * (n != 1)}" for n in BACK_DAYS}, one["back_days"], 12,
                           unknown=lambda n: f"{n} days")
        self.days.pack(side="right")
        ttk.Label(left, style="Muted.TLabel", text="With its own text, on the right.").pack(anchor="w")
        self._head(left, "HOW IT KNOWS")
        ttk.Label(left, style="Muted.TLabel", wraplength=LEFT - 10, justify="left",
                  text="Stream helper remembers who chatted before (only a number per viewer, no messages). The first 12 hours it only learns, "
                       "so your regulars don't all get a welcome. Mods, VIPs and subs never get the first one.").pack(anchor="w")
        self._head(left, "TRY IT WITH")
        kept = {**EXAMPLE, **one.get("try", {})}
        self.name = entry(self.colors, self._row(left, "Name"), str(kept["user"] or self.plugin.streamer), 24)
        self.name.pack(side="right", ipady=3)
        self.message = entry(self.colors, self._row(left, "Message"), str(kept["message"]), 24)
        self.message.pack(side="right", ipady=3)
        self.try_back = tk.BooleanVar(self.win, False)
        ttk.Checkbutton(left, text="As somebody who comes back", variable=self.try_back, takefocus=0).pack(anchor="w")

    # ------------------------------------------------------------ the right side
    def _first(self):
        """(Not first: the welcome back comes after the list. It's made here, and put in its place by _order.)"""
        c, kept = self.colors, self.item["back_say"]
        self.back_card = card = tk.Frame(self.inside, bg=c["PANEL"])
        tk.Frame(card, bg=ORANGE, width=3).pack(side="left", fill="y")
        page = tk.Frame(card, bg=c["PANEL"])
        page.pack(side="left", fill="both", expand=True, padx=12, pady=(7, 10))
        head = tk.Frame(page, bg=c["PANEL"])
        head.pack(fill="x")
        self.back_number = tk.Label(head, bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 10))
        self.back_number.pack(side="left")
        tk.Label(head, text="Say something in chat: welcome back", bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10, "bold")).pack(side="left", padx=8)
        self.back_way = Choice(head, WAYS, kept["way"] if kept["way"] in WAYS else "reply", 18)
        self.back_way.pack(side="right", padx=8)
        self.back_texts = TextBox(c, page, kept["texts"], max(2, min(5, len(kept["texts"]) + 1)))
        self.back_texts.box.pack(fill="x", pady=(7, 0))
        self.knows_words(self.back_texts.box)
        row = tk.Frame(page, bg=c["PANEL"])
        row.pack(fill="x", pady=(5, 0))
        tk.Label(row, text="More lines:", bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9)).pack(side="left")
        self.back_pick = Choice(row, PICKS, kept.get("pick", "random"), 30)
        self.back_pick.pack(side="left", padx=8)
        tk.Label(page, text="Only for “welcome back” (left). Add… also offers a sound, an alert on stream, or Read aloud, like every alert.",
                 bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9), wraplength=440, justify="left").pack(anchor="w", pady=(6, 0))

    def _order(self):
        super()._order()
        if not hasattr(self, "back"):               # (the first time: before the left side is there)
            return
        self.back_card.pack_forget()
        if self.back.get():
            self.back_card.pack(fill="x", pady=(0, 6))
            self.back_number.configure(text=str(len(self.cards) + self.NUMBER))
        self.refit()

    # ------------------------------------------------------------ done
    def now(self):
        return {"do": [card.get() for card in self.cards], "on": self.on.get(), **{key: var.get() for key, var in self.ticks.items()},
                "back": self.back.get(), "back_days": self.days.value,
                "back_say": {"texts": self.back_texts.get(), "way": self.back_way.value, "pick": self.back_pick.value},
                "try": {**self.item.get("try", {}), "user": "" if self.name.get().strip() == self.plugin.streamer else " ".join(self.name.get().split())[:25],
                        "message": " ".join(self.message.get().split())[:300]}}

    def _problem(self, now):
        if now["back"] and not now["back_say"]["texts"]:
            return "Type what it says to who comes back, or untick “Also for somebody's first message in a stream”."
        return super()._problem(now)

    def try_it(self):
        self.wrong.configure(text="")
        told = []

        def say(text):
            told.append(text)
            if self.win.winfo_exists():
                self.told.configure(text="\n".join(told[-4:]))
        self.told.configure(text="")
        self.alerts.try_it("first", {**self.item, **self.now()}, say, back=self.try_back.get())
        if not told:
            say("Done.")


class LolEditor(AlertEditor):
    """The window of an alert of League of Legends (see lolgame.py): only its list, as for a command."""
    START, NUMBER = "WHEN IT HAPPENS", 1

    @property
    def words(self):
        from .league import ABOUT
        return [*(("lol." + key, about) for key, about in ABOUT.items()), *ALWAYS, *self.more_words]

    def _starts(self, page):
        from .alerts import LOL
        one = self.item
        self.on = tk.BooleanVar(self.win, one["on"])
        self.name = ttk.Checkbutton(page, text="On", variable=self.on, takefocus=0)      # (where the window starts)
        self.name.pack(anchor="w", pady=(0, 4))
        name, who = LOL[self.kind]
        ttk.Label(page, style="Muted.TLabel", wraplength=LEFT - 10, justify="left",
                  text=f"In League of Legends, on this PC: {name.lower()}" + (f" ({who})" if who else "") + ".").pack(anchor="w", pady=(0, 6))

    def _more(self, left):
        self._head(left, "HOW IT KNOWS")
        ttk.Label(left, style="Muted.TLabel", wraplength=LEFT - 10, justify="left",
                  text="The game on this PC tells it while you play (the Live Client Data of Riot): no key needed. Not more than one alert "
                       "of League per 10 seconds; a pentakill, Victory, Defeat and the start and end of a game always come.").pack(anchor="w")
        self._head(left, "TRY IT")
        ttk.Label(left, style="Muted.TLabel", wraplength=LEFT - 10, justify="left",
                  text="“Try it” uses made-up numbers: Ahri, 7 / 2 / 9, after 24 minutes.").pack(anchor="w")

    def _first(self):
        pass

    def now(self):
        return {"do": [card.get() for card in self.cards], "on": self.on.get()}

    def try_it(self):
        self.wrong.configure(text="")
        told = []

        def say(text):
            told.append(text)
            if self.win.winfo_exists():
                self.told.configure(text="\n".join(told[-4:]))
        self.told.configure(text="")
        self.alerts.try_it(self.kind, {**self.item, **self.now()}, say)
        if not told:
            say("Done.")
