"""The page Giveaways (see giveaway.py): the tabs Now (start one, who joined, draw), Rules, Texts and Past giveaways."""

import time
import tkinter as tk
from tkinter import messagebox, ttk

from .editor import Choice
from .giveaway import ANSWER, CLOSES, MOST_WINNERS, NO_ANSWER, REMINDERS, STATES, TEXT_NAMES, TIMES, WHO, WORDS, chances_word
from .textbox import entry

GREEN, ORANGE, GOLD = "#1db954", "#e0a030", "#f2b84b"
WIDE = 560
SHOWN = 40                      # people in the list (the newest)


def clock(seconds):
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def number(text, standard, least=0, most=10_000):
    try:
        return max(least, min(most, int(str(text).strip())))
    except ValueError:
        return standard


class GiveawaysPage:
    def __init__(self, pages, frames):
        """frames: {"now", "rules", "texts", "past"}."""
        self.pages, self.plugin, self.win, self.colors = pages, pages.plugin, pages.win, pages.colors
        self.giveaways = self.plugin.giveaways
        self._now(frames["now"])
        self._rules(frames["rules"])
        self._texts(frames["texts"])
        self._past(frames["past"])
        self.giveaways.listeners.append(self._changed)
        self._laid = None
        self.refresh()
        self._tick()

    def alive(self):
        return self.told.winfo_exists()

    def _changed(self):
        if not self.alive():
            raise RuntimeError("gone")
        self.refresh()

    def _tick(self):
        if self.alive():
            self._times()
            self.win.after(1000, self._tick)

    def _row(self, parent, text, width=14, top=8):
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=(top, 0))
        if text:
            ttk.Label(row, text=text, width=width).pack(side="left")
        return row

    # ------------------------------------------------------------ Now
    def _now(self, page):
        c = self.colors
        rules = self.giveaways.rules
        holder = ttk.Frame(page)
        holder.pack(fill="x")
        self.start = ttk.Frame(holder)
        ttk.Label(self.start, text="START A GIVEAWAY", style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        row = self._row(self.start, "Prize", 17, top=0)
        self.prize = entry(c, row, rules["prize"], 40)
        self.prize.pack(side="left", ipady=3)
        self.prize.bind("<Return>", lambda e: self._start())
        row = self._row(self.start, "How many winners", 17)
        self.winners = Choice(row, {n: str(n) for n in range(1, MOST_WINNERS + 1)}, rules["winners"], 4)
        self.winners.pack(side="left")
        row = self._row(self.start, "", top=14)
        ttk.Button(row, text="🎁 Open the giveaway", style="Accent.TButton", takefocus=0, command=self._start).pack(side="left")
        self.how = ttk.Label(self.start, style="Muted.TLabel", wraplength=WIDE, justify="left")
        self.how.pack(anchor="w", pady=(10, 0))

        self.running = ttk.Frame(holder)
        head = ttk.Frame(self.running)
        head.pack(fill="x")
        self.state = tk.Label(head, bg=GREEN, fg="#ffffff", font=("Segoe UI", 8, "bold"), padx=6, pady=1)
        self.state.pack(side="left")
        self.title = ttk.Label(head, font=("Segoe UI Semibold", 13))
        self.title.pack(side="left", padx=(10, 0))
        self.time = ttk.Label(head, style="Muted.TLabel")
        self.time.pack(side="right")
        self.counts = ttk.Label(self.running, style="Muted.TLabel")
        self.counts.pack(anchor="w", pady=(4, 0))
        self.won = tk.Label(self.running, bg=c["PANEL"], fg=GOLD, font=("Segoe UI Semibold", 11), anchor="w", padx=10, pady=8)
        self.buttons = ttk.Frame(self.running)
        self.buttons.pack(fill="x", pady=(10, 0))
        ttk.Label(self.running, text="WHO JOINED", style="Section.TLabel").pack(anchor="w", pady=(14, 4))
        self.people = tk.Frame(self.running, bg=c["PANEL"], padx=8, pady=6)
        self.people.pack(fill="x")
        self.told = ttk.Label(page, style="Muted.TLabel", wraplength=WIDE, justify="left")
        self.told.pack(anchor="w", pady=(10, 0))

    def _start(self):
        self._keep()
        problem = self.giveaways.start(" ".join(self.prize.get().split()), self.winners.value)
        if problem:
            self.told.configure(text=problem, foreground=ORANGE)

    def _do(self, step):
        problem = step()
        if problem:
            self.told.configure(text=problem, foreground=ORANGE)

    def _stop(self):
        if messagebox.askyesno("Stop the giveaway", "Stop it? Nobody (more) wins: who won already stays in Past giveaways.", parent=self.win):
            self._do(self.giveaways.stop)

    def _buttons(self, summary):
        for one in self.buttons.winfo_children():
            one.destroy()
        g, state = self.giveaways, summary["state"]
        steps = {"open": (("Close joining", g.close, False), ("Draw a winner", g.draw, True)),
                 "closed": (("Draw a winner", g.draw, True), ("Done", g.done, False)),
                 "waiting": (("They answered ✓", g.answered, True), ("Draw again", g.draw_again, False)),
                 "decide": (("They answered ✓", g.answered, True), ("Draw again", g.draw_again, False))}[state]
        for text, step, main in steps:
            ttk.Button(self.buttons, text=text, style="Accent.TButton" if main else "TButton", takefocus=0,
                       command=lambda step=step: self._do(step)).pack(side="left", padx=(0, 8))
        ttk.Button(self.buttons, text="Stop… (nobody wins)", takefocus=0, command=self._stop).pack(side="right")

    def _list(self, summary):
        c = self.colors
        for one in self.people.winfo_children():
            one.destroy()
        people = summary["people"]
        if not people:
            tk.Label(self.people, text="Nobody yet." if summary["state"] == "open" else "Nobody joined.", bg=c["PANEL"], fg=c["MUTED"],
                     font=("Segoe UI", 9)).pack(anchor="w")
        won = set(summary["won"])
        for one in people[:SHOWN]:
            row = tk.Frame(self.people, bg=c["PANEL"])
            row.pack(fill="x")
            name = ("🏆 " if one["name"] in won else "") + one["name"]
            tk.Label(row, text=name, bg=c["PANEL"], fg=GOLD if one["name"] in won else c["FG"], font=("Segoe UI", 10), anchor="w").pack(side="left")
            gone = tk.Label(row, text="✕", bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9), cursor="hand2", padx=4)
            gone.pack(side="right")
            gone.bind("<Button-1>", lambda e, login=one["login"]: self.giveaways.remove(login))
            tk.Label(row, text=chances_word(one["chances"]), bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9)).pack(side="right", padx=8)
        if len(people) > SHOWN:
            tk.Label(self.people, text=f"and {len(people) - SHOWN} more", bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9)).pack(anchor="w")

    def _times(self):
        summary = self.giveaways.summary()
        if summary is None:
            return
        state = summary["state"]
        if state == "open":
            text = f"open for {clock(summary['open_for'])}" + (f" · closes in {clock(summary['left'])}" if summary["left"] is not None else "")
        else:
            text = STATES[state]
        self.time.configure(text=text)
        if state == "waiting":
            self.won.configure(text=f"🏆 {summary['winner']} won · waiting for an answer… {clock(summary['left'] or 0)}")
        elif state == "decide":
            self.won.configure(text=f"🏆 {summary['winner']} won · didn't answer in time: did they?")

    def _show_now(self):
        summary = self.giveaways.summary()
        rules = self.giveaways.rules
        if summary is None:
            self.running.pack_forget()
            self.start.pack(fill="x")
            if not self.prize.get().strip() and self.win.focus_get() is not self.prize:
                self.prize.insert(0, rules["prize"])
            way = [f"type {rules['word']} in chat"] * bool(rules["word"]) + ["use the reward"] * bool(self._reward_name())
            self.how.configure(text=f"Who can join: {WHO[rules['who']].lower()}" + (f", they {' or '.join(way)}." if way else
                               ". Nobody can join now: give a word or a reward on the tab Rules."))
        else:
            self.start.pack_forget()
            self.running.pack(fill="x")
            state = summary["state"]
            self.state.configure(text={"open": "OPEN", "closed": "CLOSED", "waiting": "DRAWN", "decide": "DRAWN"}[state],
                                 bg=GREEN if state == "open" else ORANGE if state == "closed" else GOLD)
            self.title.configure(text=summary["prize"])
            people, chances = summary["count"], summary["chances"]
            self.counts.configure(text=f"{people} joined · {chances_word(chances)}" +
                                       (f" · won: {', '.join(summary['won'])}" if summary["won"] else "") +
                                       (f" · {summary['winners']} winners" if summary["winners"] > 1 else ""))
            if state in ("waiting", "decide"):
                self.won.pack(fill="x", pady=(10, 0), before=self.buttons)
            else:
                self.won.pack_forget()
            if self._laid != (state, summary["winner"]):
                self._laid = (state, summary["winner"])
                self._buttons(summary)
            self._list(summary)
            self._times()
        text, at = self.giveaways.told
        self.told.configure(text=text if time.time() - at < 120 else "", foreground=self.colors["MUTED"])

    # ------------------------------------------------------------ Rules
    def _reward_name(self):
        reward = self.giveaways.rules["reward"]
        one = self.plugin.item(reward) if reward else None
        return one["name"] if one is not None else ""

    def _rewards(self):
        return {"": "None", **{one["id"]: one["name"] for one in self.plugin.rewards_list.own}}

    def _rules(self, page):
        c, rules = self.colors, self.giveaways.rules
        keep = lambda *args: self._keep()

        ttk.Label(page, text="JOINING", style="Section.TLabel").pack(anchor="w", pady=(0, 2))
        row = self._row(page, "Word in chat")
        self.word = entry(c, row, rules["word"], 14)
        self.word.pack(side="left", ipady=3)
        ttk.Label(row, text="Any word, such as !join. Empty: only with the reward.", style="Muted.TLabel").pack(side="left", padx=8)
        row = self._row(page, "Or a reward")
        self.reward = Choice(row, self._rewards(), rules["reward"], 30, keep, unknown=lambda v: "A reward that's gone")
        self.reward.pack(side="left")
        ttk.Label(page, text="One of your own rewards (Rewards), such as “Join the giveaway”: using it joins.", style="Muted.TLabel",
                  wraplength=WIDE, justify="left").pack(anchor="w", padx=(108, 0), pady=(2, 0))
        row = self._row(page, "Who can join")
        self.who = Choice(row, WHO, rules["who"], 12, keep)
        self.who.pack(side="left")
        self.days_row = ttk.Frame(row)
        self.days_row.pack(side="left", padx=(10, 0))
        ttk.Label(self.days_row, text="who followed at least").pack(side="left")
        self.days = entry(c, self.days_row, str(rules["follow_days"]), 4)
        self.days.pack(side="left", padx=6, ipady=2)
        ttk.Label(self.days_row, text="days ago").pack(side="left")
        self.not_last = tk.BooleanVar(self.win, rules["not_last"])
        ttk.Checkbutton(page, text="Not when they won the last giveaway", variable=self.not_last, takefocus=0, command=keep).pack(anchor="w", pady=(8, 0))

        ttk.Label(page, text="MORE CHANCE", style="Section.TLabel").pack(anchor="w", pady=(16, 2))
        row = self._row(page, "Subs")
        self.sub_times = Choice(row, TIMES, rules["sub_times"], 4, keep)
        self.sub_times.pack(side="left")
        ttk.Label(row, text="VIPs", width=6).pack(side="left", padx=(18, 0))
        self.vip_times = Choice(row, TIMES, rules["vip_times"], 4, keep)
        self.vip_times.pack(side="left")
        self.chatted = tk.BooleanVar(self.win, rules["chatted"])
        ttk.Checkbutton(page, text="+1 for chatting earlier in this stream (before it opened)", variable=self.chatted, takefocus=0,
                        command=keep).pack(anchor="w", pady=(8, 0))

        ttk.Label(page, text="CLOSING AND DRAWING", style="Section.TLabel").pack(anchor="w", pady=(16, 2))
        row = self._row(page, "Joining closes")
        self.closes = Choice(row, CLOSES, rules["closes"], 16, keep)
        self.closes.pack(side="left")
        self.minutes_row = ttk.Frame(row)
        self.minutes = entry(c, self.minutes_row, str(rules["minutes"]), 4)
        self.minutes.pack(side="left", padx=6, ipady=2)
        ttk.Label(self.minutes_row, text="minutes").pack(side="left")
        self.people_row = ttk.Frame(row)
        self.at_people = entry(c, self.people_row, str(rules["people"]), 5)
        self.at_people.pack(side="left", padx=6, ipady=2)
        ttk.Label(self.people_row, text="people").pack(side="left")
        row = self._row(page, "The winner has")
        self.answer = Choice(row, ANSWER, rules["answer"], 16, keep)
        self.answer.pack(side="left")
        ttk.Label(row, text="to say something in chat").pack(side="left", padx=8)
        row = self._row(page, "No answer")
        self.no_answer = Choice(row, NO_ANSWER, rules["no_answer"], 20, keep)
        self.no_answer.pack(side="left")
        self.roll = tk.BooleanVar(self.win, rules["roll"])
        ttk.Checkbutton(page, text="Names roll by on stream first", variable=self.roll, takefocus=0, command=keep).pack(anchor="w", pady=(8, 0))
        self.alerts = tk.BooleanVar(self.win, rules["alerts"])
        ttk.Checkbutton(page, text="Show it on stream (in Stream helper's alert source: when it opens, and the winner)", variable=self.alerts,
                        takefocus=0, command=keep).pack(anchor="w", pady=(4, 0))
        ttk.Label(page, style="Muted.TLabel", wraplength=WIDE, justify="left",
                  text="One giveaway at a time, and each viewer joins once. You and the bots (Chat › Never these names) are never "
                       "drawn. Followers are checked on Twitch. Several winners are drawn one after another.").pack(anchor="w", pady=(12, 0))
        for box in (self.word, self.days, self.minutes, self.at_people):
            box.bind("<FocusOut>", keep)
            box.bind("<Return>", keep)

    def _keep(self):
        """What's on the tabs Rules and Texts, in the settings."""
        rules, data = self.giveaways.rules, self.giveaways.data
        rules.update(word=" ".join(self.word.get().split()[:1])[:25], reward=self.reward.value, who=self.who.value,
                     follow_days=number(self.days.get(), rules["follow_days"], 0, 3650), not_last=bool(self.not_last.get()),
                     sub_times=self.sub_times.value, vip_times=self.vip_times.value, chatted=bool(self.chatted.get()),
                     closes=self.closes.value, minutes=number(self.minutes.get(), rules["minutes"], 1, 600),
                     people=number(self.at_people.get(), rules["people"], 1, 100_000), answer=self.answer.value,
                     no_answer=self.no_answer.value, roll=bool(self.roll.get()), alerts=bool(self.alerts.get()),
                     winners=self.winners.value)
        prize = " ".join(self.prize.get().split())[:100]
        if prize:
            rules["prize"] = prize
        for key, (on, box) in self.text_boxes.items():
            data["texts"][key] = [box.get().strip(), bool(on.get())]
        data["reminder"] = self.reminder.value
        self.plugin.save_soon()
        self._shown_rules()

    def _shown_rules(self):
        self.days_row.pack(side="left", padx=(10, 0)) if self.who.value == "followers" else self.days_row.pack_forget()
        self.minutes_row.pack(side="left") if self.closes.value == "minutes" else self.minutes_row.pack_forget()
        self.people_row.pack(side="left") if self.closes.value == "people" else self.people_row.pack_forget()

    # ------------------------------------------------------------ Texts
    def _texts(self, page):
        c, texts = self.colors, self.giveaways.data["texts"]
        keep = lambda *args: self._keep()
        ttk.Label(page, text="IN CHAT", style="Section.TLabel").pack(anchor="w", pady=(0, 2))
        self.text_boxes = {}
        for key, name in TEXT_NAMES.items():
            text, on = texts[key]
            var = tk.BooleanVar(self.win, on)
            ttk.Checkbutton(page, text=name, variable=var, takefocus=0, command=keep).pack(anchor="w", pady=(8, 2))
            box = entry(c, page, text, 70)
            box.pack(fill="x", ipady=3)
            box.bind("<FocusOut>", keep)
            self.plugin.api.field_menu(box, WORDS)
            self.text_boxes[key] = (var, box)
            if key == "reminder":
                row = ttk.Frame(page)
                row.pack(fill="x", pady=(4, 0))
                self.reminder = Choice(row, REMINDERS, self.giveaways.data["reminder"], 18, keep)
                self.reminder.pack(side="left")
        ttk.Label(page, text="Words: " + " ".join("{" + name + "}" for name, _ in WORDS), style="Muted.TLabel", wraplength=WIDE,
                  justify="left").pack(anchor="w", pady=(12, 0))

    # ------------------------------------------------------------ Past
    def _past(self, page):
        ttk.Label(page, text="PAST GIVEAWAYS", style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        self.past = tk.Frame(page, bg=self.colors["PANEL"], padx=10, pady=8)
        self.past.pack(fill="x")
        self._past_laid = None

    def _show_past(self):
        c, past = self.colors, self.giveaways.past
        laid = [(one["at"], one["given"]) for one in past]
        if laid == self._past_laid:
            return
        self._past_laid = laid
        for one in self.past.winfo_children():
            one.destroy()
        if not past:
            tk.Label(self.past, text="None yet.", bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9)).pack(anchor="w")
        for n, one in enumerate(past):
            row = tk.Frame(self.past, bg=c["PANEL"])
            row.pack(fill="x", pady=2)
            tk.Label(row, text=time.strftime("%d %b %Y", time.localtime(one["at"])), bg=c["PANEL"], fg=c["MUTED"], width=12, anchor="w",
                     font=("Segoe UI", 9)).pack(side="left")
            tk.Label(row, text=one["prize"], bg=c["PANEL"], fg=c["FG"], font=("Segoe UI Semibold", 10), anchor="w").pack(side="left")
            tk.Label(row, text="🏆 " + ", ".join(one["winners"]) if one["winners"] else "nobody won", bg=c["PANEL"],
                     fg=GOLD if one["winners"] else c["MUTED"], font=("Segoe UI", 10)).pack(side="left", padx=10)
            if one["winners"]:
                given = tk.Label(row, text="given ✓" if one["given"] else "given?", bg=c["PANEL"],
                                 fg=GREEN if one["given"] else c["MUTED"], font=("Segoe UI", 9), cursor="hand2")
                given.pack(side="right")
                given.bind("<Button-1>", lambda e, n=n, on=not one["given"]: self.giveaways.given(n, on))

    def refresh(self):
        if not self.alive():
            return
        self.reward.refill(self._rewards())
        self._shown_rules()
        self._show_now()
        self._show_past()
