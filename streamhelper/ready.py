"""“Ready to go live?”: before a stream, one check of what isn't ready, with a button to fix each. It only reads: it never changes
anything by itself and never goes live. The window shows itself when “Starting soon” starts (and, if chosen, when OBS opens or the
first time the player starts each day); Settings › General has its choices, the Stream Deck key “Ready?” shows the result.

A check: (mark, text, fix). mark: "ok", "look" (something to look at), "bad" (a problem), "skip" (not checked), "wait".
fix: (button text, what it does) or None.
"""

import time
import tkinter as tk
from tkinter import ttk

from . import webhook
from .modal import wait_over

CHECKS = (("obs", "OBS"), ("sources", "OBS sources"), ("twitch", "Twitch"), ("title", "Title and game"), ("output", "Sound output"),
          ("mic", "Microphone"), ("requests", "Song requests"), ("discord", "Discord"), ("riot", "Riot key"))
RULES = {"soon": True, "obs": False, "day": False, "only_wrong": False, "off": [],
         "day_shown": "",           # the day it last showed itself (for "day")
         "last": {},                # the title and game of the last stream: {"title", "game"}
         "sources": {}}             # the sources of OBS overlay that were open during the last stream: {key: name}
DECK = 300                          # seconds between two checks for the key on the Stream Deck, before a stream
AGAIN = 30                          # seconds between two checks while the window is open
LEAGUE = "League of Legends"
MARKS = {"ok": "✓", "look": "!", "bad": "✕", "skip": "–", "wait": "…"}
OWNER = "streamhelper:ready"        # (its own wish for the connection to OBS, while it checks)
WATCH = "streamhelper:ready-obs"    # (and while “When OBS opens” is chosen)


class Ready:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self.results = {}               # key -> (mark, text, fix)
        self.checked_at = 0.0
        self.window = None
        self._round = 0
        self._was = {"soon": None, "obs": None, "live": None}
        self._seen = {}                 # sources open during this stream
        self._started = False

    # ------------------------------------------------------------ the settings
    @property
    def _rules(self):
        return self.plugin.settings.setdefault("ready", {})

    def rule(self, name):
        value = self._rules.get(name, RULES[name])
        return list(value) if isinstance(value, list) else dict(value) if isinstance(value, dict) else value

    def change_rule(self, name, value):
        self._rules[name] = value
        self.plugin.changed()

    def checks(self):
        off = set(self.rule("off"))
        return [(key, name) for key, name in CHECKS if key not in off]

    # ------------------------------------------------------------ the result
    def summary(self):
        """(“ok”, “look”, “bad” or “wait”, a short text), for the Stream Deck and the window."""
        if not self.results or any(r[0] == "wait" for r in self.results.values()):
            return "wait", "Checking…"
        bad = sum(r[0] == "bad" for r in self.results.values())
        look = sum(r[0] == "look" for r in self.results.values())
        if not bad and not look:
            return "ok", "Ready"
        parts = ([f"{bad} problem{'s' * (bad != 1)}"] if bad else []) + ([f"{look} to look at"] if look else [])
        return ("bad" if bad else "look"), " · ".join(parts)

    def _set(self, number, key, mark, text, fix=None):
        if number != self._round:
            return
        self.results[key] = (mark, text, fix)
        if all(r[0] != "wait" for r in self.results.values()):
            self.checked_at = time.time()
            self._release()
            if self._pop_after:
                self._pop_after = False
                if self.summary()[0] != "ok" or not self.rule("only_wrong"):
                    self.show()
        if self.window is not None:
            self.window.refresh()

    # ------------------------------------------------------------ checking
    def check(self, pop=False):
        """Check everything that's ticked. pop: then show the window (if “only when something is wrong”: only then)."""
        self._round += 1
        number, self._pop_after = self._round, pop
        keys = [key for key, _ in self.checks()]
        self.results = {key: ("wait", "Checking…", None) for key in keys}
        effects = self.plugin.effects
        if effects is not None and any(k in keys for k in ("obs", "sources", "mic")):
            effects.use(OWNER)          # (the connection to OBS, also if nothing else needs it now)
        if not keys:
            self.checked_at = time.time()
            if self.window is not None:
                self.window.refresh()
            return
        # OBS may need a moment to connect: its checks wait a little if it isn't there yet
        self.api.after(0 if effects is None or effects.connected else 2500, lambda: self._obs_checks(number, keys))
        for key in keys:
            if key not in ("obs", "sources", "mic", "riot"):
                getattr(self, "_" + key)(number)
        if "riot" in keys and "title" not in keys:
            self._riot(number, None)

    def _release(self):
        effects = self.plugin.effects
        if effects is not None and OWNER in effects.wanted:
            effects.use(OWNER, False)

    def _obs_checks(self, number, keys):
        effects = self.plugin.effects
        if effects is not None and effects.connected and not effects.known["inputs"] and not getattr(self, "_looked", False):
            self._looked = True                 # (once: what OBS has, for the microphones)
            effects.look(lambda: self._obs_checks(number, keys))
            return
        for key in ("obs", "sources", "mic"):
            if key in keys:
                getattr(self, "_" + key)(number)

    def _obs(self, number):
        effects = self.plugin.effects
        if effects is None:
            return self._set(number, "obs", "bad", "The plugin OBS overlay is off", ("Plugins…", lambda: self.api.open_settings()))
        if not effects.connected:
            return self._set(number, "obs", "bad", "Not connected: is OBS open? (OBS overlay › Scenes has the connection)")
        scene = getattr(effects, "scene", None)
        self._set(number, "obs", "ok", "Connected" + (f" · scene “{scene}”" if scene else ""))

    def _sources(self, number):
        effects = self.plugin.effects
        if effects is None or not effects.connected or not hasattr(effects, "open_sources"):
            return self._set(number, "sources", "skip", "Not checked: OBS isn't connected" if effects is not None and hasattr(
                effects, "open_sources") else "Not checked: needs OBS overlay 1.12")
        used = self.rule("sources")
        if not used:
            return self._set(number, "sources", "skip", "Not checked yet: it learns which ones you use during your next stream")
        open_ = effects.open_sources()
        missing = [name for key, name in used.items() if key not in open_]
        if not missing:
            return self._set(number, "sources", "ok", f"All {len(used)} open that were open last stream")
        self._set(number, "sources", "bad", "Not open: " + ", ".join(missing), ("Show me…", lambda: self._show_sources(missing)))

    def _show_sources(self, missing):
        from tkinter import messagebox
        messagebox.showinfo("OBS sources", "Open last stream, but not now in OBS:\n\n" + "\n".join("•  " + one for one in missing)
                            + "\n\nIn OBS, go to the scene that has them, or turn on the eye of the source. A source that was removed "
                              "can be added again from OBS overlay (its link).", parent=self.window.win if self.window else None)

    def _twitch(self, number):
        twitch = self.plugin.twitch
        if twitch is None:
            return self._set(number, "twitch", "bad", "The plugin Twitch is off")
        if not twitch.connected():
            return self._set(number, "twitch", "bad", "Not connected: log in at Twitch", ("Open…", lambda: self.plugin.open_twitch_page(0)))
        missing = twitch.missing()
        if missing:
            return self._set(number, "twitch", "look", "Twitch still has to allow: " + ", ".join(missing), ("Allow…", twitch.ask_permission))
        self._set(number, "twitch", "ok", f"Logged in as {twitch.streamer} · all permissions")

    def _title(self, number):
        channel = getattr(self.plugin.twitch, "channel", None)
        if channel is None or not self.plugin.connected:
            self._set(number, "title", "skip", "Not checked: Twitch isn't connected")
            return self._riot(number, None)

        def got(now, problem):
            if problem or not isinstance(now, dict):
                self._set(number, "title", "skip", "Not checked: Twitch didn't answer")
                return self._riot(number, None)
            title, game = now.get("title") or "", now.get("game") or ""
            text = f"“{title or 'no title'}” · {game or 'no game'}"
            last = self.rule("last")
            fix = ("Change…", lambda: TitleWindow(self, title, game))
            if not title:
                self._set(number, "title", "bad", "Your stream has no title", fix)
            elif last and last.get("title") == title and last.get("game") == game:
                self._set(number, "title", "look", text + " — same as last stream", fix)
            else:
                self._set(number, "title", "ok", text, fix)
            self._riot(number, game)
        channel.about(got)

    def _output(self, number):
        music = self.api.output or "the standard output of Windows"
        player = self.plugin.player
        effects_out = (getattr(getattr(player, "plugin", None), "settings", None) or {}).get("output") if player is not None else None
        if player is None or effects_out in (None, "") or effects_out == self.api.output:
            who = "the player" + (" and Sound effects" if player is not None else "")
            return self._set(number, "output", "ok", f"{music} · {who}")
        self._set(number, "output", "ok", f"Music: {music} · Sound effects: {effects_out}")

    def _mic(self, number):
        effects = self.plugin.effects
        if effects is None or not effects.connected:
            return self._set(number, "mic", "skip", "Not checked: OBS isn't connected")
        mics = effects.mics()
        if not mics or not hasattr(effects, "muted"):
            return self._set(number, "mic", "skip", "No microphone found in OBS" if mics == [] else "Not checked: needs OBS overlay 1.12")
        heard = {}

        def told(name, muted):
            heard[name] = muted
            if len(heard) < len(mics):
                return
            off = [n for n in mics if heard[n]]
            if off and len(off) == len(mics):
                self._set(number, "mic", "look", "Muted in OBS: " + ", ".join(off))
            elif off:
                self._set(number, "mic", "ok", ", ".join(n for n in mics if not heard[n]) + " is on (muted: " + ", ".join(off) + ")")
            else:
                self._set(number, "mic", "ok", ", ".join(mics) + (" is" if len(mics) == 1 else " are") + " on")
        for name in mics:
            effects.muted(name, lambda muted, name=name: told(name, muted))

    def _requests(self, number):
        twitch = self.plugin.deck._twitch()
        if twitch is None:
            return self._set(number, "requests", "skip", "Not checked: the plugin Twitch is off")
        waiting = self.api.shared("twitch", "requests")
        count = len(waiting()) if callable(waiting) else 0
        queue = f" · {count} in the queue" if count else ""
        if not twitch.settings.get("requests"):
            return self._set(number, "requests", "look", "Paused" + queue, ("Open them", lambda: self._open_requests(twitch)))
        self._set(number, "requests", "ok", "Open" + queue)

    def _open_requests(self, twitch):
        twitch.take_requests(True)
        self.check()

    def _discord(self, number):
        discord = self.plugin.discord
        fix = ("Fill in…", lambda: self.plugin.open_part(self._part("Settings › Webhooks")))
        if not discord.rule("live"):
            return self._set(number, "discord", "skip", "Not checked: the live message is off")
        link = discord.link
        if not link:
            return self._set(number, "discord", "bad", "The live message has no webhook link", fix)

        def done(about, error):
            if error is None:
                self._set(number, "discord", "ok", "Live message ready (webhook works)")
            else:
                self._set(number, "discord", "bad", f"The webhook doesn't work: {error}", fix)
        self.api.run_in_background(lambda: webhook.about(link), done)       # (only asks: nothing is sent to Discord)

    def _riot(self, number, game):
        if "riot" not in self.results:
            return
        league = self.plugin.league
        if game is not None and game != LEAGUE:
            return self._set(number, "riot", "skip", "Not checked: your game isn't League")
        if not league.key:
            return self._set(number, "riot", "skip" if game is None else "bad", "No key from Riot yet",
                             ("Fill in…", lambda: self.plugin.open_part(self._part("Settings › League of Legends"))))

        def done(_, error):
            if error is None:
                self._set(number, "riot", "ok", "Riot accepts the key")
            else:
                self._set(number, "riot", "bad", "Riot doesn't accept the key (a key of 24 hours runs out)",
                          ("Fill in…", lambda: self.plugin.open_part(self._part("Settings › League of Legends"))))
        self.api.run_in_background(lambda: league.riot.level("-"), done)

    @staticmethod
    def _part(name):
        from .tabs import PARTS
        return PARTS.index(name) if name in PARTS else 0

    # ------------------------------------------------------------ when it shows itself (plugin.py calls look() each second)
    def look(self):
        if not self._started:
            self._started = True
            today = time.strftime("%Y-%m-%d")
            if self.rule("day") and self.rule("day_shown") != today:
                self._rules["day_shown"] = today
                self.plugin.save_soon()
                self.api.after(8000, lambda: self.check(pop=True))     # (the other plugins and OBS first)
        soon = self.api.starting_soon is not None
        effects = self.plugin.effects
        obs = bool(effects is not None and effects.connected)
        if effects is not None and (WATCH in effects.wanted) != bool(self.rule("obs")):
            effects.use(WATCH, bool(self.rule("obs")))      # (to know when OBS opens, the connection has to be wanted)
        live = self.plugin.live
        was, self._was = self._was, {"soon": soon, "obs": obs, "live": live}
        if soon and was["soon"] is False and self.rule("soon") and not live:
            self.check(pop=True)
        elif obs and was["obs"] is False and self.rule("obs") and not live:
            self.check(pop=True)
        if live and was["live"] is False:
            self._went_live()
        if live and effects is not None and hasattr(effects, "open_sources"):
            self._seen.update(effects.open_sources())
        if not live and was["live"] and self._seen:
            self.change_rule("sources", dict(self._seen))
            self._seen = {}
        if self.summary()[0] != "wait" and (self.window is not None and time.time() - self.checked_at > AGAIN or
                                             self.plugin.deck.wants("ready") and not live and time.time() - self.checked_at > DECK):
            self.check()

    def _went_live(self):
        self._seen = {}
        channel = getattr(self.plugin.twitch, "channel", None)
        if channel is not None:
            channel.about(lambda now, problem: not problem and isinstance(now, dict) and self.change_rule(
                "last", {"title": now.get("title") or "", "game": now.get("game") or ""}))

    # ------------------------------------------------------------ the window
    def show(self):
        if self.window is not None and self.window.win.winfo_exists():
            self.window.win.deiconify()
            self.window.win.lift()
        else:
            self.window = ReadyWindow(self)
        if not self.results or time.time() - self.checked_at > AGAIN:
            self.check()


class ReadyWindow:
    def __init__(self, ready):
        self.ready, api = ready, ready.api
        c = self.colors = api.colors()
        win = self.win = api.open_window("Ready to go live?", "620x650")
        win.minsize(520, 360)
        win.protocol("WM_DELETE_WINDOW", self.close)
        top = tk.Frame(win, bg=c["BG"])
        top.pack(fill="x", padx=18, pady=(14, 6))
        tk.Label(top, text="Ready to go live?", bg=c["BG"], fg=c["FG"], font=("Segoe UI Semibold", 15)).pack(anchor="w")
        self.head = tk.Label(top, bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 10))
        self.head.pack(anchor="w")
        bottom = tk.Frame(win, bg=c["BG"])
        bottom.pack(side="bottom", fill="x", padx=18, pady=12)
        self.rows = tk.Frame(win, bg=c["BG"])
        self.rows.pack(fill="both", expand=True, padx=18)
        ttk.Button(bottom, text="Check again", command=ready.check).pack(side="left")
        tk.Label(bottom, text=f"checks again by itself every {AGAIN} seconds while open", bg=c["BG"], fg=c["MUTED"],
                 font=("Segoe UI", 9)).pack(side="left", padx=10)
        ttk.Button(bottom, text="Close, I'm fine", style="Accent.TButton", command=self.close).pack(side="right")
        self._drawn = None
        self.refresh()

    def close(self):
        self.ready.window = None
        self.ready._release()
        if self.win.winfo_exists():
            self.win.destroy()

    def refresh(self):
        if not self.win.winfo_exists():
            self.ready.window = None
            return
        c, ready = self.colors, self.ready
        state, text = ready.summary()
        self.head.configure(text=text if ready.results else "Nothing is ticked to check (Settings › General)",
                            fg={"ok": "#3fb950", "bad": "#e05a5a", "look": "#e0b040"}.get(state, c["MUTED"]))
        drawn = [(key, *ready.results[key][:2]) for key, _ in ready.checks() if key in ready.results]
        if drawn == self._drawn:
            return
        self._drawn = drawn
        for child in self.rows.winfo_children():
            child.destroy()
        names = dict(CHECKS)
        colors = {"ok": "#3fb950", "bad": "#e05a5a", "look": "#e0b040"}
        for key, mark, text in drawn:
            fix = ready.results[key][2]
            row = tk.Frame(self.rows, bg=c["PANEL"])
            row.pack(fill="x", pady=2)
            tk.Label(row, text=MARKS[mark], width=2, bg=c["PANEL"], fg=colors.get(mark, c["MUTED"]),
                     font=("Segoe UI Semibold", 12)).pack(side="left", padx=(8, 4), pady=5)
            words = tk.Frame(row, bg=c["PANEL"])
            words.pack(side="left", fill="x", expand=True, pady=4)
            tk.Label(words, text=names[key], bg=c["PANEL"], fg=c["FG"], font=("Segoe UI Semibold", 10)).pack(anchor="w")
            tk.Label(words, text=text, bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9), wraplength=420,
                     justify="left").pack(anchor="w")
            if fix is not None and mark in ("bad", "look"):
                ttk.Button(row, text=fix[0], command=fix[1]).pack(side="right", padx=8)


class TitleWindow:
    """Change the title and the game, from the check."""
    def __init__(self, ready, title, game):
        self.ready, api = ready, ready.api
        c = api.colors()
        over = ready.window.win if ready.window is not None else api.root
        win = self.win = api.open_window("Title and game", "460x220")
        win.transient(over)
        frame = tk.Frame(win, bg=c["BG"])
        frame.pack(fill="both", expand=True, padx=18, pady=14)
        ttk.Label(frame, text="Title").grid(row=0, column=0, sticky="w", pady=4)
        self.title = tk.StringVar(win, title)
        ttk.Entry(frame, textvariable=self.title, width=44).grid(row=0, column=1, sticky="we", pady=4)
        ttk.Label(frame, text="Game").grid(row=1, column=0, sticky="w", pady=4, padx=(0, 10))
        self.game = tk.StringVar(win, game)
        ttk.Entry(frame, textvariable=self.game, width=44).grid(row=1, column=1, sticky="we", pady=4)
        self.note = ttk.Label(frame, style="Muted.TLabel", text="")
        self.note.grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))
        buttons = tk.Frame(frame, bg=c["BG"])
        buttons.grid(row=3, column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(buttons, text="Cancel", command=win.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(buttons, text="Change on Twitch", style="Accent.TButton", command=self._save).pack(side="right")
        self.was = (title, game)
        wait_over(win, over)

    def _save(self):
        channel = getattr(self.ready.plugin.twitch, "channel", None)
        title, game = self.title.get().strip(), self.game.get().strip()
        if channel is None:
            self.note.configure(text="Twitch isn't connected.")
            return
        left = [what for what, now, was in (("title", title, self.was[0]), ("game", game, self.was[1])) if now and now != was]
        if not left:
            self.win.destroy()
            return
        self.note.configure(text="Asking Twitch…")

        def done(what, answer, problem):
            if not self.win.winfo_exists():
                return
            if problem or (what == "game" and not answer):
                self.note.configure(text=f"Twitch didn't change the {what}" + (": no game like that" if what == "game" and not problem else
                                                                               f" ({problem})"))
                return
            left.remove(what)
            if not left:
                self.win.destroy()
                self.ready.check()
        if "title" in left:
            channel.change_title(title, lambda answer, problem: done("title", answer, problem))
        if "game" in left:
            channel.change_game(game, lambda answer, problem: done("game", answer, problem))
