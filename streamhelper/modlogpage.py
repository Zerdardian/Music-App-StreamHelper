"""The tab Moderation › Log on Discord (see modlog.py): what goes in the log, and a test message."""

import tkinter as tk
from tkinter import ttk


ORANGE = "#e0a030"
WIDE = 560


class ModLogPage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.win, c = pages, pages.plugin, pages.win, pages.colors
        self.log, self.colors = self.plugin.mod_log, c
        rules = self.log.rules

        ttk.Label(page, text="THE MODERATOR LOG ON DISCORD", style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        ttk.Label(page, style="Muted.TLabel", wraplength=WIDE, justify="left",
                  text="A message on Discord for each change to your commands and each moderator action: who did what, to whom, and "
                       "why. Best in a channel only you and your mods see. Messages wait a few seconds and go together.").pack(anchor="w")
        self.on = tk.BooleanVar(self.win, rules["on"])
        ttk.Checkbutton(page, text="Keep a moderator log on Discord", variable=self.on, takefocus=0,
                        command=lambda: (self.log.change(on=bool(self.on.get())), self.refresh())).pack(anchor="w", pady=(12, 0))
        from .webhookspage import WhereLine
        self.where = WhereLine(pages, page, "modlog", WIDE).pack(fill="x", pady=(10, 0))
        self.after_hook = ttk.Frame(page)
        self.after_hook.pack(fill="x")

        ttk.Label(self.after_hook, text="WHAT GOES IN IT", style="Section.TLabel").pack(anchor="w", pady=(16, 4))
        self.ticks = {}
        for key, text in (("commands", "Commands: new, changed or removed (in chat with !addcom, !editcom, !delcom, or in the player)"),
                          ("stream", "The title or game changed with !title or !game in chat (what it was, and who)"),
                          ("ours", "What Stream helper's moderation does: its rules, the Moderation tool, the chat in the player"),
                          ("practice", "Also what it only practised (Practice mode: nothing really happened)"),
                          ("twitch", "What your mods do on Twitch itself: bans, timeouts, deleted messages, chat modes and more")):
            var = self.ticks[key] = tk.BooleanVar(self.win, rules[key])
            ttk.Checkbutton(self.after_hook, text=text, variable=var, takefocus=0,
                            command=lambda k=key, v=var: (self.log.change(**{k: bool(v.get())}), self.refresh())).pack(
                anchor="w", pady=(4, 0), padx=(22, 0) if key == "practice" else 0)
        self.needs = ttk.Frame(self.after_hook)
        self.needs_text = ttk.Label(self.needs, foreground=ORANGE, wraplength=WIDE - 120, justify="left")
        self.needs_text.pack(side="left")
        self.allow = ttk.Button(self.needs, text="Allow…", takefocus=0,
                                command=lambda: self.plugin.twitch is not None and self.plugin.twitch.ask_permission())
        self.allow.pack(side="right")
        ttk.Label(self.after_hook, style="Muted.TLabel", wraplength=WIDE, justify="left",
                  text="What Stream helper did itself is in it once, also when Twitch tells it again. Twitch tells what mods do "
                       "once it allows “seeing what your mods do” (needs the plugin Twitch 1.12.0).").pack(anchor="w", pady=(8, 0))
        row = ttk.Frame(self.after_hook)
        row.pack(fill="x", pady=(14, 0))
        ttk.Button(row, text="Send a test message", takefocus=0, command=self._try).pack(side="left")
        self.told = ttk.Label(self.after_hook, style="Muted.TLabel", wraplength=WIDE, justify="left")
        self.told.pack(anchor="w", pady=(6, 0))
        self.refresh()

    def alive(self):
        return self.told.winfo_exists()

    def _try(self):
        self.told.configure(text="Sending…")
        self.log.try_it(lambda text: self.alive() and self.told.configure(text=text))

    def _state(self):
        log = self.log
        if not log.rule("on"):
            return "Off."
        if not log.link():
            return "Give it a webhook first: Webhooks…."
        if log.problem:
            return log.problem
        return f"On. {log.sent} sent since the player started." if log.sent else "On."

    def refresh(self):
        if not self.alive():
            return
        log = self.log
        self.on.set(log.rule("on"))
        self.where.refresh()
        for key, var in self.ticks.items():
            var.set(log.rule(key))
        missing = log.missing()
        twitch = self.plugin.twitch
        if missing:
            allowing = getattr(twitch, "allowing", "") if twitch is not None else ""
            self.needs_text.configure(text=allowing or missing)
            self.allow.configure(text="Open it again" if allowing else "Allow…")
            if "1.12.0" in missing:
                self.allow.pack_forget()
            else:
                self.allow.pack(side="right")
            self.needs.pack(fill="x", pady=(8, 0), after=self.ticks_last())
        else:
            self.needs.pack_forget()
        if not self.told.cget("text").endswith("…"):
            self.told.configure(text=self._state())

    def ticks_last(self):
        return [child for child in self.after_hook.winfo_children() if isinstance(child, ttk.Checkbutton)][-1]
