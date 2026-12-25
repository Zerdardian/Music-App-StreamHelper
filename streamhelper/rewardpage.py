"""The page Rewards in Settings, its window for all rewards, and the block with those that wait for the user."""

import time
import tkinter as tk
from tkinter import ttk

from .actions import KINDS, texts
from .rewardeditor import RewardEditor, remove_reward
from .rewards import FROM, ago, new_reward
from .table import Filter, Table
from .textbox import entry
from .modal import wait_over

GREEN, ORANGE, RED = "#1db954", "#e0a030", "#ff6b6b"
CHIPS = {"say": ("Say", "#5b9bff"), "sound": ("Sound", "#ff6ba9"), "alert": ("Alert", "#f2b84b"), "next": ("Music", "#57c98a")}
MINE = ("Mine", "#5b9bff")
SOURCES = {"twitch": ("Songs", "#57c98a"), "soundeffects": ("Sounds", "#ff6ba9"), "linked": ("Twitch", "#9b7fe0")}
TABS = ("All", "My own", *FROM.values())
SHOWN = 3                       # of those that wait, on the page
WIDTH = 600
LOOK = 1000                     # ms


def short_time(seconds):
    return "–" if seconds is None else "None" if not seconds else f"{seconds // 60} min" if seconds % 60 == 0 else f"{seconds} sec"


def does(one):
    """What an own reward (or one made on Twitch) does, for in the list."""
    lines = texts(one)
    if one.get("waits"):
        return "Waits for you"
    if lines:
        return lines[0] if len(lines) == 1 else f"{lines[0]}  ({len(lines)} texts)"
    return ", ".join(dict.fromkeys(KINDS[action["do"]] for action in one["do"])) or "Nothing yet"


class RewardsPage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.win, self.colors = pages, pages.plugin, pages.win, pages.colors
        self.rewards, self._for_bits = self.plugin.rewards_list, False
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(0, 10))
        self.status = ttk.Label(row, wraplength=WIDTH - 110, justify="left")
        self.status.pack(side="left")
        self.allow = ttk.Button(row, takefocus=0, command=self._allow)
        low = ttk.Frame(page)
        low.pack(side="bottom", fill="x")
        self.waiting = ttk.Frame(low)
        self._waiting_now = None
        buttons = ttk.Frame(low)
        buttons.pack(side="top", fill="x", pady=(10, 0))
        self.add_button = ttk.Button(buttons, text="Add a reward  ▾", style="Accent.TButton", takefocus=0, command=self._choose)
        self.add_button.pack(side="left")
        ttk.Label(buttons, style="Muted.TLabel", text="Hover an icon: its own picture, or Twitch's standard one.").pack(side="left", padx=12)
        ttk.Button(buttons, text="For all rewards…", takefocus=0, command=lambda: ForAll(self)).pack(side="right")
        self.wrong = ttk.Label(low, foreground=RED, wraplength=WIDTH, justify="left")
        self.filter = Filter(self.colors, page, TABS, self.fill, 14)
        self.pictures = self.plugin.reward_pictures
        self.table = Table(self.colors, page, [("NAME ON TWITCH", 174), ("WHAT IT DOES", 0), ("PRICE", 66), ("COOLDOWN", 72), ("FROM, AND ALSO", 136)], 120,
                           self._toggle, self._open, self._remove, "Nothing here. Add a reward: for channel points or for Bits.")
        self.table.frame.pack(fill="both", expand=True)

    # ------------------------------------------------------------ the list
    def fill(self):
        rows = []
        for one in (*self.rewards.standard, *self.rewards.own):
            owner = one.get("owner", "")
            label = SOURCES[owner] if owner else MINE
            chips = [CHIPS[kind] for kind in dict.fromkeys(action["do"] for action in one["do"]) if kind in CHIPS]
            about = one["about"] if owner else ""       # (of an own one, that's the description)
            rows.append((FROM[owner] if owner else "My own", "bits" if one["bits"] else "points", {
                "id": one["id"], "on": one["on"], "color": label[1], "icon": self.pictures.icon(one, self.win, done=self._pictures_came), "cross": owner not in ("twitch", "linked"), "tick": owner != "linked", "cells": [
                    one["name"], about or does(one), f"{'◆' if one['bits'] else '★'} {one['price']}" + " ↑" * (one["id"] in self.rewards.rising.all), short_time(one["cooldown"]), [label, *chips]]}))
        self.table.fill(self.filter.rows(rows))

    def _pictures_came(self):
        if self.win.winfo_exists():
            self.fill()

    def refresh(self, text, color):
        """text and color: how the connection is."""
        need = ""
        if color == GREEN:
            need, about, self._for_bits = self.rewards.status()
            text = about or "This needs version 1.8.0 of the plugin Twitch: update the player"
            color = ORANGE if need or not about or "paused now" in text else GREEN
        self.status.configure(text=text if text.startswith("●") else "●  " + text.replace("\n", "\n●  "), foreground=color)
        if need:
            self.allow.configure(text="Allow…" if need == "permission" else "Open Twitch…")
            self.allow.pack(side="right")
        else:
            self.allow.pack_forget()
        problems = self.rewards.problems()
        if problems:
            self.wrong.configure(text="\n".join(f"“{name}”: {why}" for name, why in problems[:3]))
            self.wrong.pack(side="top", anchor="w", pady=(8, 0))
        else:
            self.wrong.pack_forget()
        self.fill()
        self.fill_waiting()

    def _allow(self):
        twitch = self.plugin.twitch
        if twitch is None:
            return
        if self.allow.cget("text") != "Allow…":
            twitch.open_settings(points=True)
        elif self._for_bits:
            twitch.log_in_bits()
        else:
            twitch.allow()

    def _choose(self):
        menu, button = tk.Menu(self.win, tearoff=False), self.add_button
        menu.add_command(label="Something of my own", command=lambda: RewardEditor(self.plugin, self.win, new_reward()))
        state = "normal" if self.rewards.player is not None else "disabled"
        menu.add_separator()
        menu.add_command(label="A sound, with channel points", state=state, command=lambda: self.add_sound(False))
        menu.add_command(label="A sound, with Bits", state=state, command=lambda: self.add_sound(True))
        menu.add_separator()
        menu.add_command(label="Say cheese! (a screenshot, shown on stream)", command=self.add_cheese)
        menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())

    def add_cheese(self):
        """The ready-made reward Say cheese!, and (if the user wants) its sources in OBS."""
        from tkinter import messagebox
        from . import cheese
        one = cheese.reward(self.plugin)
        effects = self.plugin.effects
        if effects is not None and effects.connected and hasattr(effects, "add_source"):
            if messagebox.askyesno("Say cheese!", f"It needs three sources in OBS: “{cheese.FLASH}”, “{cheese.PHOTO}” and “{cheese.FRAME}”.\n\n"
                                   "Add them to the scene that's on in OBS now? (They stay hidden until the reward is used. You can move "
                                   "them to another scene in OBS, or make them bigger.)", parent=self.win):
                def done(problems):
                    if problems and self.win.winfo_exists():
                        messagebox.showwarning("Say cheese!", "Not everything was added:\n" + "\n".join(problems), parent=self.win)
                cheese.add_sources(self.plugin, done)
        RewardEditor(self.plugin, self.win, one)

    def add_sound(self, bits):
        one = self.rewards.get("soundeffects:" + self.rewards.player.add_reward(bits))
        if one is not None:
            RewardEditor(self.plugin, self.win, one, fresh=True)

    def _toggle(self, iid):
        one = self.rewards.get(iid)
        if one is not None:
            self.rewards.turn(one, not one["on"])

    def _open(self, iid):
        one = self.rewards.get(iid)
        if one is not None:
            RewardEditor(self.plugin, self.win, one)

    def _remove(self, iid):
        one = self.rewards.get(iid)
        if one is not None:
            remove_reward(self.plugin, one, self.win)

    # ------------------------------------------------------------ those that wait
    def fill_waiting(self):
        them = [(one["name"], one["user"], one["typed"], ago(time.time() - one["at"]), one["bits"], one["id"]) for one in self.rewards.waiting]
        if them == self._waiting_now:
            return
        self._waiting_now = them
        for child in self.waiting.winfo_children():
            child.destroy()
        if not them:
            self.waiting.pack_forget()
            return
        self.waiting.pack(side="top", fill="x")
        more = len(them) - SHOWN
        ttk.Label(self.waiting, text="WAITING FOR YOU" + (f", AND {more} MORE AFTER THESE" if more > 0 else ""), style="Section.TLabel").pack(
            anchor="w", pady=(14, 6))
        c = self.colors
        for one in self.rewards.waiting[:SHOWN]:
            row = tk.Frame(self.waiting, bg=c["PANEL"], padx=12, pady=5)
            row.pack(fill="x", pady=(0, 4))
            waiting_buttons(self.plugin, row, one)
            tk.Label(row, text=ago(time.time() - one["at"]), bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9)).pack(side="right", padx=8)
            tk.Label(row, text=one["name"], bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10, "bold")).pack(side="left")
            tk.Label(row, text=f"{one['user']}" + (f": {one['typed']}" if one["typed"] else ""), bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10),
                     anchor="w", width=10).pack(side="left", padx=10, fill="x", expand=True)


def waiting_buttons(plugin, row, one):
    def finish(ok):
        if not plugin.rewards_list.finish(one, ok):
            plugin.api.flash("Not connected with Twitch now: try it again in a moment")
    if not one["bits"]:
        ttk.Button(row, text="Points back", takefocus=0, command=lambda: finish(False)).pack(side="right")
    ttk.Button(row, text="Done", takefocus=0, command=lambda: finish(True)).pack(side="right", padx=6)


class WaitingBlock:
    """In the player's window: the oldest ones, as many as fit."""

    def __init__(self, plugin, block):
        self.plugin, self.block, self._now = plugin, block, None
        self._look()

    def _look(self):
        self.draw()
        self.block.after(LOOK, self._look)

    def draw(self):
        frame, c, fonts = self.block.frame, self.plugin.api.colors(), self.plugin.api.fonts()
        wide, high, them = frame.winfo_width(), frame.winfo_height(), self.plugin.rewards_list.waiting
        if wide < 40 or high < 10:
            return                              # (not on the screen yet)
        now = (wide, high, self.block.bg, c["FG"], [(one["id"], ago(time.time() - one["at"])) for one in them])
        if now == self._now:
            return
        self._now, bg = now, self.block.bg
        for child in frame.winfo_children():
            child.destroy()
        self.block.info(f"{len(them)} waiting" if them else "")
        if not them:
            tk.Label(frame, text="Nobody is waiting", bg=bg, fg=c["MUTED"], font=fonts["normal"]).pack(anchor="nw")
            return
        used = 0
        for one in them:
            row = tk.Frame(frame, bg=bg)
            about = f"{one['user']}" + (f": {one['typed']}" if one["typed"] else "")
            for text, font in ((one["name"], "bold"), (about, "normal")):
                tk.Label(row, text=self.block.short(text, fonts[font], wide - 4), bg=bg, fg=c["FG"], font=fonts[font]).pack(anchor="w")
            buttons = tk.Frame(row, bg=bg)
            buttons.pack(fill="x", pady=(3, 0))
            tk.Label(buttons, text=ago(time.time() - one["at"]), bg=bg, fg=c["MUTED"], font=fonts["small"]).pack(side="left")
            waiting_buttons(self.plugin, buttons, one)
            row.update_idletasks()
            used += row.winfo_reqheight() + 8
            if used > high and used > row.winfo_reqheight() + 8:
                row.destroy()
                return
            row.pack(fill="x", pady=(0, 8))


class ForAll:
    """The window with what counts for all rewards."""

    def __init__(self, page):
        self.rewards, plugin = page.rewards, page.plugin
        over, player = page.win, self.rewards.player
        win = self.win = plugin.api.open_window("For all rewards", "620x640")
        win.transient(over)
        win.geometry(f"+{max(0, over.winfo_rootx() + (over.winfo_width() - 620) // 2)}+{max(0, over.winfo_rooty() + 40)}")
        whole = ttk.Frame(win, padding=(24, 18))
        whole.pack(fill="both", expand=True)

        def note(text):
            ttk.Label(whole, text=text, style="Muted.TLabel", wraplength=560, justify="left").pack(anchor="w", pady=(4, 0))

        def head(text, top=18):
            ttk.Label(whole, text=text, style="Section.TLabel").pack(anchor="w", pady=(top, 8))
        head("PAUSE THEM ON TWITCH", 0)
        grid = ttk.Frame(whole)
        grid.pack(anchor="w")
        self.ticks = {}
        for column, text in ((1, "★ Points"), (2, "◆ Bits")):
            ttk.Label(grid, text=text, style="Muted.TLabel").grid(row=0, column=column, padx=14)
        for row, (name, text) in enumerate((("live", "While I'm not streaming"), ("break", "During “Starting soon…” and “Break…”")), 1):
            ttk.Label(grid, text=text).grid(row=row, column=0, sticky="w", pady=4)
            for column, kind in ((1, "points"), (2, "bits")):
                self._tick(grid, f"{kind}_{name}", "").grid(row=row, column=column)
        note("This counts for sounds and your own. Song rewards follow your song requests: closed is paused. All of them are always paused while the "
             "player is closed, and with “Pause everything”.")
        head("VIEWERS")
        self._tick(whole, "points_blocked", "Not for viewers I've blocked in the Twitch plugin").pack(anchor="w")
        if player is not None:
            head("SOUNDS WITH BITS")
            self._tick(whole, "bits_first", "They go first in the line").pack(anchor="w")
            self._tick(whole, "bits_broken", "Paused when the sounds have no output").pack(anchor="w", pady=(4, 0))
        head("ON MY CHANNEL")
        row = ttk.Frame(whole)
        row.pack(fill="x")
        ttk.Label(row, text="My channel points are called").pack(side="left")
        twitch = self.rewards.owner("twitch")
        self.points = entry(page.colors, row, twitch is not None and twitch.points_name() or "channel points", 24)
        self.points.pack(side="left", padx=12, ipady=3)
        note("For {points} in the texts. Twitch doesn't tell apps this name.")
        head("GOOD TO KNOW")
        note("The pages about rewards of Twitch and Sound effects are hidden while this plugin is on, as everything on them is in this list. They're back "
             "when you turn it off; your own rewards are paused then.")
        ttk.Button(whole, text="Close", style="Accent.TButton", command=self.close).pack(side="bottom", anchor="e")
        win.bind("<Escape>", lambda e: self.close())
        win.protocol("WM_DELETE_WINDOW", self.close)
        wait_over(win)

    def _tick(self, parent, name, text):
        shared = name in ("bits_first", "bits_broken")          # (only Sound effects has these)
        var = self.ticks[name] = tk.BooleanVar(self.win, self.rewards.player.rule(name) if shared else self.rewards.rule(name))

        def changed():
            if shared:
                self.rewards.player.change_rules(**{name: var.get()})
            else:
                self.rewards.change_rule(name, var.get())
        return ttk.Checkbutton(parent, text=text, variable=var, takefocus=0, command=changed)

    def close(self):
        twitch = self.rewards.owner("twitch")
        if twitch is not None and self.points.get().strip() != (twitch.points_name() or "channel points"):
            twitch.set_points_name(self.points.get())
        self.win.destroy()
