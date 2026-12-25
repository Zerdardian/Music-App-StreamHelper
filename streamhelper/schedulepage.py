"""The tab Settings › Schedule: your week as Twitch has it, with Add a stream…, Change…, Not this week and Remove, your vacation, and
the week on Discord (see schedule.py). The window to add or change a stream is StreamWindow."""

import re
import time
import tkinter as tk
import webbrowser
from datetime import datetime
from tkinter import messagebox, ttk

from .editor import Choice
from .schedule import DAYS, LENGTHS, MONTHS, date, day_time, length_words, local, next_day, time_zone, why
from .textbox import entry
from .modal import wait_over

HALF = 290                      # pixels of text in a column
GOLD, GREEN = "#e0a030", "#1db954"
POST_TIMES = [f"{hour:02}:{minute:02}" for hour in range(24) for minute in (0, 30)]


def ago(moment):
    seconds = time.time() - moment
    if seconds < 90:
        return "just now"
    minutes = round(seconds / 60)
    return f"{minutes} minutes ago" if minutes < 90 else f"{round(minutes / 60)} hours ago"


def read_day(text):
    """A day the user typed: 30-12-2026, 30/12/2026, 2026-12-30 or 30 Dec 2026. Returns a datetime at 0:00, or None."""
    text = " ".join(text.replace(",", " ").split())
    found = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    try:
        if found:
            return datetime(int(found[1]), int(found[2]), int(found[3]))
        found = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", text)
        if found:
            return datetime(int(found[3]), int(found[2]), int(found[1]))
        found = re.fullmatch(r"(\d{1,2}) ([A-Za-z]{3,}) (\d{4})", text)
        if found:
            month = next(n for n, name in enumerate(MONTHS, 1) if name.casefold().startswith(found[2].casefold()[:3]))
            return datetime(int(found[3]), month, int(found[1]))
    except (ValueError, StopIteration):
        pass
    return None


def day_text(moment):
    then = local(moment)
    return f"{then.day} {MONTHS[then.month - 1][:3]} {then.year}"


class SchedulePage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.win, self.colors = pages, pages.plugin, pages.win, pages.colors
        self.schedule, c = self.plugin.schedule, pages.colors
        self.frame = page
        self.schedule.shows.append(self)
        self._rows = {}                 # id in the list -> its row (see rows() in schedule.py)

        top = ttk.Frame(page)
        top.pack(fill="x")
        ttk.Label(top, text="YOUR WEEK ON TWITCH", style="Section.TLabel").pack(side="left")
        link = tk.Label(top, text="Open on Twitch", bg=c["BG"], fg=c["ACCENT"], font=("Segoe UI", 9), cursor="hand2")
        link.pack(side="right")
        link.bind("<Button-1>", lambda e: self._open_twitch())
        again = tk.Label(top, text="↻ Again", bg=c["BG"], fg=c["ACCENT"], font=("Segoe UI", 9), cursor="hand2")
        again.pack(side="right", padx=10)
        again.bind("<Button-1>", lambda e: self._read())
        self.when = ttk.Label(top, style="Muted.TLabel")
        self.when.pack(side="right")

        columns = (("day", "Day", 120), ("starts", "Starts", 60), ("length", "Length", 70), ("game", "Game", 150), ("title", "Title", 150),
                   ("repeats", "Repeats", 90))
        holder = ttk.Frame(page)
        holder.pack(fill="x", pady=(8, 0))
        self.list = ttk.Treeview(holder, columns=[key for key, _, _ in columns], show="headings", height=5, selectmode="browse")
        for key, title, width in columns:
            self.list.heading(key, text=title, anchor="w")
            self.list.column(key, width=width, anchor="w", stretch=key in ("game", "title"))
        self.list.pack(side="left", fill="x", expand=True)
        bar = ttk.Scrollbar(holder, orient="vertical", command=self.list.yview)
        bar.pack(side="left", fill="y")
        self.list.configure(yscrollcommand=bar.set)
        self.list.bind("<Double-1>", lambda e: self._change())
        self.list.bind("<<TreeviewSelect>>", lambda e: self._buttons())
        self.empty = ttk.Label(page, style="Muted.TLabel", wraplength=600, justify="left")
        self.skips = ttk.Frame(page)

        row = self.button_row = ttk.Frame(page)
        row.pack(fill="x", pady=(8, 0))
        self.add_btn = ttk.Button(row, text="Add a stream…", style="Accent.TButton", takefocus=0, command=self._add)
        self.add_btn.pack(side="left")
        self.change_btn = ttk.Button(row, text="Change…", takefocus=0, command=self._change)
        self.change_btn.pack(side="left", padx=(8, 0))
        self.skip_btn = ttk.Button(row, text="Not this week", takefocus=0, command=self._skip)
        self.skip_btn.pack(side="left", padx=(8, 0))
        self.remove_btn = ttk.Button(row, text="Remove", takefocus=0, command=self._remove)
        self.remove_btn.pack(side="left", padx=(8, 0))
        self.told = ttk.Label(page, style="Muted.TLabel", wraplength=600, justify="left")
        self.told.pack(anchor="w", pady=(4, 0))

        self.allow = tk.Frame(page, bg=c["BG"], highlightthickness=1, highlightbackground=GOLD)
        self.allow_text = tk.Label(self.allow, bg=c["BG"], fg=c["FG"], font=("Segoe UI", 9), wraplength=460, justify="left",
                                   text="Changing your schedule needs one more Twitch permission. Reading it works already.")
        self.allow_text.pack(side="left", padx=10, pady=8)
        self.allow_btn = ttk.Button(self.allow, text="Allow…", style="Accent.TButton", takefocus=0, command=self._allow)
        self.allow_btn.pack(side="right", padx=10, pady=8)

        lower = self.lower = ttk.Frame(page)
        lower.pack(fill="x", pady=(14, 0))
        for column in (0, 1):
            lower.columnconfigure(column, weight=1, uniform="half")
        left, right = ttk.Frame(lower), ttk.Frame(lower)
        left.grid(row=0, column=0, sticky="nw", padx=(0, 26))
        right.grid(row=0, column=1, sticky="nw")
        self._vacation_part(left)
        self._discord_part(right)
        self.schedule_changed()

    def alive(self):
        return self.frame.winfo_exists()

    def shown(self):
        self.schedule.used()
        if time.time() - self.schedule.read_at > 60:
            self._read()

    # ------------------------------------------------------------ the list
    def _read(self):
        self.when.configure(text="Asking Twitch…")
        self.schedule.read()

    def schedule_changed(self):
        if not self.alive():
            return
        schedule = self.schedule
        if schedule.read_at:
            self.when.configure(text=f"From Twitch, {ago(schedule.read_at)} ·")
        elif schedule.problem == "Twitch":
            self.when.configure(text="Needs the plugin Twitch, connected ·")
        elif schedule.problem == "old":
            self.when.configure(text="Needs the plugin Twitch 1.11.0 ·")
        else:
            self.when.configure(text="Not read yet ·" if not schedule.problem else f"{why(schedule.problem)} ·")
        chosen = self._chosen()
        self.list.delete(*self.list.get_children())
        self._rows = {}
        for n, row in enumerate(schedule.rows()):
            shown = row["next"] or row
            then = local(shown["start"])
            minutes = round(((shown["end"] or shown["start"]) - shown["start"]) / 60)
            iid = str(n)
            self._rows[iid] = row
            self.list.insert("", "end", iid=iid, values=(
                DAYS[then.weekday()] if row["weekly"] else f"{DAYS[then.weekday()][:3]} {then.day} {MONTHS[then.month - 1][:3]}",
                f"{then:%H:%M}", length_words(minutes) if minutes else "", shown["game"], shown["title"],
                "Every week" if row["weekly"] else "Once"))
            if chosen is not None and row["series"] == chosen["series"]:
                self.list.selection_set(iid)
        if not self._rows:
            self.empty.configure(text="Nothing in your schedule on Twitch yet. Add a stream: it shows on your channel's Schedule tab, "
                                      "and !schedule tells it in chat." if schedule.read_at else "")
            self.empty.pack(anchor="w", pady=(4, 0), before=self.button_row)
        else:
            self.empty.pack_forget()
        for child in self.skips.winfo_children():
            child.destroy()
        if schedule.skipped():
            self.skips.pack(fill="x", pady=(6, 0), before=self.button_row)
        else:
            self.skips.pack_forget()
        for one in schedule.skipped():
            line = ttk.Frame(self.skips)
            line.pack(anchor="w")
            then = local(one["start"])
            what = f"{DAYS[then.weekday()]} {then.day} {MONTHS[then.month - 1]}, {then:%H:%M} · {one['game'] or one['title'] or 'a stream'}"
            tk.Label(line, text=what, bg=self.colors["BG"], fg=self.colors["MUTED"], font=("Segoe UI", 9, "overstrike")).pack(side="left")
            tk.Label(line, text=" NOT THIS WEEK ", bg=self.colors["BG"], fg=GOLD, font=("Segoe UI", 7, "bold"),
                     highlightthickness=1, highlightbackground=GOLD).pack(side="left", padx=8)
            undo = tk.Label(line, text="Undo", bg=self.colors["BG"], fg=self.colors["ACCENT"], font=("Segoe UI", 9), cursor="hand2")
            undo.pack(side="left")
            undo.bind("<Button-1>", lambda e, one=one: self._do("Undo…", lambda done: schedule.undo_skip(one, done)))
        can = schedule.can_change()
        if can or schedule.channel is None or not schedule.read_at:
            self.allow.pack_forget()
        else:
            twitch = self.plugin.twitch
            self.allow_text.configure(text=twitch.allowing or "Changing your schedule needs one more Twitch permission. Reading it works already.")
            self.allow_btn.configure(text="Open it again" if twitch.allowing else "Allow…")
            self.allow.pack(fill="x", pady=(10, 0), before=self.lower)
        self._buttons()
        self._show_vacation()

    def _chosen(self):
        chosen = self.list.selection()
        return self._rows.get(chosen[0]) if chosen else None

    def _buttons(self):
        can, row = self.schedule.can_change(), self._chosen()
        self.add_btn.state(["!disabled" if can else "disabled"])
        for button in (self.change_btn, self.remove_btn):
            button.state(["!disabled" if can and row is not None else "disabled"])
        self.skip_btn.state(["!disabled" if can and row is not None and row["weekly"] and row["next"] is not None else "disabled"])
        self.vacation_btn.state(["!disabled" if can else "disabled"])

    def _do(self, saying, work):
        """work(done): done(problem or "")."""
        self.told.configure(text=saying)
        work(lambda problem: self.alive() and self.told.configure(text=problem or "Done: Twitch has it."))

    def _add(self):
        StreamWindow(self, None)

    def _change(self):
        row = self._chosen()
        if row is not None and self.schedule.can_change():
            StreamWindow(self, row)

    def _skip(self):
        row = self._chosen()
        if row is not None:
            one = row["next"]
            self._do(f"Not on {DAYS[local(one['start']).weekday()]} {local(one['start']).day} {MONTHS[local(one['start']).month - 1]}…",
                     lambda done: self.schedule.skip_next(row, done))

    def _remove(self):
        row = self._chosen()
        if row is None:
            return
        what = self.schedule.about(row["next"] or row)
        if messagebox.askyesno("Remove", f"Take {what} out of your schedule on Twitch?" + (" Every week of it goes." if row["weekly"] else ""),
                               parent=self.win):
            self._do("Removing…", lambda done: self.schedule.remove(row, done))

    def _allow(self):
        twitch = self.plugin.twitch
        if twitch is not None:
            twitch.ask_permission()
            self.win.after(500, self.schedule_changed)

    def _open_twitch(self):
        login = (getattr(self.plugin.twitch, "login", "") or self.plugin.streamer).casefold().replace(" ", "")
        webbrowser.open(f"https://www.twitch.tv/{login}/schedule")

    # ------------------------------------------------------------ vacation
    def _vacation_part(self, parent):
        c = self.colors
        ttk.Label(parent, text="VACATION", style="Section.TLabel").pack(anchor="w", pady=(0, 8))
        self.away = tk.BooleanVar(self.win, False)
        ttk.Checkbutton(parent, text="I'm away", variable=self.away, takefocus=0, command=self._away_ticked).pack(anchor="w")
        row = ttk.Frame(parent)
        row.pack(anchor="w", pady=(6, 0), padx=(22, 0))
        ttk.Label(row, text="from").pack(side="left")
        self.away_from = entry(c, row, "", 12)
        self.away_from.pack(side="left", padx=6, ipady=3)
        ttk.Label(row, text="to").pack(side="left")
        self.away_to = entry(c, row, "", 12)
        self.away_to.pack(side="left", padx=6, ipady=3)
        self.vacation_btn = ttk.Button(parent, text="Put it on Twitch", takefocus=0, command=self._keep_vacation)
        self.vacation_btn.pack(anchor="w", pady=(8, 0), padx=(22, 0))
        self.away_told = ttk.Label(parent, style="Muted.TLabel", wraplength=HALF, justify="left")
        self.away_told.pack(anchor="w", pady=(4, 0))
        ttk.Label(parent, style="Muted.TLabel", wraplength=HALF, justify="left",
                  text="Such as 30-12-2026. While it's on, Twitch shows no streams in that time and !schedule says when you're back.").pack(anchor="w", pady=(4, 0))

    def _show_vacation(self):
        vacation = self.schedule.vacation
        self.away.set(vacation is not None)
        if vacation is not None and self.win.focus_get() not in (self.away_from, self.away_to):
            for box, moment in ((self.away_from, vacation[0]), (self.away_to, vacation[1] - 1)):
                box.delete(0, "end")
                box.insert(0, day_text(moment))

    def _away_ticked(self):
        if self.away.get():
            if not self.away_from.get().strip():
                self.away_from.insert(0, day_text(time.time()))
            self.away_to.focus_set()
            self.away_told.configure(text="Fill in the days, then “Put it on Twitch”.")
        elif self.schedule.vacation is not None:
            self.away_told.configure(text="Ending it…")
            self.schedule.set_vacation(None, None, lambda problem: self.alive() and self.away_told.configure(text=problem or "No vacation any more."))
        else:
            self.away_told.configure(text="")

    def _keep_vacation(self):
        start, end = read_day(self.away_from.get()), read_day(self.away_to.get())
        if start is None or end is None:
            self.away_told.configure(text="Type the days as 30-12-2026.")
            return
        if end < start:
            self.away_told.configure(text="The last day is before the first.")
            return
        self.away.set(True)
        self.away_told.configure(text="Sending…")
        begin = max(start.timestamp(), time.time() + 60)
        self.schedule.set_vacation(begin, end.timestamp() + 86400,
                                   lambda problem: self.alive() and self.away_told.configure(text=problem or f"Away until {date(end.timestamp())}."))

    # ------------------------------------------------------------ Discord
    def _discord_part(self, parent):
        c, schedule = self.colors, self.schedule
        ttk.Label(parent, text="ON DISCORD", style="Section.TLabel").pack(anchor="w", pady=(0, 8))
        self.post = tk.BooleanVar(self.win, schedule.rule("post"))
        ttk.Checkbutton(parent, text="Post the week on Discord", variable=self.post, takefocus=0,
                        command=lambda: schedule.change_rule("post", bool(self.post.get()))).pack(anchor="w")
        row = ttk.Frame(parent)
        row.pack(anchor="w", pady=(6, 0), padx=(22, 0))
        ttk.Label(row, text="every").pack(side="left")
        self.post_day = Choice(row, dict(enumerate(DAYS)), schedule.rule("post_day"), 11,
                               lambda: schedule.change_rule("post_day", self.post_day.value))
        self.post_day.pack(side="left", padx=6)
        ttk.Label(row, text="at").pack(side="left")
        self.post_time = Choice(row, {t: t for t in POST_TIMES}, schedule.rule("post_time"), 6,
                                lambda: schedule.change_rule("post_time", self.post_time.value))
        self.post_time.pack(side="left", padx=6)
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=(10, 0))
        ttk.Label(row, text="Webhook").pack(side="left")
        self.hook = Choice(row, {False: "Same as the live message", True: "Another webhook…"}, schedule.rule("own_hook"), 22, self._hook_chosen)
        self.hook.pack(side="right")
        self.own = ttk.Frame(parent)
        line = ttk.Frame(self.own)
        line.pack(fill="x")
        self.own_link = entry(c, line, schedule.own_link, 26)
        self.own_link.configure(show="•")
        self.own_link.pack(side="left", ipady=3)
        self.own_link.bind("<FocusOut>", lambda e: self._keep_link())
        self.own_link.bind("<Return>", lambda e: self._keep_link())
        ttk.Label(self.own, style="Muted.TLabel", wraplength=HALF, justify="left",
                  text="Its own link, such as for a #schedule channel. Kept encrypted on this PC.").pack(anchor="w", pady=(4, 0))
        ttk.Button(self.own, text="Same name and picture as the live message", takefocus=0, command=self._same_look).pack(anchor="w", pady=(6, 0))
        self.same_note = ttk.Label(parent, style="Muted.TLabel", wraplength=HALF, justify="left",
                                   text="With the webhook of Settings › Discord: no new link needed.")
        row = self.post_row = ttk.Frame(parent)
        row.pack(fill="x", pady=(10, 0))
        ttk.Button(row, text="Post it now", takefocus=0, command=self._post_now).pack(side="left")
        self.post_told = ttk.Label(parent, style="Muted.TLabel", wraplength=HALF, justify="left")
        self.post_told.pack(anchor="w", pady=(4, 0))
        ttk.Label(parent, style="Muted.TLabel", wraplength=HALF, justify="left",
                  text="!schedule is under Commands, with its own texts. {schedule.next}, {schedule.when}, {schedule.week} and "
                       "{schedule.back} work in every text, also in timers and the live message.").pack(anchor="w", pady=(12, 0))
        self._hook_chosen(keep=False)

    def _hook_chosen(self, keep=True):
        if keep:
            self.schedule.change_rule("own_hook", self.hook.value)
        if self.hook.value:
            self.same_note.pack_forget()
            self.own.pack(fill="x", pady=(6, 0), before=self.post_row)
        else:
            self.own.pack_forget()
            self.same_note.pack(anchor="w", pady=(4, 0), before=self.post_row)

    def _keep_link(self):
        problem = self.schedule.set_own_link(self.own_link.get())
        self.post_told.configure(text=problem or ("Kept, encrypted on this PC." if self.schedule.own_link else ""))

    def _same_look(self):
        self._keep_link()
        self.post_told.configure(text="Sending…")
        self.schedule.same_look(lambda problem: self.alive() and self.post_told.configure(text=problem or "Done: the same name and picture."))

    def _post_now(self):
        if self.hook.value:
            self._keep_link()
        self.post_told.configure(text="Sending…")
        self.schedule.read(lambda: self.schedule.post(lambda problem: self.alive() and self.post_told.configure(text=problem or "Posted.")))


class StreamWindow:
    """Add a stream, or change one (row)."""

    def __init__(self, page, row):
        self.page, self.row, self.schedule = page, row, page.schedule
        c, over = page.colors, page.win
        self.games = {}                 # name -> id, of the last search
        shown = (row["next"] or row) if row is not None else None
        win = self.win = page.plugin.api.open_window("Change a stream" if row else "Add a stream", "420x470")
        win.transient(over)
        win.geometry(f"+{max(0, over.winfo_rootx() + (over.winfo_width() - 420) // 2)}+{max(0, over.winfo_rooty() + 60)}")
        whole = ttk.Frame(win, padding=(20, 16))
        whole.pack(fill="both", expand=True)

        def line(label):
            frame = ttk.Frame(whole)
            frame.pack(fill="x", pady=(0, 8))
            ttk.Label(frame, text=label).pack(side="left")
            return frame
        then = local(shown["start"]) if shown else None
        self.day = Choice(line("Day"), dict(enumerate(DAYS)), then.weekday() if then else 4, 18)
        self.day.pack(side="right")
        self.starts = entry(c, line("Starts"), f"{then:%H:%M}" if then else "20:00", 20)
        self.starts.pack(side="right", ipady=3)
        minutes = round(((shown["end"] or shown["start"] + 7200) - shown["start"]) / 60) if shown else 120
        lengths = {n: length_words(n) for n in LENGTHS}
        self.length = Choice(line("Length"), lengths, minutes, 18, unknown=length_words)
        self.length.pack(side="right")
        game_line = line("Game")
        self.game = ttk.Combobox(game_line, width=19, values=[shown["game"]] if shown and shown["game"] else [])
        self.game.pack(side="right")
        self.game.insert(0, shown["game"] if shown else "")
        if shown and shown["game"]:
            self.games[shown["game"]] = shown["game_id"]
        self.game.bind("<Return>", lambda e: self._find())
        self.game.bind("<FocusOut>", lambda e: self._find(quiet=True))
        self.game.bind("<<ComboboxSelected>>", lambda e: self.game.selection_clear())
        ttk.Label(whole, text="Type a game and press Enter to find it on Twitch.", style="Muted.TLabel").pack(anchor="e", pady=(0, 8))
        self.title = entry(c, line("Title"), shown["title"] if shown else "", 20)
        self.title.pack(side="right", ipady=3)
        self.weekly = tk.BooleanVar(win, row["weekly"] if row else True)
        ttk.Checkbutton(whole, text="Every week", variable=self.weekly, takefocus=0).pack(anchor="w", pady=(4, 0))
        ttk.Label(whole, style="Muted.TLabel", wraplength=380, justify="left",
                  text="Only once (no tick): Twitch allows that for partners and affiliates only.").pack(anchor="w", pady=(2, 0))
        ttk.Label(whole, style="Muted.TLabel", wraplength=380, justify="left",
                  text=f"Times are in your own time zone ({time_zone()}). Viewers see theirs on Twitch.").pack(anchor="w", pady=(8, 0))
        self.told = ttk.Label(whole, style="Muted.TLabel", wraplength=380, justify="left")
        self.told.pack(anchor="w", pady=(8, 0))
        buttons = ttk.Frame(whole)
        buttons.pack(side="bottom", fill="x")
        self.ok = ttk.Button(buttons, text="Save" if row else "Add", style="Accent.TButton", command=self._keep)
        self.ok.pack(side="left")
        ttk.Button(buttons, text="Cancel", command=win.destroy).pack(side="left", padx=8)
        win.bind("<Escape>", lambda e: win.destroy())
        wait_over(win)

    def _find(self, quiet=False):
        name = self.game.get().strip()
        if not name or name in self.games:
            return

        def found(games):
            if not self.win.winfo_exists():
                return
            self.games.update({game["name"]: game["id"] for game in games})
            self.game.configure(values=[game["name"] for game in games])
            if games and not quiet:
                self.game.event_generate("<Down>")
            elif not games:
                self.told.configure(text=f"Twitch has no game called “{name}”.")
        self.schedule.find_games(name, found)

    def _keep(self):
        found = re.fullmatch(r"\s*(\d{1,2})[:.](\d{2})\s*", self.starts.get())
        if not found or int(found[1]) > 23 or int(found[2]) > 59:
            self.told.configure(text="Type the time as 20:00.")
            return
        name = self.game.get().strip()
        game_id = self.games.get(name, "")
        if name and not game_id:
            def again(games):
                if self.win.winfo_exists():
                    self.games.update({game["name"]: game["id"] for game in games})
                    exact = next((game for game in games if game["name"].casefold() == name.casefold()), games[0] if games else None)
                    if exact is None:
                        self.told.configure(text=f"Twitch has no game called “{name}”.")
                        return
                    self.game.set(exact["name"])
                    self.games[exact["name"]] = exact["id"]
                    self._keep()
            self.told.configure(text="Finding the game…")
            self.schedule.find_games(name, again)
            return
        start = next_day(self.day.value, int(found[1]), int(found[2]))
        if self.row is not None and not self.weekly.get() and self.row["weekly"] is False:
            # (one that isn't weekly keeps its date if the day is the same)
            old = local((self.row["next"] or self.row)["start"])
            if old.weekday() == self.day.value:
                start = old.replace(hour=int(found[1]), minute=int(found[2])).timestamp()
        self.ok.state(["disabled"])
        self.told.configure(text="Sending to Twitch…")

        def done(problem):
            if not self.win.winfo_exists():
                return
            if problem:
                self.ok.state(["!disabled"])
                self.told.configure(text=problem)
            else:
                self.page.told.configure(text=f"Done: {day_time(start)} is in your schedule.")
                self.win.destroy()
        if self.row is None:
            self.schedule.add(start, self.length.value, self.weekly.get(), self.title.get().strip(), game_id, done)
        else:
            self.schedule.change(self.row, start, self.length.value, self.weekly.get(), self.title.get().strip(), game_id, done)
