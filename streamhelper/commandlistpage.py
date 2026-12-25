"""The tab Commands › On Discord: the list of commands on Discord (see commandlist.py): which webhook, its title, posting it, and
which commands are in it."""

import time
import tkinter as tk
import webbrowser
from tkinter import ttk

from .commandlist import NAMES, ORDER
from .editor import Choice
from .textbox import entry

WIDE = 560                      # pixels of text
LIST_HIGH = 250


def ago(moment):
    seconds = time.time() - moment
    return "just now" if seconds < 90 else f"{int(seconds // 60)} minutes ago" if seconds < 3600 else \
        time.strftime("%d %b, %H:%M", time.localtime(moment)).lstrip("0")


class CommandListPage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.win, c = pages, pages.plugin, pages.win, pages.colors
        self.list, self.colors = self.plugin.command_list, c
        self._ticks, self._shown = {}, None

        ttk.Label(page, text="THE LIST ON DISCORD", style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        ttk.Label(page, style="Muted.TLabel", wraplength=WIDE, justify="left",
                  text="Every command that's on, by group, in one message on Discord. When commands change, that same message "
                       "changes: no new posts. !commands answers in chat with its link.").pack(anchor="w")
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(12, 0))
        ttk.Label(row, text="Title", width=10).pack(side="left")
        self.title = entry(c, row, self.list.rule("title"), 30)
        self.title.pack(side="left", ipady=3)
        self.title.bind("<FocusOut>", lambda e: self._keep_title())
        self.title.bind("<Return>", lambda e: self._keep_title())
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(8, 0))
        ttk.Label(row, text="Invite", width=10).pack(side="left")
        self.invite = entry(c, row, self.list.rule("invite"), 30)
        self.invite.pack(side="left", ipady=3)
        self.invite.bind("<FocusOut>", lambda e: self._keep_invite())
        self.invite.bind("<Return>", lambda e: self._keep_invite())
        ttk.Label(page, style="Muted.TLabel", wraplength=WIDE, justify="left",
                  text="Your invite link, for {link} in the answer of !commands: everybody can open it, also who isn't on your "
                       "Discord yet. Make one that never expires (Invite People › Edit invite link). Without one, {link} is the "
                       "link to the list, which only works for who's on your Discord already; {message} is always that one.").pack(
            anchor="w", padx=(82, 0), pady=(4, 0))
        row = ttk.Frame(page)
        row.pack(fill="x", pady=(8, 0))
        ttk.Label(row, text="Webhook", width=10).pack(side="left")
        self.hook = Choice(row, {False: "Same as the live message", True: "Another webhook…"}, self.list.rule("own_hook"), 24, self._hook_chosen)
        self.hook.pack(side="left")
        self.own = ttk.Frame(page)
        line = ttk.Frame(self.own)
        line.pack(fill="x")
        self.own_link = entry(c, line, self.list.own_link, 40)
        self.own_link.configure(show="•")
        self.own_link.pack(side="left", ipady=3)
        self.own_link.bind("<FocusOut>", lambda e: self._keep_link())
        self.own_link.bind("<Return>", lambda e: self._keep_link())
        ttk.Button(line, text="Same name and picture as the live message", takefocus=0, command=self._same_look).pack(side="left", padx=(8, 0))
        ttk.Label(self.own, style="Muted.TLabel", wraplength=WIDE, justify="left",
                  text="Its own link, such as for a #commands channel. Kept encrypted on this PC.").pack(anchor="w", pady=(4, 0))
        self.same_note = ttk.Label(page, style="Muted.TLabel", wraplength=WIDE, justify="left",
                                   text="With the webhook of Settings › Discord: no new link needed.")
        self.after_hook = ttk.Frame(page)
        self.after_hook.pack(fill="x")
        self.auto = self._tick(self.after_hook, "Change it on Discord by itself when commands change (within a minute)", "auto")
        self.mods = self._tick(self.after_hook, "Also the commands for mods, in a group of their own", "mods")
        row = ttk.Frame(self.after_hook)
        row.pack(fill="x", pady=(10, 0))
        self.post_button = ttk.Button(row, text="Post it", takefocus=0, command=lambda: self._post(False))
        self.post_button.pack(side="left")
        self.again_button = ttk.Button(row, text="Post a new one", takefocus=0, command=lambda: self._post(True))
        self.open_button = ttk.Button(row, text="Open it on Discord ↗", takefocus=0, command=self._open)
        self.told = ttk.Label(self.after_hook, style="Muted.TLabel", wraplength=WIDE, justify="left")
        self.told.pack(anchor="w", pady=(6, 0))

        ttk.Label(page, text="IN THE LIST", style="Section.TLabel").pack(anchor="w", pady=(18, 6))
        ttk.Label(page, style="Muted.TLabel", wraplength=WIDE, justify="left",
                  text="Untick one to leave it out. Commands that are off are never in it. What it says next to a command: its "
                       "first text, or what it does.").pack(anchor="w", pady=(0, 6))
        box = ttk.Frame(page)
        box.pack(fill="x")
        self.canvas = tk.Canvas(box, bg=c["BG"], highlightthickness=0, height=LIST_HIGH, yscrollincrement=1)
        bar = ttk.Scrollbar(box, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        self.inside = tk.Frame(self.canvas, bg=c["BG"])
        self.canvas.create_window(0, 0, anchor="nw", window=self.inside)
        self.inside.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<MouseWheel>", self._wheel)
        ttk.Label(page, style="Muted.TLabel", wraplength=WIDE, justify="left",
                  text="!commands is on the tab Stream of Commands, with its own texts. It goes on by itself once the list is on "
                       "Discord.").pack(anchor="w", pady=(10, 0))
        self._hook_chosen(keep=False)
        self.refresh()

    def alive(self):
        return self.told.winfo_exists()

    def _tick(self, parent, text, rule):
        var = tk.BooleanVar(self.win, self.list.rule(rule))
        ttk.Checkbutton(parent, text=text, variable=var, takefocus=0,
                        command=lambda: (self.list.change_rule(rule, bool(var.get())), self.refresh())).pack(anchor="w", pady=(8, 0))
        return var

    def _wheel(self, event):
        if self.inside.winfo_height() > self.canvas.winfo_height():
            self.canvas.yview_scroll(-event.delta // 2, "units")

    # ------------------------------------------------------------ what's shown
    def refresh(self):
        if not self.alive():
            return
        posted = self.list.posted()
        focus = self.win.focus_get()
        for box, rule in ((self.title, "title"), (self.invite, "invite")):
            if box is not focus and box.get() != self.list.rule(rule):
                box.delete(0, "end")
                box.insert(0, self.list.rule(rule))
        self.post_button.configure(text="Change it now" if posted else "Post it")
        for button in (self.again_button, self.open_button):
            button.pack_forget()
        if posted:
            self.again_button.pack(side="left", padx=(8, 0))
            if posted.get("link"):
                self.open_button.pack(side="left", padx=(8, 0))
        if not self.told.cget("text").endswith("…"):
            self.told.configure(text=self._state())
        self._fill()

    def _state(self):
        posted = self.list.posted()
        if not self.list.link():
            return "Paste the link of a webhook first (here, or in Settings › Discord)."
        if not posted:
            return "Not on Discord yet."
        if self.list.changed_since() and self.list.failed():
            return "On Discord, but it couldn't be changed by itself (see the log): press Change it now to try again."
        if self.list.changed_since():
            return "On Discord, but the commands changed since: " + ("it's changed within a minute." if self.list.rule("auto")
                                                                       else "press Change it now.")
        return "On Discord, up to date."

    def _fill(self):
        commands, left_out, mods = self.list.commands(), set(self.list.rule("left_out")), self.list.rule("mods")
        shown = [(one, one[1] not in left_out) for one in commands]
        if shown == self._shown:
            return
        self._shown = shown
        for child in self.inside.winfo_children():
            child.destroy()
        c, self._ticks = self.colors, {}
        for group in ORDER:
            them = [one for one in commands if one[0] == group]
            if not them:
                continue
            off = group == "mods" and not mods
            tk.Label(self.inside, text=NAMES[group].upper() + ("  (not in it: see the tick above)" if off else ""), bg=c["BG"],
                     fg=c["MUTED"], font=("Segoe UI Semibold", 8)).pack(anchor="w", pady=(8, 2))
            for _, cid, name, about, note in them:
                var = tk.BooleanVar(self.win, cid not in left_out)
                tick = ttk.Checkbutton(self.inside, text=f"{name}   {about}" + (f"  ({note})" if note else ""), variable=var, takefocus=0,
                                       command=lambda cid=cid, var=var: self._ticked(cid, var.get()))
                tick.pack(anchor="w")
                if off:
                    tick.state(["disabled"])
                tick.bind("<MouseWheel>", self._wheel)
                self._ticks[cid] = var

    def _ticked(self, cid, on):
        left_out = [one for one in self.list.rule("left_out") if one != cid] + ([] if on else [cid])
        self.list.change_rule("left_out", left_out)
        self.told.configure(text=self._state())

    # ------------------------------------------------------------ doing things
    def _keep_title(self):
        title = " ".join(self.title.get().split())[:80]
        if title != self.list.rule("title"):
            self.list.change_rule("title", title)

    def _keep_invite(self):
        problem = self.list.set_invite(self.invite.get())
        if not problem:
            self.invite.delete(0, "end")
            self.invite.insert(0, self.list.rule("invite"))
        self.told.configure(text=problem or self._state())

    def _hook_chosen(self, keep=True):
        if keep:
            self.list.change_rule("own_hook", self.hook.value)
        if self.hook.value:
            self.same_note.pack_forget()
            self.own.pack(fill="x", pady=(6, 0), before=self.after_hook)
        else:
            self.own.pack_forget()
            self.same_note.pack(anchor="w", pady=(4, 0), before=self.after_hook)
        self.told.configure(text=self._state())

    def _keep_link(self):
        problem = self.list.set_own_link(self.own_link.get())
        self.told.configure(text=problem or self._state())

    def _same_look(self):
        self._keep_link()
        self.told.configure(text="Sending…")
        self.list.same_look(lambda problem: self.alive() and self.told.configure(text=problem or "Done: the same name and picture."))

    def _post(self, again):
        self._keep_title()
        self._keep_invite()
        if self.hook.value:
            self._keep_link()
        self.told.configure(text="Sending…")

        def told(problem):
            if self.alive():
                self.told.configure(text=problem or ("Posted." if again else "Done: it's on Discord."))
                self.refresh()
                self.win.after(4000, lambda: self.alive() and self.told.configure(text=self._state()))
        self.list.post(told, again)

    def _open(self):
        link = self.list.posted().get("link", "")
        if link:
            webbrowser.open(link)
