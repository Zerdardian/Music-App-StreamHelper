"""The window of one alert (see alerts.py): on the left when it's shown and how, on the right what happens after it, the same list as
for a command."""

import tkinter as tk
from tkinter import messagebox, ttk

from .alerts import EXAMPLE, GIFTS, KINDS, LEAST, SECONDS, STAYS, TINTS, TRY, WORDS
from .editor import LEFT, Choice, Editor
from .textbox import entry
from .words import ALWAYS

YELLOW = "#f2b84b"
TICKS = {"raid": ("shoutout", "With a shoutout for them")}
GIFT_NOTES = {"gift_one": "A sub that a viewer gives to somebody they picked. {recipient}: who got it.",
              "gift_random": "One sub that Twitch hands to somebody in your chat. {recipient}: who got it.",
              "gift": "2 to 1000 subs at once. {recipients}: who got them (10 names, then “and so many more”)."}


class AlertEditor(Editor):
    WHAT, START, REPLY, VIEWER, NUMBER, BEGIN = "alert", "WHEN", False, False, 2, ()

    def __init__(self, plugin, over, kind):
        self.kind, self.alerts, self.over = kind, plugin.alert_list, over
        super().__init__(plugin, over, self.alerts.get(kind))
        if kind in GIFTS:
            self._gift_tabs()

    # ------------------------------------------------------------ gifted subs: three alerts, one window with tabs
    def _gift_tabs(self):
        c, whole = self.colors, self.win.winfo_children()[0]
        strip = ttk.Frame(whole)
        strip.pack(side="top", fill="x", pady=(0, 14), before=whole.winfo_children()[1])
        for kind, name in GIFTS.items():
            on = self.alerts.get(kind)["on"]
            label = tk.Label(strip, text=name + ("" if on else "  (off)"), font=("Segoe UI", 10), padx=14, pady=5, cursor="hand2",
                             bg=c["TRACK_BG" if kind == self.kind else "PANEL"], fg=c["ACCENT" if kind == self.kind else "FG" if on else "MUTED"])
            label.pack(side="left", padx=(0, 5))
            if kind != self.kind:
                label.bind("<Button-1>", lambda e, kind=kind: self._to_tab(kind))
        ttk.Label(strip, style="Muted.TLabel", text="Each tab is an alert of its own.").pack(side="right")

    def _to_tab(self, kind):
        """Another of the gifted subs: what's changed here is kept."""
        now = self.now()
        problem = self._problem(now)
        if problem:
            self.wrong.configure(text=problem)
            return
        if any(self.item.get(key) != value for key, value in now.items() if key != "try"):
            self.alerts.change(self.kind, now)
        self.close()
        AlertEditor(self.plugin, self.over, kind)

    @property
    def words(self):
        return [*WORDS[self.kind], *ALWAYS, *self.more_words]

    # ------------------------------------------------------------ the left side
    def _starts(self, page):
        one = self.item
        self.on = tk.BooleanVar(self.win, one["on"])
        ttk.Checkbutton(page, text="On", variable=self.on, takefocus=0).pack(anchor="w", pady=(0, 4))
        self.tick = None
        if self.kind in TICKS:
            key, text = TICKS[self.kind]
            self.tick = tk.BooleanVar(self.win, one[key])
            ttk.Checkbutton(page, text=text, variable=self.tick, takefocus=0).pack(anchor="w", pady=(0, 4))
        self.least = None
        if self.kind in GIFTS and GIFT_NOTES[self.kind]:
            ttk.Label(page, style="Muted.TLabel", wraplength=LEFT - 10, justify="left", text=GIFT_NOTES[self.kind]).pack(anchor="w", pady=(0, 4))
        if self.kind in LEAST:
            row = ttk.Frame(page)
            row.pack(fill="x", pady=(2, 4))
            ttk.Label(row, text="Only from").pack(side="left")
            self.least = entry(self.colors, row, str(one["least"] or ""), 6)
            self.least.pack(side="left", padx=8, ipady=3)
            ttk.Label(row, text=f"{LEAST[self.kind]}  (empty: always)").pack(side="left")
        if self.kind == "goal":
            ttk.Label(page, style="Muted.TLabel", text="When a goal of followers or subs is reached, that you made on Twitch.").pack(anchor="w")

    def _more(self, left):
        one, alerts = self.item, self.alerts
        self._head(left, "THE ALERT")
        looks = self._row(left, "Looks like")
        self.look = Choice(looks, alerts.looks(), one["look"], 23, self._look_changed)
        self.look.pack(side="right")
        # (what only some looks have: shown while such a look is chosen)
        self.names = tk.BooleanVar(self.win, one.get("names", False))
        self.names_row = ttk.Checkbutton(left, text="The presents open with who got them (10 at a time, up to 50)", variable=self.names,
                                         takefocus=0)
        self._after_look = looks
        self.box = None
        if len(alerts.boxes) > 1:           # (more than one source in OBS: the Alerts page, Boxes)
            self.box = Choice(self._row(left, "Shows in"), {box["number"]: f"Box {box['number']} · {box['name']}" for box in alerts.boxes},
                              one.get("box", 1), 23, unknown=lambda value: "Box 1 · Main")
            self.box.pack(side="right")
        self.stays = Choice(self._row(left, "Stays"), STAYS, one.get("seconds") or SECONDS, 23, unknown=lambda value: f"{value} seconds")
        self.stays.pack(side="right")
        self.name = self._field(left, "Text", one["text"])
        self.knows_words(self.name)
        row = self._row(left, "Sound")
        ttk.Button(row, text="Try", takefocus=0, width=5, command=self._try_sound).pack(side="right")
        sound = alerts.sound_of(one) or one["sound"]
        self.sound = Choice(row, alerts.sounds(), sound, 17, unknown=lambda v: v[5:] + " (not there)" if v.startswith("find:") else "A sound that's gone")
        self.sound.pack(side="right", padx=(0, 6))
        self.tint_row = self._row(left, "Colour of a Spire card")
        self.tint = Choice(self.tint_row, TINTS, one.get("tint", "red"), 23)
        self.tint.pack(side="right")
        self._tint_after = row
        self._look_changed()
        self.picture = None
        if self.kind != "goal":             # (a goal has no viewer)
            self.picture = tk.BooleanVar(self.win, one.get("picture", True))
            ttk.Checkbutton(left, text="Their profile picture from Twitch, instead of the sign", variable=self.picture, takefocus=0
                            ).pack(anchor="w", pady=(0, 7))
        self._head(left, "TRY IT WITH")
        kept, self.tries = {**EXAMPLE, **one.get("try", {})}, {}
        for key, name, quick in TRY[self.kind]:
            row = self._row(left, name)
            if key == "tier":
                tiers = {1: "Tier 1", 2: "Tier 2", 3: "Tier 3", **({"prime": "Prime"} if self.kind not in GIFTS else {})}
                box = Choice(row, tiers, kept["tier"] if kept["tier"] in tiers else 1, 23)
                box.pack(side="right")
            elif quick:
                for number in reversed(quick):
                    ttk.Button(row, text=str(number), width=len(str(number)) + 2, takefocus=0,
                               command=lambda k=key, n=number: self._quick(k, n)).pack(side="right", padx=(4, 0))
                box = entry(self.colors, row, str(kept[key]), 7)
                box.pack(side="right", padx=(0, 4), ipady=3)
            else:
                box = entry(self.colors, row, str(kept[key]), 24)
                box.pack(side="right", ipady=3)
                if key == "user" and not kept["user"]:
                    box.insert(0, self.plugin.streamer)
            self.tries[key] = box
        ttk.Label(left, style="Muted.TLabel", wraplength=LEFT - 10, justify="left",
                  text="“Try it” uses these, and so does Try on the page Alerts. {last.…} stays as it is.").pack(anchor="w", pady=(2, 0))

    def _quick(self, key, number):
        box = self.tries[key]
        box.delete(0, "end")
        box.insert(0, str(number))

    def _try_values(self):
        values = {}
        for key, box in self.tries.items():
            value = box.value if isinstance(box, Choice) else " ".join(box.get().split())[:200]
            if key in ("months", "number", "bits"):
                digits = "".join(c for c in str(value) if c.isdigit())[:8]
                value = int(digits) if digits else EXAMPLE[key]
            values[key] = value
        if values.get("user") == self.plugin.streamer:
            values["user"] = ""                 # (you, also after a rename)
        return values

    def _try_sound(self):
        player, sound = self.plugin.player, self.sound.value
        if player is not None and sound and not sound.startswith("find:"):
            player.play(sound, self.plugin.streamer, alert=True)

    # ------------------------------------------------------------ the right side
    def _first(self):
        c = self.colors
        card = tk.Frame(self.inside, bg=c["PANEL"])
        card.pack(fill="x", pady=(0, 6))
        tk.Frame(card, bg=YELLOW, width=3).pack(side="left", fill="y")
        inside = tk.Frame(card, bg=c["PANEL"], padx=12, pady=9)
        inside.pack(side="left", fill="both", expand=True)
        tk.Label(inside, text="1", bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 10)).pack(side="left")
        tk.Label(inside, text="The alert", bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10, "bold")).pack(side="left", padx=8)
        tk.Label(inside, text="always first: as chosen on the left", bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9)).pack(side="right")

    def _left_button(self, buttons):
        ttk.Button(buttons, text="Back to standard…", command=self._reset).pack(side="left")

    def _base(self):
        obs = self.alerts.obs
        look = self.look.value
        return obs.base(look) if obs is not None and hasattr(obs, "base") else look

    def _look_changed(self):
        """Present rain (full screen) has its names; a Spire card its colour. Other looks don't show those."""
        base = self._base()
        if self.kind == "gift" and base == "rain":
            self.names_row.pack(anchor="w", pady=(0, 7), after=self._after_look)
        else:
            self.names_row.pack_forget()
        if base == "spire":
            self.tint_row.pack(fill="x", pady=(0, 7), after=self._tint_after)
        else:
            self.tint_row.pack_forget()

    def _reset(self):
        if messagebox.askyesno("Back to standard", f"Make “{KINDS[self.kind]}” as it was at first, with nothing after the alert?", parent=self.win):
            self.close()
            self.alerts.reset(self.kind)

    # ------------------------------------------------------------ done
    def now(self):
        now = {"do": [card.get() for card in self.cards], "on": self.on.get(), "look": self.look.value,
               "text": " ".join(self.name.get().split())[:200], "sound": self.sound.value, "tint": self.tint.value,
               "try": {**self.item.get("try", {}), **self._try_values()}}
        if self.picture is not None:
            now["picture"] = self.picture.get()
        if self.box is not None:
            now["box"] = self.box.value
        if self.kind == "gift":
            now["names"] = self.names.get()
        now["seconds"] = self.stays.value
        if self.tick is not None:
            now[TICKS[self.kind][0]] = self.tick.get()
        if self.least is not None:
            digits = "".join(c for c in self.least.get() if c.isdigit())[:7]
            now["least"] = int(digits or 0)
        return now

    def _problem(self, now):
        return next(filter(None, (card.problem() for card in self.cards)), "")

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

    def save(self):
        now = self.now()
        problem = self._problem(now)
        if problem:
            self.wrong.configure(text=problem)
            return
        self.close()
        self.alerts.change(self.kind, now)
