"""The page Alerts in Settings: the OBS overlay's own source for them, and a row for each kind (see alerts.py). Clicking its name opens
its window (alerteditor.py)."""

import tkinter as tk
from tkinter import ttk

from .alerts import KINDS, LEAST, LOL, OWN_KINDS
from .editor import Choice
from .textbox import entry

ORANGE, GREEN, YELLOW = "#e0a030", "#1db954", "#f2b84b"
WIDTH = 600
ALSO = {"say": "Say", "sound": "Sound", "alert": "Alert", "if": "If", "var": "Variable", "next": "Music", "wait": "Wait",
        "count": "Count", "set": "Count", "discord": "Discord", "wall": "Emotes", "read": "Read aloud"}


def what_more(one):
    """The line under its name."""
    kind = one["kind"]
    parts = [{"sub": "the first time", "resub": "every month after that", "raid": "with a shoutout" if one["shoutout"] else "",
              "gift_one": "to somebody they picked", "gift_random": "Twitch picks who gets it", "gift": "2 or more, less than a bundle",
              "gift_bundle": f"from {one.get('least') or 5} subs at once",
              "goal": "followers or subs", "first": "their very first message" + (f", and back after {one.get('back_days', 7)} days" if one.get("back") else "")
              }.get(kind, LOL[kind][1] if kind in LOL else "")]
    if kind in LEAST and one["least"] and kind != "gift_bundle":
        parts.append(f"from {one['least']} {LEAST[kind]}")
    also = list(dict.fromkeys(ALSO.get(action["do"], "OBS") for action in one["do"]))
    if also:
        parts.append("then " + ", ".join(also))
    return ", ".join(part for part in parts if part)


class AlertsPage:
    def __init__(self, pages, page, lol_page):
        self.pages, self.plugin, self.win, self.colors = pages, pages.plugin, pages.win, pages.colors
        self.alerts = self.plugin.alert_list
        c = self.colors
        self.needs = ttk.Frame(page)
        self.needs_text = ttk.Label(self.needs, foreground=ORANGE, wraplength=WIDTH - 120, justify="left")
        self.needs_text.pack(side="left")
        self.allow = ttk.Button(self.needs, takefocus=0, command=lambda: self.plugin.twitch is not None and self.plugin.twitch.ask_permission())
        self.allow.pack(side="right")
        self.needs.pack(fill="x", pady=(0, 10))

        self.sources = []               # (what gives the source, its link, Copy, Style…, seen or not)
        self._source_box(page, lambda: self.alerts.obs, "Add it in OBS as a Browser source (1920 × 1080). Apart from the alerts of Sound "
                         "effects: its own place, size, side and style.")

        table = ttk.Frame(page)
        table.pack(fill="x", pady=(12, 0))
        table.columnconfigure(3, weight=1)
        for column, text in enumerate(("", "WHEN", "LOOKS LIKE", "TEXT", "SOUND")):
            ttk.Label(table, text=text, style="Section.TLabel").grid(row=0, column=column, sticky="w", padx=(0, 8), pady=(0, 4))
        self.rows = {}
        for n, kind in enumerate((kind for kind in KINDS if kind not in LOL), 1):
            self.rows[kind] = self._row(table, n, kind)
        self._hype_row(table, len(self.rows) + 1)
        # League of Legends: a page of its own (Settings › League alerts), with a source of its own in OBS
        self.lol = lol_page
        self._source_box(lol_page, lambda: self.plugin.obs_league_alerts,
                         "Add it in OBS as a Browser source (1920 × 1080): only the alerts of League, such as a kill, a pentakill or Victory, "
                         "with their own place, size and style. While it isn't in a scene, they show in the source of Sound effects (/alert).")
        pages._head(self.lol, "WHEN IN LEAGUE")
        lol_table = ttk.Frame(self.lol)
        lol_table.pack(fill="x")
        lol_table.columnconfigure(3, weight=1)
        for n, kind in enumerate(LOL):
            self.rows[kind] = self._row(lol_table, n, kind)
        ttk.Label(self.lol, style="Muted.TLabel", wraplength=WIDTH, justify="left",
                  text="From the game on this PC, while you play: no key needed. At most one per 10 seconds, so a teamfight doesn't flood your "
                       "stream (a pentakill, Victory and Defeat always come). Words: {lol.champion}, {lol.kills}, {lol.victim}, {lol.time}…"
                  ).pack(anchor="w", pady=(4, 0))
        self.lol_told = ttk.Label(self.lol, style="Muted.TLabel", wraplength=WIDTH, justify="left")
        self.lol_told.pack(anchor="w", pady=(8, 0))

        row = self._after_lol = ttk.Frame(page)
        row.pack(fill="x", pady=(14, 0))
        ttk.Button(row, text="Settings…", takefocus=0, command=pages.open_settings).pack(side="left")
        ttk.Label(row, style="Muted.TLabel", text="For all alerts: one after another, softer music, during a break…").pack(side="left", padx=10)
        note = tk.Frame(page, bg=c["PANEL"])
        note.pack(fill="x", pady=(10, 0))
        tk.Frame(note, bg=c["ACCENT"], width=3).pack(side="left", fill="y")
        tk.Label(note, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 9), wraplength=WIDTH, justify="left", padx=12, pady=8,
                 text="Sound effects keeps its own source (/alert), as now. Put both in a scene, or only one: an alert of the one never waits for "
                      "the other. The CSS of this source is apart too: Styling › Events, with body.follow, body.sub, body.raid…").pack(side="left")
        self.told = ttk.Label(page, style="Muted.TLabel", wraplength=WIDTH, justify="left")
        self.told.pack(anchor="w", pady=(8, 0))
        self.refresh()

    def _row(self, table, n, kind):
        c, one = self.colors, self.alerts.get(kind)
        on = tk.BooleanVar(self.win, one["on"])
        stripe = tk.Frame(table, bg=YELLOW, width=3)
        stripe.grid(row=n, column=0, sticky="nsw", pady=3)
        ttk.Checkbutton(table, variable=on, takefocus=0, command=lambda: self._change(kind, on=on.get())).grid(row=n, column=0, padx=(10, 4))
        name = tk.Frame(table, bg=c["BG"], cursor="hand2")
        name.grid(row=n, column=1, sticky="w", padx=(0, 12))
        title = tk.Label(name, text=KINDS[kind], bg=c["BG"], fg=c["FG"], font=("Segoe UI", 10), cursor="hand2")
        title.pack(anchor="w")
        under = tk.Label(name, bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 8), cursor="hand2")
        under.pack(anchor="w")
        for widget in (name, title, under):
            widget.bind("<Button-1>", lambda e: self.open(kind))
        if kind in OWN_KINDS:               # (nothing on stream of its own: only its list)
            label = tk.Label(table, text="Says hello in chat. Click its name for what happens." if kind == "first" else "Click its name for what happens.",
                             bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9), cursor="hand2")
            label.grid(row=n, column=2, columnspan=3, sticky="w")
            label.bind("<Button-1>", lambda e: self.open(kind))
            ttk.Button(table, text="Try", takefocus=0, width=5, command=lambda: self.try_it(kind)).grid(row=n, column=5)
            return {"on": on, "under": under, "stripe": stripe}
        look = Choice(table, self.alerts.looks(), one["look"], 12, lambda: self._change(kind, look=look.value))
        look.grid(row=n, column=2, padx=(0, 8))
        text = entry(c, table, one["text"], 24)
        text.grid(row=n, column=3, sticky="ew", padx=(0, 8), ipady=3)
        self.plugin.api.field_menu(text, self.words(kind))
        text.bind("<FocusOut>", lambda e: self._text(kind, text))
        text.bind("<Return>", lambda e: self._text(kind, text))
        sound = Choice(table, self.alerts.sounds(), self.alerts.sound_of(one) or one["sound"], 16,
                       lambda: self._change(kind, sound=sound.value), unknown=self._unknown_sound)
        sound.grid(row=n, column=4, padx=(0, 8))
        ttk.Button(table, text="Try", takefocus=0, width=5, command=lambda: self.try_it(kind)).grid(row=n, column=5)
        return {"on": on, "under": under, "look": look, "text": text, "sound": sound, "stripe": stripe}

    def _hype_row(self, table, n):
        """A hype train: its own window (hypepage.py)."""
        c, hype = self.colors, self.plugin.hype
        self.hype_on = tk.BooleanVar(self.win, hype.rule("on"))
        self.hype_stripe = tk.Frame(table, bg=YELLOW, width=3)
        self.hype_stripe.grid(row=n, column=0, sticky="nsw", pady=3)
        ttk.Checkbutton(table, variable=self.hype_on, takefocus=0, command=lambda: hype.change(on=self.hype_on.get())).grid(
            row=n, column=0, padx=(10, 4))
        name = tk.Frame(table, bg=c["BG"], cursor="hand2")
        name.grid(row=n, column=1, sticky="w", padx=(0, 12))
        title = tk.Label(name, text="A hype train", bg=c["BG"], fg=c["FG"], font=("Segoe UI", 10), cursor="hand2")
        title.pack(anchor="w")
        self.hype_under = tk.Label(name, bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 8), cursor="hand2")
        self.hype_under.pack(anchor="w")
        label = tk.Label(table, text="Alerts, chat texts and a bar in OBS.", bg=c["BG"],
                         fg=c["MUTED"], font=("Segoe UI", 9), cursor="hand2")
        label.grid(row=n, column=2, columnspan=3, sticky="w")
        for widget in (name, title, self.hype_under, label):
            widget.bind("<Button-1>", lambda e: self.open_hype())
        ttk.Button(table, text="Try", takefocus=0, width=5, command=self.try_hype).grid(row=n, column=5)

    def open_hype(self):
        from .hypepage import HypeWindow
        HypeWindow(self.plugin)

    def try_hype(self):
        self.told.configure(text="")
        self.plugin.hype.try_it(told=lambda text: self.told.configure(text=text))

    @staticmethod
    def _unknown_sound(value):
        return value[5:] + " (not there)" if value.startswith("find:") else "A sound that's gone"

    def words(self, kind):
        from .alerts import LAST, WORDS
        return [*WORDS[kind], *LAST]

    def _text(self, kind, box):
        text = " ".join(box.get().split())[:200]
        if text != self.alerts.get(kind)["text"]:
            self._change(kind, text=text)

    def _change(self, kind, **values):
        self.alerts.change(kind, values)

    def open(self, kind):
        from .alerteditor import AlertEditor
        from .firsteditor import FirstEditor, LolEditor
        (FirstEditor if kind == "first" else LolEditor if kind in LOL else AlertEditor)(self.plugin, self.win, kind)

    def try_it(self, kind):
        told, label = [], self.lol_told if kind in LOL else self.told

        def say(text):
            told.append(text)
            label.configure(text="\n".join(told[-3:]))
        label.configure(text="")
        self.alerts.try_it(kind, told=say)
        if not told:
            say(f"{KINDS[kind]}: shown.")

    def _source_box(self, page, source, about):
        """The link of a source in OBS, with Copy link, Style… and whether it's seen. source(): the alerts object of OBS overlay, or None."""
        c = self.colors
        box = tk.Frame(page, bg=c["PANEL"])
        box.pack(fill="x")
        tk.Frame(box, bg=YELLOW, width=3).pack(side="left", fill="y")
        inside = tk.Frame(box, bg=c["PANEL"], padx=14, pady=10)
        inside.pack(side="left", fill="both", expand=True)
        inside.columnconfigure(1, weight=1)
        tk.Label(inside, text="Its own source", bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 18))
        link = entry(c, inside, "", 30)
        link.configure(readonlybackground=c["BG"], font=("Consolas", 10))
        link.grid(row=0, column=1, sticky="ew", ipady=3)

        def copy():
            self.win.clipboard_clear()
            self.win.clipboard_append(link.get())
            copying.configure(text="Copied")
            self.win.after(1500, lambda: copying.winfo_exists() and copying.configure(text="Copy link"))

        def style():
            obs = source()
            if obs is not None:
                obs.edit_css()
        copying = ttk.Button(inside, text="Copy link", takefocus=0, command=copy)
        copying.grid(row=0, column=2, padx=(10, 0))
        styling = ttk.Button(inside, text="Style…", takefocus=0, command=style)
        styling.grid(row=0, column=3, padx=(8, 0))
        tk.Label(inside, text=about, bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9), wraplength=440, justify="left").grid(
                 row=1, column=1, columnspan=3, sticky="w", pady=(6, 0))
        seen = tk.Label(inside, bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9))
        seen.grid(row=2, column=1, columnspan=3, sticky="w", pady=(2, 0))
        self.sources.append((source, link, copying, styling, seen))

    # ------------------------------------------------------------ now
    def refresh(self):
        alerts = self.alerts
        for n, (source, box, copying, styling, _) in enumerate(self.sources):
            obs = source()
            link = obs.link if obs is not None else "Turn on the plugin OBS overlay (" + ("1.6.0" if n == 0 else "1.8.0") + " or newer)"
            if box.get() != link:
                box.configure(state="normal")
                box.delete(0, "end")
                box.insert(0, link)
            box.configure(state="readonly" if obs is not None else "disabled")
            for button in (copying, styling):
                button.state(["!disabled" if obs is not None else "disabled"])
        self.time_passed()
        twitch = self.plugin.twitch
        missing = [what for what in (twitch.missing() if twitch is not None else []) if what]
        if missing:
            self.needs_text.configure(text=twitch.allowing or f"Twitch still has to allow {', '.join(missing[:-1])}{' and ' * (len(missing) > 1)}{missing[-1]}.")
            self.allow.configure(text="Open it again" if twitch.allowing else "Allow…")
            self.needs.pack(fill="x", pady=(0, 10), before=self.needs.master.winfo_children()[1])
        else:
            self.needs.pack_forget()
        hype = self.plugin.hype
        self.hype_on.set(hype.rule("on"))
        self.hype_stripe.configure(bg=YELLOW if hype.rule("on") else self.colors["PANEL"])
        best = hype.best["level"]
        self.hype_under.configure(text=(hype.missing() if hype.rule("on") else "") or ("🏆 record: level " + str(best) if best else "no record yet"))
        focused = self.win.focus_get()
        for kind, row in self.rows.items():
            one = alerts.get(kind)
            row["on"].set(one["on"])
            row["stripe"].configure(bg=YELLOW if one["on"] else self.colors["PANEL"])
            row["under"].configure(text=what_more(one))
            if "look" not in row:
                continue
            row["look"].refill(alerts.looks())
            sound = alerts.sound_of(one) or one["sound"]
            row["sound"].refill(alerts.sounds() if sound in alerts.sounds() else {**alerts.sounds(), sound: self._unknown_sound(sound)})
            if sound in row["sound"].choices:
                row["sound"].current(row["sound"].choices.index(sound))
            if one["look"] in row["look"].choices:
                row["look"].current(row["look"].choices.index(one["look"]))
            if focused is not row["text"] and row["text"].get() != one["text"]:
                row["text"].delete(0, "end")
                row["text"].insert(0, one["text"])

    def time_passed(self):
        effects = self.plugin.effects
        for source, _, _, _, seen in self.sources:
            obs = source()
            if obs is None:
                seen.configure(text="")
            elif obs.watched:
                scene = effects.plugin.scenes.now if effects is not None and effects.connected else ""
                seen.configure(text="●  Seen in OBS now" + (f", in the scene {scene}" if scene else ""), fg=GREEN)
            else:
                seen.configure(text="●  Not seen in OBS now: put it in a scene", fg=ORANGE)
