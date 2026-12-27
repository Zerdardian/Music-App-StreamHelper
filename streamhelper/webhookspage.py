"""The tab Settings › Webhooks (board 225): every webhook Stream helper posts with, one row each (see webhooks.py). And WhereLine: the line on
the other pages (Discord, Patch notes, Schedule, Command list, Moderator log, !clip) that says what they're posted with."""

import tkinter as tk
from tkinter import filedialog, ttk

from .editor import Choice
from .textbox import entry
from .webhooks import KINDS, TITLES

WIDE = 640
GREEN, GOLD, RED, BLUE = "#1db954", "#e0a030", "#ff6b6b", "#5ba3ff"
STATES = {"used": ("used", GREEN), "backup": ("backup", "#9a9a9a"), "none": ("none", RED)}


def round_picture(path, size, master):
    """A round picture of this file, or None."""
    if not path:
        return None
    try:
        from PIL import Image, ImageDraw, ImageOps, ImageTk
        with Image.open(path) as image:
            image = ImageOps.fit(ImageOps.exif_transpose(image).convert("RGBA"), (size * 3, size * 3), Image.LANCZOS)
        mask = Image.new("L", image.size, 0)
        ImageDraw.Draw(mask).ellipse((0, 0, *image.size), fill=255)
        back = Image.new("RGBA", image.size, (0, 0, 0, 0))
        back.paste(image, mask=mask)
        return ImageTk.PhotoImage(back.resize((size, size), Image.LANCZOS), master=master)
    except Exception:
        return None


class Row:
    """One webhook: its state, link (or whose it shares), Test, and its name and picture."""

    def __init__(self, page, parent, key, emoji, title, example, tip):
        self.page, self.key, self.title, self.tip = page, key, title, tip
        hooks, c = page.hooks, page.colors
        self.chosen = ""                # a picture file chosen, not yet on the webhook
        self._face = None
        self.frame = ttk.Frame(parent)
        tk.Frame(self.frame, bg=c["TRACK_BG"], height=1).pack(fill="x", pady=(0, 8))
        top = ttk.Frame(self.frame)
        top.pack(fill="x")
        ttk.Label(top, text=f"{emoji}  {title}", font=("Segoe UI Semibold", 10), width=24).pack(side="left")
        self.state = tk.Label(top, bg=c["BG"], font=("Segoe UI", 8), padx=6)
        self.state.pack(side="left")
        ttk.Label(top, text=f"→ {example}", style="Muted.TLabel").pack(side="left", padx=(8, 0))
        ttk.Button(top, text="Test", width=6, takefocus=0, command=self._test).pack(side="right")
        self.link = entry(c, top, hooks.own_link(key), 26)
        self.link.configure(show="•")
        self.link.bind("<FocusOut>", lambda e: self._keep_link())
        self.link.bind("<Return>", lambda e: self._keep_link())
        choices = hooks.choices(key)
        self.share = None
        if choices is not None:
            self.share = Choice(top, choices, hooks.sharing(key) or "own", 26, self._shared)
        self.look = ttk.Frame(self.frame)
        if hooks.has_look(key):
            self.look.pack(fill="x", pady=(6, 0))
            self.face = tk.Label(self.look, bg="#9b7fe0", width=2, height=1)
            self.face.pack(side="left")
            self.name = entry(c, self.look, hooks.name(key), 22)
            self.name.pack(side="left", padx=(10, 0), ipady=2)
            self.name.bind("<Return>", lambda e: self._put())
            self.pick = ttk.Button(self.look, text="Picture…", takefocus=0, command=self._choose)
            self.put = ttk.Button(self.look, text="Keep", takefocus=0, command=self._put)
            self.about = ttk.Label(self.look, style="Muted.TLabel", wraplength=210, justify="left")
        self.told = ttk.Label(self.frame, style="Muted.TLabel", wraplength=WIDE, justify="left")
        self.told.pack(anchor="w", pady=(4, 8))
        self.refresh()

    def alive(self):
        return self.told.winfo_exists()

    def refresh(self):
        hooks = self.page.hooks
        word, color = STATES[hooks.state(self.key)]
        self.state.configure(text=word, fg=color, highlightthickness=1, highlightbackground=color)
        whose = hooks.sharing(self.key)
        if self.share is not None:
            self.share.set_value(whose or "own")
            self.share.pack(side="right", padx=(0, 8))
        if whose:
            self.link.pack_forget()
        elif self.share is not None:
            self.link.pack(side="right", padx=(0, 8), before=self.share, ipady=2)
        else:
            self.link.pack(side="right", padx=(0, 8), ipady=2)
        if hooks.has_look(self.key):
            self._show_face()
            if whose:
                self.pick.pack_forget()
                self.about.configure(text=f"name for these messages · picture of {TITLES['live' if whose == 'live' else 'mods_list']}")
            else:
                self.pick.pack(side="left", padx=(8, 0))
                self.about.configure(text=self.tip or "Discord shows them with every message of this webhook.")
            self.put.pack(side="left", padx=(6, 0))
            self.about.pack(side="left", padx=(10, 0))
        elif self.key == "clip":
            self.told.configure(text=self.told.cget("text") or "Posted with the name and Twitch picture of who made it (in !clip's editor).")

    def _show_face(self):
        path = self.chosen or self.page.hooks.picture(self.key)
        self._face = round_picture(path, 22, self.page.win)
        if self._face is not None:
            self.face.configure(image=self._face, width=22, height=22, bg=self.page.colors["BG"])
        else:
            self.face.configure(image="", width=2, height=1, bg="#9b7fe0")

    # ------------------------------------------------------------ changes
    def _keep_link(self):
        if self.page.hooks.sharing(self.key):
            return ""
        problem = self.page.hooks.set_link(self.key, self.link.get())
        self.told.configure(text=problem or ("Kept, encrypted on this PC." if self.link.get().strip() and self.key != "clip" else ""))
        self.page.refresh()
        return problem

    def _shared(self):
        self.page.hooks.share(self.key, "" if self.share.value == "own" else self.share.value)
        self.name.delete(0, "end")
        self.name.insert(0, self.page.hooks.name(self.key))
        self.page.refresh()

    def _choose(self):
        path = filedialog.askopenfilename(parent=self.page.win, title=f"A picture for the webhook of {self.title}",
                                          filetypes=[("Pictures", "*.png *.jpg *.jpeg *.gif *.webp *.bmp"), ("All files", "*.*")])
        if path:
            self.chosen = path
            self._show_face()
            self.told.configure(text="Not on the webhook yet: press Keep.")

    def _put(self):
        if self._keep_link():
            return
        sharing = self.page.hooks.sharing(self.key)
        self.told.configure(text="" if sharing else "Sending…")

        def told(problem):
            if not self.alive():
                return
            if not problem:
                self.chosen = ""
            self.told.configure(text=problem or ("Kept: its messages show this name." if sharing else "Done: Discord shows them from now on."))
            self._show_face()
        self.page.hooks.set_look(self.key, self.name.get(), self.chosen, told)

    def _test(self):
        if self._keep_link():
            return
        self.told.configure(text="Sending…")
        self.page.hooks.test(self.key, lambda problem: self.alive() and self.told.configure(text=problem))


class WebhooksPage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.win, self.colors = pages, pages.plugin, pages.win, pages.colors
        self.hooks, c = self.plugin.webhooks, pages.colors
        pages._head(page, "WEBHOOKS", 0)
        pages._note(page, "Every webhook Stream helper posts with, in one place. A webhook is a channel's link: Discord › the channel's "
                          "settings › Integrations › Webhooks › Copy Webhook URL. Keep them to yourself: they're kept encrypted on this PC.", 0, WIDE)
        self.bot = tk.Frame(page, bg=c["PANEL"], padx=12, pady=8, highlightthickness=1, highlightbackground=BLUE)
        self.bot_text = tk.Label(self.bot, bg=c["PANEL"], fg=c["FG"], justify="left", wraplength=WIDE - 30, anchor="w",
                                 text="The Discord bot sends your messages now. These webhooks are its backup (when it can't send), and for "
                                      "what you set to “Webhook” on its Messages page.")
        self.bot_text.pack(anchor="w")
        self.rows_frame = ttk.Frame(page)
        self.rows_frame.pack(fill="x", pady=(10, 0))
        self.bottom = ttk.Frame(self.rows_frame)
        self.bottom.pack(fill="x")
        self.rows = [Row(self, self.rows_frame, key, emoji, title, example, tip) for key, emoji, title, example, tip, _k, _s in KINDS]
        tk.Frame(self.bottom, bg=c["TRACK_BG"], height=1).pack(fill="x", pady=(0, 10))
        line = ttk.Frame(self.bottom)
        line.pack(fill="x")
        ttk.Button(line, text="Same name and picture for all", takefocus=0, command=self._same).pack(side="left")
        ttk.Label(line, text="those of Live on Discord, on every webhook and kind; change any one after", style="Muted.TLabel").pack(
            side="left", padx=(10, 0))
        self.same_told = ttk.Label(self.bottom, style="Muted.TLabel", wraplength=WIDE, justify="left")
        self.same_told.pack(anchor="w", pady=(4, 0))
        self.refresh()

    def refresh(self):
        if self.hooks.bot_on():
            self.bot.pack(fill="x", pady=(10, 0), before=self.rows_frame)
        else:
            self.bot.pack_forget()
        for row in self.rows:
            row.frame.pack_forget()
        for row in self.rows:
            if self.hooks.shown(row.key):
                row.frame.pack(fill="x", before=self.bottom)
                row.refresh()

    def _same(self):
        self.same_told.configure(text="Sending…")

        def told(problem, count):
            if not self.same_told.winfo_exists():
                return
            self.same_told.configure(text=problem or f"Done: {count} webhook{'s' * (count != 1)} changed, and the kinds that share show it too.")
            for row in self.rows:
                if self.hooks.has_look(row.key):
                    row.name.delete(0, "end")
                    row.name.insert(0, self.hooks.name(row.key))
            self.refresh()
        self.hooks.same_for_all(told)


class WhereLine:
    """On a page of one kind: what it's posted with (a webhook of Settings › Webhooks, or the Discord bot), with a button to go there."""

    def __init__(self, pages, parent, key, width=WIDE):
        self.plugin, self.key = pages.plugin, key
        c = pages.colors
        self.frame = tk.Frame(parent, bg=c["PANEL"], padx=10, pady=7, highlightthickness=1, highlightbackground=BLUE)
        self.fg = c["FG"]
        self.text = tk.Label(self.frame, bg=c["PANEL"], fg=c["FG"], justify="left", anchor="w", wraplength=width - 130)
        self.text.pack(side="left", fill="x", expand=True)
        ttk.Button(self.frame, text="Webhooks…", takefocus=0, command=self.plugin.open_webhooks).pack(side="right", padx=(8, 0))
        self.text.pack_forget()
        self.text.pack(side="left", fill="x", expand=True)
        self.refresh()

    def pack(self, **options):
        self.frame.pack(**options)
        return self

    def refresh(self):
        hooks, key = self.plugin.webhooks, self.key
        state, whose = hooks.state(key), hooks.sharing(key)
        name = hooks.name(key)
        hook = f"the webhook of “{TITLES['live' if whose == 'live' else 'mods_list' if whose == 'mods' else key]}”"
        if state == "backup":
            text = f"Sent by the Discord bot (its channel: Discord bot › Messages). When it can't send: {hook}."
        elif state == "none" and hooks.bot_on():
            text = "Without a webhook: the Discord bot sends it when it has a channel for it (Discord bot › Messages), else it isn't posted."
        elif state == "none":
            text = f"No webhook yet: give “{TITLES[key]}” one in Settings › Webhooks."
        else:
            text = f"Posted with {hook}" + (f", as “{name}”" if whose and name else "") + "."
        self.text.configure(text=text, fg=GOLD if state == "none" and not hooks.bot_on() else self.fg)
