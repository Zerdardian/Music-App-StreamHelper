"""The tool Moderator, in the Tools panel or a window of its own: what AutoMod holds, what happened, one viewer, the chat and the counters
(see moderation.py). What the user presses here is always real, also in practice."""

import time
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, simpledialog, ttk

from .actions import counts_itself, every
from .moderation import HELD, HELD_FOR, OFF, PRACTICE, SECONDS, long
from .streamcommands import MONTHS
from .textbox import entry

RED, ORANGE, YELLOW = "#ff6b6b", "#e0a030", "#f2b84b"
SIDE, BOTH = 250, 640           # pixels: the width of the right side, and from what width it's next to the rest
FEW_ROWS, MOST_ROWS, MOST_COUNTERS, MOST_SAID = 7, 60, 6, 6
ROOMY = 620                     # pixels: from what width a line of the list has everything next to each other
TIMEOUTS = (10, 60, 300, 600, 3600, 86400)
LOOK_MODES = 30                 # seconds between asking Twitch how the chat is, while it's seen
FOLLOWERS, SLOW = 10, 10        # minutes and seconds, of the switches here
SAYS = {"deleted": "Message deleted", "warned": "Deleted, warned", "warning": "Warned", "banned": "Banned", "ended": "Can chat again", "allowed": "Allowed",
        "denied": "Denied"}
WOULD = {"deleted": "Would be deleted", "warned": "Would be warned", "warning": "Would be warned", "banned": "Would be banned",
         "ended": "Could chat again"}


def what(one):
    """(What happened, its colour or None)."""
    if one["what"] == "chat":
        return one["text"], None
    if one["what"] == "timeout":
        text = long(one["seconds"]).replace("minute", "min").replace("mins", "min").replace("seconds", "sec")
        return (f"Would get {text}", None) if one["practice"] else (f"Timeout {text}", ORANGE)
    return (WOULD.get(one["what"], SAYS[one["what"]]), None) if one["practice"] else (SAYS[one["what"]], RED if one["what"] == "banned" else None)


def why(one):
    return one["why"] + (" (practice)" if one["practice"] else "") + (f". Not done: {one['failed']}" if one["failed"] else "") + (
        " (undone)" if one["undone"] else "")


def follows(answer):
    if answer["followed"] is None:
        return "doesn't follow"
    then, now = datetime.fromtimestamp(answer["followed"]), datetime.now()
    return "follows since " + ("today" if then.date() == now.date() else f"{MONTHS[then.month - 1]}" + (f" {then.year}" if then.year != now.year else ""))


class ModTool:
    def __init__(self, plugin, host):
        self.plugin, self.api, self.host, self.moderation = plugin, plugin.api, host, plugin.moderation
        self.seen, self.viewer, self._soon, self._about, self._asked, self._now = False, None, False, {}, 0.0, {}
        self._all = self.roomy = False  # is the whole list shown, and is there room for everything on one line?
        c = self.colors = self.api.colors()
        win = self.win = host.frame
        self.bar = ttk.Scrollbar(win, orient="vertical")
        self.canvas = tk.Canvas(win, bg=c["BG"], highlightthickness=0, width=10, height=10, yscrollincrement=1, yscrollcommand=self.bar.set)
        self.bar.configure(command=self.canvas.yview)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inside = tk.Frame(self.canvas, bg=c["BG"])
        self._inside = self.canvas.create_window(0, 0, anchor="nw", window=self.inside)
        for widget in (self.inside, self.canvas):
            widget.bind("<Configure>", lambda e: self._fit())
        self.main, self.side = tk.Frame(self.inside, bg=c["BG"]), tk.Frame(self.inside, bg=c["BG"], width=SIDE)
        self.inside.columnconfigure(0, weight=1)
        self.status = self._text(self.main, "", c["MUTED"], 9)
        self.status.configure(wraplength=420, justify="left")
        self.held_title = self._title(self.main, "HELD BY AUTOMOD", 8)
        self.held = tk.Frame(self.main, bg=c["BG"])
        self.held.pack(fill="x")
        self._title(self.main, "WHAT HAPPENED")
        self.log = tk.Frame(self.main, bg=c["BG"])
        self.log.pack(fill="x")
        self.more = self._text(self.main, "", c["ACCENT"], 9)
        self.more.configure(cursor="hand2")
        self.more.bind("<Button-1>", lambda e: (setattr(self, "_all", not self._all), self._draw()))
        row = tk.Frame(self.main, bg=c["BG"])
        row.pack(fill="x", pady=(16, 6))
        ttk.Label(row, text="A VIEWER", style="Section.TLabel").pack(side="left")
        self.find = entry(c, row, "", 18)
        self.find.pack(side="right", ipady=3)
        self.find.bind("<Return>", lambda e: self._find())
        self._text(row, "Name", c["MUTED"], 9).pack(side="right", padx=8)
        self.person = tk.Frame(self.main, bg=c["PANEL"])
        self.person.pack(fill="x")
        self.told = self._text(self.main, "", c["MUTED"], 9)
        self.told.configure(wraplength=420, justify="left")
        self.told.pack(anchor="w", pady=(6, 0))
        self._chat()
        self._title(self.side, "COUNTERS")
        self.counters = tk.Frame(self.side, bg=c["PANEL"])
        self.counters.pack(fill="x")
        self.win.bind("<Destroy>", self._destroyed, add="+")
        self.moderation.tool = self
        self.refresh()
        self._tick()

    # ------------------------------------------------------------ for the player (see add_tool)
    def shown(self):
        self.seen = True
        self.moderation.look_modes()
        self._asked = time.monotonic()
        self._draw()

    def hidden(self):
        self.seen = False

    def closed(self):
        self.seen = False
        if self.moderation.tool is self:
            self.moderation.tool = None

    def _destroyed(self, event):
        if event.widget is self.win:
            self.closed()

    # ------------------------------------------------------------ parts
    def _text(self, parent, text, color, size=10, bold=False, width=None):
        label = tk.Label(parent, text=text, bg=parent.cget("bg"), fg=color, font=("Segoe UI", size, *(("bold",) if bold else ())), anchor="w")
        if width is not None:
            label.configure(width=width)
        return label

    @staticmethod
    def _title(page, text, top=16):
        label = ttk.Label(page, text=text, style="Section.TLabel")
        label.pack(anchor="w", pady=(top, 6))
        return label

    def _card(self, page, stripe=None):
        c = self.colors
        row = tk.Frame(page, bg=c["PANEL"])
        row.pack(fill="x", pady=(0, 4))
        if stripe:
            tk.Frame(row, bg=stripe, width=3).pack(side="left", fill="y")
        inside = tk.Frame(row, bg=c["PANEL"], padx=10, pady=5)
        inside.pack(side="left", fill="both", expand=True)
        return inside

    def _name(self, parent, name, color=None, width=None):
        """Clicking it shows that viewer."""
        label = self._text(parent, name, color or self.colors["FG"], 10, True, width)
        label.configure(cursor="hand2")
        label.bind("<Button-1>", lambda e: self.show(name))
        return label

    @staticmethod
    def _button(parent, text, does, style="TButton", side="left", pad=(0, 6)):
        button = ttk.Button(parent, text=text, takefocus=0, style=style, command=does)
        button.pack(side=side, padx=pad)
        return button

    def _fit(self):
        wide = self.canvas.winfo_width()
        both = wide >= BOTH
        if self._now.get("both") != both:
            self._now["both"] = both
            for frame in (self.main, self.side):
                frame.grid_forget()
            self.main.grid(row=0, column=0, sticky="new")
            self.side.grid(row=0 if both else 1, column=1 if both else 0, sticky="new", padx=(22, 0) if both else 0, pady=0 if both else (16, 0))
        roomy = wide - (SIDE + 22 if both else 0) >= ROOMY
        if roomy != self.roomy:
            self.roomy = roomy
            self._later()
        self.inside.columnconfigure(1, minsize=SIDE if both else 0)
        self.canvas.itemconfigure(self._inside, width=wide)
        for label in (self.status, self.told):
            label.configure(wraplength=max(200, wide - (SIDE + 40 if both else 20)))
        high = self.inside.winfo_reqheight()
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
        """The mouse wheel works on everything in it."""
        widget.bind("<MouseWheel>", self._wheel)
        for child in widget.winfo_children():
            self._rolls(child)

    def tell(self, text):
        if self.win.winfo_exists():
            self.told.configure(text=text)

    def _over(self, done=""):
        """For what the moderation calls when it's done."""
        return lambda problem: self.tell(f"{problem}." if problem else done)

    # ------------------------------------------------------------ the chat
    def _chat(self):
        c = self.colors
        self._title(self.side, "CHAT", 0)
        box = tk.Frame(self.side, bg=c["PANEL"], padx=12, pady=6)
        box.pack(fill="x")
        self.modes = {}
        for name, text, value in (("followers", f"Only followers ({FOLLOWERS} minutes)", FOLLOWERS), ("subs", "Only subs", True),
                                  ("emotes", "Only emotes", True), ("slow", f"Slow: {SLOW} seconds", SLOW)):
            row = tk.Frame(box, bg=c["PANEL"], cursor="hand2")
            row.pack(fill="x", pady=3)
            title = self._text(row, text, c["FG"])
            title.pack(side="left")
            on = self._text(row, "Off", c["MUTED"])
            on.pack(side="right")
            for widget in (row, title, on):
                widget.configure(cursor="hand2")
                widget.bind("<Button-1>", lambda e, name=name, value=value: self._mode(name, value))
            self.modes[name] = title, on, text
        row = tk.Frame(self.side, bg=c["BG"])
        row.pack(fill="x", pady=(8, 0))
        self.shield = self._button(row, "Shield", lambda: self.moderation.toggle_shield("you, in the tool", self._over()))
        self._button(row, "Clear chat…", self._clear)
        self._button(row, "Shoutout…", self._shoutout, pad=0)

    def _is_on(self, name):
        now = self.moderation.now
        return now is not None and (now[name] is not None if name == "followers" else bool(now[name]))

    def _mode(self, name, value):
        if self.moderation.now is None:
            self.tell("Twitch hasn't told how the chat is yet. Try it again in a moment.")
            self.moderation.look_modes()
            return
        off = {"followers": None, "slow": 0}.get(name, False)
        self.moderation.set_mode(name, off if self._is_on(name) else value, "you, in the tool", done=self._over())

    def _clear(self):
        if messagebox.askyesno("Clear chat", "Take all messages out of your chat, for everybody? They can't come back.", parent=self.win):
            self.moderation.clear_chat(self._over("The chat is empty."))

    def _shoutout(self):
        name = simpledialog.askstring("Shoutout", "For which channel?", parent=self.win, initialvalue=self.viewer["name"] if self.viewer else "")
        name = (name or "").strip().lstrip("@")
        channel = self.moderation.channel
        if not name or channel is None:
            return

        def found(answer, problem):
            if problem or not answer:
                self.tell("There's no such channel." if not problem else "Twitch didn't answer.")
                return
            channel.shoutout(answer["id"], lambda ok, problem: self.tell({
                "": f"A shoutout for {answer['name']}.", "permission": "Twitch has to allow shoutouts first."}.get(
                problem, "Twitch didn't do it: you have to be live, and it allows one each 2 minutes.")))
        channel.viewer(name, found)

    # ------------------------------------------------------------ one viewer
    def show(self, name):
        """This viewer, in A VIEWER."""
        person = self.moderation.named(name)
        self.viewer = person or {"name": name, "id": "", "said": (), "count": 0, "timeouts": 0, "login": name.casefold(), "roles": set()}
        name, channel = self.viewer["name"], self.moderation.channel
        key = name.casefold()
        self.tell("")
        self._draw()
        if channel is None or key in self._about:
            return

        def found(answer, problem):
            if problem == "permission":
                self._about[key] = {"text": ""}
            elif not problem:
                if len(self._about) > 500:
                    self._about.clear()
                self._about[key] = {"text": follows(answer) if answer else "isn't on Twitch", "id": answer["id"] if answer else ""}
            self._draw()
        channel.viewer(name, found, follows=True)

    def _find(self):
        name = self.find.get().strip().lstrip("@")
        if name:
            self.find.delete(0, "end")
            self.show(name)

    def chatted(self, person):
        """(They said something just now.)"""
        if self.viewer is not None and person["name"].casefold() == self.viewer["name"].casefold():
            self.viewer = person
            self._later()

    def _whom(self):
        """The viewer that's shown, with their id: also if they didn't say anything, or None."""
        viewer = self.viewer
        uid = viewer["id"] or self._about.get(viewer["name"].casefold(), {}).get("id", "")
        if not uid:
            self.tell(f"Twitch doesn't know {viewer['name']}.")
            return None
        return viewer if viewer["id"] else {**viewer, "id": uid}

    def _last_said(self):
        return next((said for said in reversed(self.viewer["said"]) if said["id"] and not said["gone"]), None)

    def _delete(self):
        said = self._last_said()
        if said is not None:
            self.moderation.delete(self.viewer, said["id"], "you, in the tool", self._over())

    def _warn(self):
        person = self._whom()
        reason = person and simpledialog.askstring("Warn", f"Why does {person['name']} get a warning? They read this, and have to accept it.", parent=self.win)
        if reason and reason.strip():
            self.moderation.warn(person, " ".join(reason.split()), "you, in the tool", self._over())

    def _timeouts(self):
        menu, button = tk.Menu(self.win, tearoff=False), self.timeout
        for seconds in TIMEOUTS:
            menu.add_command(label=SECONDS[seconds], command=lambda seconds=seconds: self.give_timeout(seconds))
        if self.viewer.get("until", 0) > time.monotonic():
            menu.add_separator()
            menu.add_command(label="End it", command=lambda: self._whom() and self.moderation.end(self._whom(), "you, in the tool", self._over()))
        menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())

    def give_timeout(self, seconds):
        person = self._whom()
        if person is not None:
            self.moderation.timeout(person, seconds, "", "you, in the tool", self._over())

    def _ban(self):
        person = self._whom()
        if person is not None and messagebox.askyesno("Ban", f"Ban {person['name']} from your chat? You can undo it in this tool.", parent=self.win):
            self.moderation.ban(person, "", "you, in the tool", self._over())

    def _permit(self):
        self.moderation.permit(self.viewer["login"])
        self.tell(f"{self.viewer['name']} can post one link in the next minute.")

    # ------------------------------------------------------------ now
    def refresh(self):
        self._later()

    def _later(self):
        if not self._soon and self.win.winfo_exists():
            self._soon = True
            self.win.after(80, self._draw_soon)

    def _draw_soon(self):
        self._soon = False
        if self.win.winfo_exists():
            self._draw()

    def _tick(self):
        """Every second: the time that's left of what's held, and what changed."""
        if not self.win.winfo_exists():
            return
        if self.seen:
            if time.monotonic() - self._asked > LOOK_MODES:
                self._asked = time.monotonic()
                self.moderation.look_modes()
            self._draw()
        self.win.after(1000, self._tick)

    def _changed(self, part, now):
        """Is this part different from what's drawn?"""
        if self._now.get(part) == now:
            return False
        self._now[part] = now
        return True

    def _draw(self):
        moderation, c = self.moderation, self.colors
        self.host.set_count(len(moderation.held))
        if not moderation.can(HELD):
            text = "Twitch has to allow moderating your chat first: Settings › Plugins › Stream helper › Moderation."
        elif not self.plugin.connected:
            text = "The plugin Twitch isn't connected."
        else:
            text = {PRACTICE: "In practice: your rules, commands and rewards touch nobody, and it's in the list what they would do. The buttons here are real.",
                    OFF: "Your rules are off. The buttons here work."}.get(moderation.mode, "")
        if text != self.status.cget("text") or not text:
            self.status.configure(text=text)
            if text:
                self.status.pack(anchor="w", before=self.held_title)
            else:
                self.status.pack_forget()
        drawn = [self._draw_held(), self._draw_log(), self._draw_person(), self._draw_counters()]
        for name, (title, on, text) in self.modes.items():
            is_on, now = self._is_on(name), moderation.now
            if name == "followers":
                text = f"Only followers ({long(now['followers'] * 60) if is_on and now['followers'] else 'all' if is_on else f'{FOLLOWERS} minutes'})"
            elif name == "slow" and is_on:
                text = f"Slow: {long(now['slow'])}"
            title.configure(text=text)
            on.configure(text="On" if is_on else "Off", fg=c["ACCENT" if is_on else "MUTED"])
        self.shield.configure(text="Shield is on" if moderation.shield else "Shield", style="Accent.TButton" if moderation.shield else "TButton")
        if any(drawn):
            self._rolls(self.inside)
            self.win.update_idletasks()
            self._fit()

    def _draw_held(self):
        c, them = self.colors, self.moderation.held
        self.held_title.configure(text=f"HELD BY AUTOMOD: {len(them)}" if them else "HELD BY AUTOMOD")
        if self._changed("held", (self.roomy, [one["id"] for one in them])):
            for child in self.held.winfo_children():
                child.destroy()
            self.left = {}
            if not them:
                self._text(self.held, "Nothing now.", c["MUTED"], 9).pack(anchor="w")
            for one in them:
                card = self._card(self.held, YELLOW)
                buttons = tk.Frame(card, bg=c["PANEL"])
                buttons.pack(**({"side": "right"} if self.roomy else {"side": "bottom", "fill": "x", "pady": (4, 2)}))
                self._button(buttons, "Deny", lambda one=one: self.moderation.answer_held(one, False, done=self._over()), side="right", pad=0)
                self._button(buttons, "Allow", lambda one=one: self.moderation.answer_held(one, True, done=self._over()), "Accent.TButton", "right")
                self.left[one["id"]] = self._text(buttons, "", c["MUTED"], 9)
                self.left[one["id"]].pack(side="right", padx=8)
                row = tk.Frame(card, bg=c["PANEL"])
                row.pack(fill="x")
                self._name(row, one["user"], "#ff5c8a").pack(side="left", anchor="n")
                text = self._text(row, ": " + one["text"], c["FG"])
                text.configure(justify="left")
                text.pack(side="left", fill="x", expand=True)
                text.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(80, e.width - 4)))
                self._text(card, self.moderation.why_held(one), c["MUTED"], 9).pack(anchor="w")
            drawn = True
        else:
            drawn = False
        for one in them:
            left = max(0, int(HELD_FOR - (time.time() - one["at"])))
            self.left[one["id"]].configure(text=f"{left // 60}:{left % 60:02}")
        return drawn

    def _draw_log(self):
        c, moderation = self.colors, self.moderation
        them = [(one, moderation.can_undo(one)) for one in moderation.log[:MOST_ROWS if self._all else FEW_ROWS]]
        roomy, more = self.roomy, len(moderation.log) > FEW_ROWS
        if not self._changed("log", (roomy, more, self._all, [(one["id"], why(one), undo) for one, undo in them])):
            return False
        self.more.configure(text="Show less" if self._all else "Show more")
        if more:
            self.more.pack(anchor="w", after=self.log)
        else:
            self.more.pack_forget()
        for child in self.log.winfo_children():
            child.destroy()
        if not them:
            self._text(self.log, "Nothing yet.", c["MUTED"], 9).pack(anchor="w")
        for one, undo in them:
            card = self._card(self.log)
            says, color = what(one)
            self._text(card, time.strftime("%H:%M" if time.time() - one["at"] < 43200 else "%d-%m", time.localtime(one["at"])), c["MUTED"], 9, width=6).pack(side="left")
            if undo:
                self._button(card, "Undo", lambda one=one: moderation.undo(one, self._over()), side="right", pad=0)
            line = tk.Frame(card, bg=c["PANEL"])
            line.pack(fill="x")
            self._text(line, says, c["MUTED"] if one["failed"] or not color else color, 10, width=18 if one["user"] else None).pack(side="left")
            if one["user"]:
                self._name(line, one["user"], width=16 if roomy else None).pack(side="left")
            about = self._text(line if roomy else card, why(one), c["MUTED"], 9)
            about.configure(justify="left")
            about.pack(**({"side": "left", "padx": (0 if one["user"] else 12, 0)} if roomy else {}), fill="x", expand=roomy)
            about.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(80, e.width - 4)))
        return True

    def _draw_person(self):
        c, viewer = self.colors, self.viewer
        about = self._about.get(viewer["name"].casefold(), {}) if viewer else {}
        said = list(viewer["said"])[-MOST_SAID:] if viewer else []
        free = viewer is not None and not self.moderation.never(viewer)
        if not self._changed("person", viewer and (self.roomy, viewer["name"], about.get("text"), viewer["count"], viewer["timeouts"], free, [one["gone"] for one in said])):
            return False
        for child in self.person.winfo_children():
            child.destroy()
        page = tk.Frame(self.person, bg=c["PANEL"], padx=12, pady=9)
        page.pack(fill="x")
        if viewer is None:
            self._text(page, "Click a name in one of the lists, or type one.", c["MUTED"], 9).pack(anchor="w")
            return True
        row = tk.Frame(page, bg=c["PANEL"])
        row.pack(fill="x", pady=(0, 4))
        self._text(row, viewer["name"], c["FG"], 11, True).pack(side="left")
        n, times = viewer["count"], viewer["timeouts"]
        parts = [about.get("text", ""), f"{n} message{'s' * (n != 1)} this time" if n else "said nothing yet", f"{times} timeout{'s' * (times != 1)}" if times else ""]
        self._text(row if self.roomy else page, " · ".join(filter(None, parts)), c["MUTED"], 9).pack(**({"side": "left", "padx": 10} if self.roomy else {"anchor": "w"}))
        for one in said:
            row = tk.Frame(page, bg=c["PANEL"])
            row.pack(fill="x")
            self._text(row, time.strftime("%H:%M", time.localtime(one["at"])), c["MUTED"], 9, width=6).pack(side="left", anchor="n")
            text = self._text(row, one["text"], c["MUTED" if one["gone"] else "FG"])
            if one["gone"]:
                text.configure(font=("Segoe UI", 10, "overstrike"))
            text.configure(justify="left")
            text.pack(side="left", fill="x", expand=True)
            text.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(80, e.width - 4)))
        row = tk.Frame(page, bg=c["PANEL"])
        row.pack(fill="x", pady=(8, 0))
        if not free:
            self._text(row, "You and your mods can't be moderated here.", c["MUTED"], 9).pack(anchor="w")
            return True
        delete = self._button(row, "Delete", self._delete)
        delete.state(["!disabled" if self._last_said() else "disabled"])
        self._button(row, "Warn…", self._warn)
        self.timeout = self._button(row, "Timeout ▾", self._timeouts)
        if not self.roomy:
            row = tk.Frame(page, bg=c["PANEL"])
            row.pack(fill="x", pady=(6, 0))
        self._button(row, "Ban…", self._ban)
        self._button(row, "Allow one link", self._permit, pad=0)
        return True

    # ------------------------------------------------------------ the counters
    def _them(self):
        """What has a counter of its own that somebody can see."""
        found = []
        for item in (*self.plugin.settings["commands"], *self.plugin.settings["rewards"], *self.plugin.settings["timers"]):
            if not item["counter"] and item["on"] and (not counts_itself(item) or any(
                    "{count}" in str(value) for action in every(item["do"]) for value in action.values())):
                found.append(item)
        return found[:MOST_COUNTERS]

    def _draw_counters(self):
        c, counters, them = self.colors, self.plugin.counters, self._them()
        if self._changed("counters", [(item["id"], item["name"]) for item in them]):
            for child in self.counters.winfo_children():
                child.destroy()
            self.values = {}
            if not them:
                self._text(self.counters, "Commands with {count} are here.", c["MUTED"], 9).pack(anchor="w", padx=12, pady=8)
            for item in them:
                row = tk.Frame(self.counters, bg=c["PANEL"], padx=12, pady=5)
                row.pack(fill="x")
                self._text(row, item["name"], c["FG"]).pack(side="left")
                for text, by in (("+", 1), ("−", -1)):
                    ttk.Button(row, text=text, width=3, takefocus=0, command=lambda item=item, by=by: self._count(item, by)).pack(side="right")
                    if by == 1:
                        self.values[item["id"]] = tk.Label(row, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 12, "bold"), width=6)
                        self.values[item["id"]].pack(side="right")
            drawn = True
        else:
            drawn = False
        for item in them:
            self.values[item["id"]].configure(text=str(counters.read(item)))
        return drawn

    def _count(self, item, by):
        item = self.plugin.item(item["id"])
        if item is not None:
            self.plugin.counters.write(item, self.plugin.counters.read(item) + by)
            self._draw()
