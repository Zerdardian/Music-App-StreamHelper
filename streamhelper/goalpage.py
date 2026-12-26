"""The page Goals (see goals.py): a card for each goal, ＋ A goal, and the window of one goal (The goal, Its look, Reached, In chat)."""

import copy
import time
import tkinter as tk
from tkinter import colorchooser, messagebox, simpledialog, ttk

from .editor import Choice
from .goals import COLORS, COUNTS, ENDS, FROM, ICONS, KINDS, LOOKS, THEN, kind_name
from .textbox import entry

ORANGE, GREEN, RED, GOLD = "#e0a030", "#1db954", "#e05a5a", "#e0b040"
WIDE = 600


def number(text, standard, least=1, most=10_000_000):
    try:
        return max(least, min(most, int(str(text).replace(",", "").strip())))
    except ValueError:
        return standard


def day(moment):
    return time.strftime("%d %b", time.localtime(moment)).lstrip("0") if moment else ""


def about(goal):
    """Such as “437 / 500 · all followers”."""
    now, kind = max(0, goal["count"] - goal["offset"]), goal["kind"]
    whom = {"follows": {"all": "all followers", "new": "new followers"}, "subs": {"all": "subs right now", "new": "new subs"},
            "bits": {"new": "Bits", "stream": "Bits this stream"}}[kind][goal["from"]]
    if kind == "subs" and goal["counts"] == "points":
        whom = whom.replace("subs", "sub points")
    parts = [f"{now:,} / {goal['target']:,}", whom]
    if goal["from"] != "all" and goal["began"] and goal["from"] != "stream":
        parts.append("since " + day(goal["began"]))
    if goal["ends"] == "date" and goal["end_date"]:
        parts.append("ends " + day(goal["end_date"]))
    if goal["done"]:
        parts.append("ended")
    elif goal["reached"]:
        parts.append("reached!")
    return " · ".join(parts)


class Segments(tk.Frame):
    """Buttons next to each other, one of them chosen: {value: text}."""

    def __init__(self, parent, colors, choices, now, changed=None):
        super().__init__(parent, bg=colors["BG"])
        self.colors, self.value, self.changed, self.buttons = colors, now, changed, {}
        for value, text in choices.items():
            button = tk.Label(self, text=text, font=("Segoe UI", 9), padx=12, pady=4, cursor="hand2")
            button.pack(side="left", padx=(0, 4))
            button.bind("<Button-1>", lambda e, value=value: self.choose(value))
            self.buttons[value] = button
        self._mark()

    def choose(self, value):
        self.value = value
        self._mark()
        if self.changed is not None:
            self.changed()

    def _mark(self):
        c = self.colors
        for value, button in self.buttons.items():
            on = value == self.value
            button.configure(bg=c["ACCENT"] if on else c["PANEL"], fg="#ffffff" if on else c["FG"],
                             font=("Segoe UI Semibold" if on else "Segoe UI", 9))


class GoalsPage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.win, self.colors = pages, pages.plugin, pages.win, pages.colors
        self.goals = self.plugin.goals
        c = self.colors
        head = ttk.Frame(page)
        head.pack(fill="x")
        ttk.Label(head, text="Your own goals for followers, subs and Bits. Each goal is a source of its own in OBS.", style="Muted.TLabel").pack(side="left")
        self.add = ttk.Button(head, text="＋ A goal ▾", style="Accent.TButton", takefocus=0, command=self._add_menu)
        self.add.pack(side="right")
        self.problem = ttk.Label(page, foreground=ORANGE, wraplength=WIDE, justify="left")
        self.problem.pack(anchor="w", pady=(6, 0))
        self.list = ttk.Frame(page)
        self.list.pack(fill="x", pady=(6, 0))
        self.empty = ttk.Label(page, style="Muted.TLabel", wraplength=WIDE, justify="left",
                               text="No goals yet. ＋ A goal makes one: for followers, subs or Bits, as many as you like.")
        self.note = ttk.Label(page, style="Muted.TLabel", wraplength=WIDE, justify="left",
                              text="Each goal is a source of its own in OBS: Copy link or Add to OBS. In commands: {goal.1.now}, "
                                   "{goal.1.target}, {goal.1.left} and {goal.1.text} (goal.2 for the 2nd, and so on).")
        self.note.pack(anchor="w", pady=(4, 0))
        self.told = ttk.Label(page, style="Muted.TLabel", wraplength=WIDE, justify="left")
        self.told.pack(anchor="w", pady=(4, 0))
        self.cards, self._shown = {}, None
        self.goals.listeners.append(self._changed)
        self.refresh()

    def alive(self):
        return self.list.winfo_exists()

    def _changed(self):
        if not self.alive():
            raise RuntimeError("gone")
        self.refresh()

    def _add_menu(self):
        menu = tk.Menu(self.win, tearoff=0)
        for kind, name in KINDS.items():
            menu.add_command(label=name, command=lambda kind=kind: self.edit(self.goals.new(kind)))
        menu.tk_popup(self.add.winfo_rootx(), self.add.winfo_rooty() + self.add.winfo_height())

    def edit(self, goal):
        GoalEditor(self.plugin, self.win, goal, self.refresh)

    # ------------------------------------------------------------ the cards
    def refresh(self, *args):
        if not self.alive():
            return
        goals = self.goals.all
        self.problem.configure(text=self.goals.missing() if goals else "")
        ids = [goal["id"] for goal in goals]
        if ids != self._shown:
            self._shown = ids
            for child in self.list.winfo_children():
                child.destroy()
            self.cards = {goal["id"]: self._card(goal) for goal in goals}
            self.empty.pack_forget()
            if not goals:
                self.empty.pack(anchor="w", pady=(4, 0), before=self.note)
        for goal in goals:
            self._fill(goal, self.cards[goal["id"]])

    def _card(self, goal):
        c = self.colors
        card = tk.Frame(self.list, bg=c["PANEL"], padx=12, pady=10, highlightthickness=1, highlightbackground=c["TRACK_BG"])
        card.pack(fill="x", pady=(0, 8))
        top = tk.Frame(card, bg=c["PANEL"])
        top.pack(fill="x")
        parts = {"icon": tk.Label(top, bg=c["PANEL"], font=("Segoe UI Emoji", 12)),
                 "text": tk.Label(top, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI Semibold", 10), anchor="w")}
        parts["icon"].pack(side="left")
        parts["text"].pack(side="left", padx=(6, 0), fill="x", expand=True)
        parts["on"] = tk.BooleanVar(self.win, goal["on"])
        ttk.Checkbutton(top, text="On", variable=parts["on"], takefocus=0,
                        command=lambda: self.goals.turn(goal["id"], parts["on"].get())).pack(side="right")
        parts["kind"] = tk.Label(top, bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9))
        parts["kind"].pack(side="right", padx=(0, 10))
        parts["bar"] = tk.Canvas(card, height=6, bg=c["BG"], highlightthickness=0)
        parts["bar"].pack(fill="x", pady=(7, 4))
        parts["bar"].bind("<Configure>", lambda e: self._fill(self.goals.get(goal["id"]), parts) if self.goals.get(goal["id"]) else None)
        row = tk.Frame(card, bg=c["PANEL"])
        row.pack(fill="x")
        parts["about"] = tk.Label(row, bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9), anchor="w")
        parts["about"].pack(side="left", fill="x", expand=True)
        more = ttk.Button(row, text="⋯", width=3, takefocus=0)
        more.configure(command=lambda: self._more(goal["id"], more))
        more.pack(side="right")
        ttk.Button(row, text="Change…", takefocus=0, command=lambda: self.edit(copy.deepcopy(self.goals.get(goal["id"])))).pack(side="right", padx=(0, 6))
        parts["add"] = ttk.Button(row, text="Add to OBS", takefocus=0, command=lambda: self._add_to_obs(goal["id"], parts["add"]))
        parts["add"].pack(side="right", padx=(0, 6))
        parts["copy"] = ttk.Button(row, text="Copy link", takefocus=0, command=lambda: self._copy(goal["id"], parts["copy"]))
        parts["copy"].pack(side="right", padx=(0, 6))
        return parts

    def _fill(self, goal, parts):
        own = goal["color"] or COLORS[goal["kind"]]
        parts["icon"].configure(text=("🏆 " if goal["reached"] else "") + ICONS[goal["kind"]], fg=GOLD if goal["reached"] else own)
        parts["text"].configure(text=goal["text"] or kind_name(goal))
        parts["kind"].configure(text=kind_name(goal))
        parts["on"].set(goal["on"])
        parts["about"].configure(text=about(goal))
        bar, c = parts["bar"], self.colors
        wide = max(1, bar.winfo_width())
        part = min(1.0, max(0, goal["count"] - goal["offset"]) / max(1, goal["target"]))
        bar.delete("all")
        bar.create_rectangle(0, 0, wide * part, 6, fill=GOLD if goal["reached"] else own, width=0)
        for name in ("copy", "add"):
            parts[name].configure(state="normal" if self.goals.obs is not None else "disabled")

    def _copy(self, number, button):
        goal = self.goals.get(number)
        if goal is None:
            return
        self.win.clipboard_clear()
        self.win.clipboard_append(self.goals.link(goal))
        button.configure(text="Copied")
        self.win.after(1500, lambda: button.winfo_exists() and button.configure(text="Copy link"))

    def _add_to_obs(self, number, button):
        goal, obs = self.goals.get(number), self.goals.obs
        effects = self.plugin.effects
        if goal is None or obs is None:
            return
        if effects is None or not effects.connected:
            self.told.configure(text="OBS isn't connected: open OBS (OBS overlay connects with it, see its page Scenes), or use Copy link.",
                                foreground=ORANGE)
            return
        name = f"Goal {number}: {goal['text'] or kind_name(goal)}"[:60]

        def done(problem):
            if self.alive():
                self.told.configure(text=f"“{name}” is in the scene that's on in OBS." if not problem else f"It couldn't be added: {problem}.",
                                    foreground=GREEN if not problem else ORANGE)
        obs.add(number, name, goal["look"], done, obs.style_name(goal["style"]) if goal["style"] else "")

    def _more(self, number, button):
        goal = self.goals.get(number)
        if goal is None:
            return
        menu = tk.Menu(self.win, tearoff=0)
        menu.add_command(label="Start again from 0", command=lambda: self.goals.start_again(number))
        menu.add_command(label="Change the count…", command=lambda: self._set_count(number))
        if not goal["done"]:
            menu.add_command(label="End it now (" + THEN[goal["then"]].lower().replace("higher by", f"+{goal['step']}") + ")",
                             command=lambda: self.goals.end(number))
        menu.add_separator()
        menu.add_command(label="Remove…", command=lambda: self._remove(number))
        menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())

    def _set_count(self, number):
        goal = self.goals.get(number)
        if goal is None:
            return
        now = simpledialog.askinteger("Change the count", f"What “{goal['text'] or kind_name(goal)}” is at now:", parent=self.win,
                                      initialvalue=max(0, goal["count"] - goal["offset"]), minvalue=0)
        if now is not None:
            self.goals.set_count(number, now)

    def _remove(self, number):
        goal = self.goals.get(number)
        if goal is not None and messagebox.askyesno("Remove a goal", f"Remove “{goal['text'] or kind_name(goal)}”? Its source in OBS "
                                                    "shows nothing any more.", parent=self.win):
            self.goals.remove(number)


TABS = ("The goal", "Its look", "Reached", "In chat")


class GoalEditor:
    def __init__(self, plugin, over, goal, changed):
        self.plugin, self.goals, self.changed = plugin, plugin.goals, changed
        self.goal = goal
        self.colors = c = plugin.api.colors()
        title = f"A goal · {goal['text']}" if goal["id"] else f"A new goal · {kind_name(goal)}"
        win = self.win = plugin.api.open_window(title, "620x600")
        win.transient(over)
        win.minsize(560, 520)
        whole = ttk.Frame(win, padding=(18, 12))
        whole.pack(fill="both", expand=True)
        buttons = ttk.Frame(whole)
        buttons.pack(side="bottom", fill="x", pady=(12, 0))
        ttk.Button(buttons, text="Try it", takefocus=0, command=self._try).pack(side="left")
        ttk.Button(buttons, text="Save", style="Accent.TButton", takefocus=0, command=self._save).pack(side="right")
        ttk.Button(buttons, text="Cancel", takefocus=0, command=win.destroy).pack(side="right", padx=(0, 8))
        self.wrong = ttk.Label(whole, foreground=ORANGE, wraplength=560, justify="left")
        self.wrong.pack(side="bottom", anchor="w")
        self.tabs = Segments(whole, c, {name: name for name in TABS}, TABS[0], self._tab)
        self.tabs.pack(anchor="w", pady=(0, 10))
        self.pages = {name: ttk.Frame(whole) for name in TABS}
        self.widgets = {}
        self._build_goal()
        self._build_look()
        self._build_reached()
        self._build_chat()
        self._tab()

    def _tab(self):
        for name, page in self.pages.items():
            page.pack(fill="both", expand=True) if name == self.tabs.value else page.pack_forget()

    def _row(self, page, text, width=16):
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(0, 8))
        ttk.Label(row, text=text, width=width, style="Muted.TLabel").pack(side="left")
        return row

    def _tick(self, page, key, text, **pack):
        var = self.widgets[key] = tk.BooleanVar(self.win, self.goal[key])
        box = ttk.Checkbutton(page, text=text, variable=var, takefocus=0)
        box.pack(anchor="w", pady=(0, 4), **pack)
        return box

    # ------------------------------------------------------------ The goal
    def _build_goal(self):
        """(Again after Kind changed: what's under it depends on it.)"""
        page, goal, c, w = self.pages["The goal"], self.goal, self.colors, self.widgets
        for child in page.winfo_children():
            child.destroy()
        row = self._row(page, "Kind")
        w["kind"] = Segments(row, c, KINDS, goal["kind"], self._kind_changed)
        w["kind"].pack(side="left")
        row = self._row(page, "Its text")
        w["text"] = entry(c, row, goal["text"], 40)
        w["text"].pack(side="left", ipady=3)
        row = self._row(page, "Goal")
        w["target"] = entry(c, row, f"{goal['target']}", 10)
        w["target"].pack(side="left", ipady=3)
        if goal["kind"] == "subs":
            row = self._row(page, "Counts")
            w["counts"] = Segments(row, c, COUNTS, goal["counts"])
            w["counts"].pack(side="left")
            ttk.Label(page, style="Muted.TLabel", text="Sub points: Tier 1 = 1 · Tier 2 = 2 · Tier 3 = 6, as Twitch counts them").pack(
                anchor="w", padx=(118, 0), pady=(0, 8))
        row = self._row(page, "From")
        w["from"] = Choice(row, FROM[goal["kind"]], goal["from"] if goal["from"] in FROM[goal["kind"]] else next(iter(FROM[goal["kind"]])), 24)
        w["from"].pack(side="left")
        log = tk.Label(page, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 9), justify="left", anchor="w", padx=10, pady=8)
        log.pack(fill="x", pady=(0, 8))
        self._log(log)
        if goal["kind"] == "subs":
            self._tick(page, "gifts", "Gifted subs count too")
            self._tick(page, "own", "Count my own sub (only with All subs right now)")
        if goal["kind"] == "bits":
            self._tick(page, "powerups", "Bits for Power-ups and rewards count too")
        row = self._row(page, "Ends")
        w["ends"] = Choice(row, ENDS, goal["ends"], 18, self._ends_changed)
        w["ends"].pack(side="left")
        w["end_date"] = entry(c, row, time.strftime("%Y-%m-%d", time.localtime(goal["end_date"])) if goal["end_date"] else "", 12)
        row = self._row(page, "Then")
        w["then"] = Choice(row, THEN, goal["then"], 20, self._ends_changed)
        w["then"].pack(side="left")
        w["step"] = entry(c, row, f"{goal['step']}", 6)
        self._ends_changed()

    def _log(self, label):
        goal = self.goal
        lines = []
        if goal["id"]:
            now = max(0, goal["count"] - goal["offset"])
            lines.append(f"Now {now:,}" + (f" (Twitch said {goal['twitch']:,}, looked at {time.strftime('%H:%M', time.localtime(goal['checked']))})"
                                            if goal["twitch"] is not None and goal["checked"] else ""))
            for one in goal["log"][:5]:
                change = one["change"]
                sign = f"+{change:,}" if change > 0 else f"−{-change:,}" if change < 0 else "·"
                lines.append(f"{sign}  {one['what']} · {time.strftime('%H:%M', time.localtime(one['at']))}")
        else:
            lines.append("What counts shows here once it's saved." + (
                " All followers and all subs start from Twitch's own total." if goal["kind"] != "bits" else ""))
        label.configure(text="\n".join(lines))

    def _kind_changed(self):
        was = self.goal["kind"]
        self._collect()
        kind = self.widgets["kind"].value
        if kind != was:
            fresh = self.goals.new(kind)
            standard = {one["text"] for one in (self.goals.new(k) for k in KINDS)}
            self.goal.update(kind=kind, **{"from": fresh["from"]})
            if self.goal["text"] in standard:
                self.goal.update(text=fresh["text"], target=fresh["target"])
        self._build_goal()

    def _ends_changed(self):
        w = self.widgets
        w["end_date"].pack(side="left", padx=(8, 0), ipady=3) if w["ends"].value == "date" else w["end_date"].pack_forget()
        w["step"].pack(side="left", padx=(8, 0), ipady=3) if w["then"].value == "next" else w["step"].pack_forget()

    # ------------------------------------------------------------ Its look
    def _build_look(self):
        page, goal, c, w = self.pages["Its look"], self.goal, self.colors, self.widgets
        row = self._row(page, "Look", 10)
        w["look"] = Segments(row, c, LOOKS, goal["look"])
        w["look"].pack(side="left")
        row = self._row(page, "Colour", 10)
        self.swatch = tk.Label(row, width=2, bg=goal["color"] or COLORS[goal["kind"]])
        self.swatch.pack(side="left", padx=(0, 8))
        self.color = goal["color"]
        ttk.Button(row, text="Its own…", takefocus=0, command=self._pick_color).pack(side="left")
        ttk.Button(row, text="Standard", takefocus=0, command=lambda: self._set_color("")).pack(side="left", padx=(6, 0))
        row = self._row(page, "Style", 10)
        obs = self.goals.obs
        styles = obs.styles if obs is not None else {"": "As my other sources"}
        w["style"] = Choice(row, styles, goal["style"], 28, unknown=lambda v: "A style that's gone")
        w["style"].pack(side="left")
        self._tick(page, "hide", "Hide it while nothing changes (it comes back on a change)")
        self._tick(page, "last_one", "Show the last one who helped (“+1 NightOwl”)")
        self.where = ttk.Label(page, style="Muted.TLabel", wraplength=560, justify="left")
        self.where.pack(anchor="w", pady=(8, 0))
        row = ttk.Frame(page)
        row.pack(anchor="w", pady=(8, 0))
        if obs is not None:
            ttk.Button(row, text="Edit the CSS of goals…", takefocus=0, command=obs.edit_css).pack(side="left")
        self._where()

    def _where(self):
        goal = self.goal
        number = f"/goal/{goal['id']}" if goal["id"] else "/goal/… (a number once it's saved)"
        self.where.configure(text=f"Its link: {number} · CSS: .goal.{goal['kind']}" + (
            "" if self.goals.obs is not None else "\nTurn on the plugin OBS overlay (1.14.0 or newer) to show it in OBS."))

    def _pick_color(self):
        found = colorchooser.askcolor(self.color or COLORS[self.goal["kind"]], parent=self.win, title="The colour of this goal")
        if found and found[1]:
            self._set_color(found[1])

    def _set_color(self, color):
        self.color = color
        self.swatch.configure(bg=color or COLORS[self.widgets["kind"].value])

    # ------------------------------------------------------------ Reached
    def _build_reached(self):
        page, goal, c, w = self.pages["Reached"], self.goal, self.colors, self.widgets
        self._tick(page, "confetti", "Gold with confetti, in its own source")
        self._tick(page, "sound_on", "A sound")
        row = ttk.Frame(page)
        row.pack(anchor="w", padx=(22, 0), pady=(0, 6))
        alerts = self.plugin.alert_list
        w["sound"] = Choice(row, alerts.sounds(), goal["sound"], 24, unknown=lambda v: v[5:] + " (not there)" if v.startswith("find:") else "A sound that's gone")
        w["sound"].pack(side="left")
        ttk.Button(row, text="Try", takefocus=0, command=self._try_sound).pack(side="left", padx=(6, 0))
        self._tick(page, "chat_on", "Say in chat")
        w["chat"] = entry(c, page, goal["chat"], 56)
        w["chat"].pack(anchor="w", padx=(22, 0), ipady=3)
        ttk.Label(page, style="Muted.TLabel", wraplength=540, justify="left",
                  text="{goal.text}, {goal.now}, {goal.target} and {goal.left} are this goal's. All of it happens at the goal itself, "
                       "in its own source: never in the alerts. Reached shows for 20 seconds before what comes then, unless it ends by hand.").pack(
            anchor="w", pady=(10, 0))

    def _try_sound(self):
        player, sound = self.plugin.player, self.widgets["sound"].value
        if player is not None and sound:
            player.play(sound, self.plugin.streamer, alert=True)

    # ------------------------------------------------------------ In chat
    def _build_chat(self):
        page = self.pages["In chat"]
        self.chat_words = ttk.Label(page, wraplength=560, justify="left")
        self.chat_words.pack(anchor="w")
        n = self.goal["id"] or "N"
        self.chat_words.configure(text=(
            f"In a command or a timer (such as !goals), these become what this goal is at now:\n\n"
            f"{{goal.{n}.now}}   how far it is\n{{goal.{n}.target}}   the goal\n{{goal.{n}.left}}   how many it still needs\n"
            f"{{goal.{n}.text}}   its text\n\nFor example: {{goal.{n}.text}}: {{goal.{n}.now}} of {{goal.{n}.target}}, {{goal.{n}.left}} to go!" +
            ("\n\n(N is its number, once it's saved.)" if not self.goal["id"] else "")))

    # ------------------------------------------------------------ Try, Save
    def _collect(self):
        w, goal = self.widgets, self.goal
        goal["kind"] = w["kind"].value
        goal["text"] = " ".join(w["text"].get().split())[:80]
        goal["target"] = number(w["target"].get(), goal["target"])
        if "counts" in w and w["counts"].winfo_exists():
            goal["counts"] = w["counts"].value
        goal["from"] = w["from"].value
        for key in ("gifts", "own", "powerups", "hide", "last_one", "confetti", "sound_on", "chat_on"):
            if key in w:
                goal[key] = bool(w[key].get())
        goal["ends"], goal["then"] = w["ends"].value, w["then"].value
        goal["step"] = number(w["step"].get(), goal["step"])
        goal["look"], goal["color"], goal["style"] = w["look"].value, self.color, w["style"].value
        goal["sound"], goal["chat"] = w["sound"].value, w["chat"].get().strip()[:400]
        text = w["end_date"].get().strip()
        try:
            goal["end_date"] = time.mktime(time.strptime(text, "%Y-%m-%d")) + 86399 if text else 0.0
        except ValueError:
            return "Type the end date like 2026-12-31."
        if goal["ends"] == "date" and not goal["end_date"]:
            return "Type the date it ends, like 2026-12-31."
        return ""

    def _try(self):
        problem = self._collect()
        self.wrong.configure(text=problem)
        if not problem:
            if self.goals.obs is None:
                self.wrong.configure(text="Turn on the plugin OBS overlay (1.14.0 or newer) to see it in OBS.")
            self.goals.try_it(self.goal)

    def _save(self):
        problem = self._collect()
        if problem:
            self.wrong.configure(text=problem)
            return
        self.goals.put(self.goal)
        self.win.destroy()
        self.changed()
