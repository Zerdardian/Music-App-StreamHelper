"""The page Settings › Discord: the webhook, the message when you go live, and what happens when the stream ends (see discord.py).
On the right how the message looks in Discord."""

import tkinter as tk
from tkinter import filedialog, ttk

from .discord import ENDS, MENTIONS, WORDS, ended
from .editor import Choice
from .textbox import TextBox, entry
from .words import fill

HALF = 290                      # pixels of text in a column
TYPED = 700                     # ms after the last key before it's kept
DISCORD, CARD, NAME, SOFT, LINK = "#2b2d31", "#232428", "#ffffff", "#949ba4", "#00a8fc"
EXAMPLE_TITLE, EXAMPLE_GAME = "Chill songs and chat", "Just Chatting"


class DiscordPage:
    def __init__(self, pages, page):
        self.pages, self.plugin, self.win, self.colors = pages, pages.plugin, pages.win, pages.colors
        self.discord, c = self.plugin.discord, pages.colors
        self._soon = None
        self.chosen = ""                # a picture file chosen, not yet on the webhook
        self._pictures = {}             # size -> the PhotoImage shown (Tk forgets one nothing keeps)
        for column in (0, 1):
            page.columnconfigure(column, weight=1, uniform="half")
        left, right = ttk.Frame(page), ttk.Frame(page)
        for column, half in enumerate((left, right)):
            half.grid(row=0, column=column, sticky="new", padx=(0, 26) if not column else 0)

        pages._head(left, "THE WEBHOOK", 0)
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(0, 4))
        ttk.Label(row, text="Webhook").pack(side="left")
        self.link = entry(c, row, self.discord.link, 22)
        self.link.configure(show="•")
        self.link.pack(side="right", ipady=3)
        self.link.bind("<FocusOut>", lambda e: self._keep_link())
        self.link.bind("<Return>", lambda e: self._keep_link())
        pages._note(left, "Discord: a channel's settings › Integrations › Webhooks › Copy Webhook URL. Keep it to yourself: it's kept encrypted on this PC.",
                    0, HALF)
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(8, 0))
        self.test = ttk.Button(row, text="Send a test", takefocus=0, command=self._test)
        self.test.pack(side="left")
        self.told = ttk.Label(row, style="Muted.TLabel", wraplength=HALF - 100, justify="left")
        self.told.pack(side="left", padx=10)

        pages._head(left, "ITS NAME AND PICTURE")
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(0, 6))
        self.face = tk.Label(row, bg=c["PANEL"], width=6, height=3)
        self.face.pack(side="left")
        side = ttk.Frame(row)
        side.pack(side="left", fill="x", expand=True, padx=(12, 0))
        ttk.Button(side, text="Choose a picture…", takefocus=0, command=self._choose).pack(anchor="w")
        line = ttk.Frame(side)
        line.pack(fill="x", pady=(6, 0))
        ttk.Label(line, text="Name").pack(side="left")
        self.name = entry(c, line, self.discord.rule("name"), 20)
        self.name.pack(side="right", ipady=3)
        self.name.bind("<KeyRelease>", lambda e: self._show_preview(), add="+")
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(2, 0))
        self.put = ttk.Button(row, text="Put them on the webhook", takefocus=0, command=self._put_look)
        self.put.pack(side="left")
        self.look_told = ttk.Label(left, style="Muted.TLabel", wraplength=HALF, justify="left")
        self.look_told.pack(anchor="w", pady=(4, 0))
        pages._note(left, "Discord shows them with every message of this webhook, also those of Add… › Post to Discord. "
                          "A picture is made square, from its middle.", 4, HALF)

        pages._head(left, "WHEN YOU GO LIVE")
        self.live = tk.BooleanVar(self.win, self.discord.rule("live"))
        ttk.Checkbutton(left, text="Post a message", variable=self.live, takefocus=0, command=lambda: self._change("live", bool(self.live.get()))).pack(anchor="w", pady=(0, 4))
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(0, 6))
        ttk.Label(row, text="Mention").pack(side="left")
        self.mention = Choice(row, MENTIONS, self.discord.rule("mention"), 16, lambda: self._change("mention", self.mention.value))
        self.mention.pack(side="right")
        self.text = TextBox(c, left, self.discord.rule("text").split("\n"), 3)
        self.text.box.pack(fill="x")
        self.plugin.api.field_menu(self.text.box, WORDS)
        self.text.box.bind("<KeyRelease>", lambda e: self._typed(), add="+")
        self.text.box.bind("<FocusOut>", lambda e: self._keep_text(), add="+")
        self.card = tk.BooleanVar(self.win, self.discord.rule("card"))
        ttk.Checkbutton(left, text="A card with the title, the game and a picture", variable=self.card, takefocus=0,
                        command=lambda: self._change("card", bool(self.card.get()))).pack(anchor="w", pady=(6, 0))

        pages._head(left, "WHEN THE STREAM ENDS")
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(0, 6))
        ttk.Label(row, text="Then").pack(side="left")
        self.end = Choice(row, ENDS, self.discord.rule("end"), 24, lambda: self._change("end", self.end.value))
        self.end.pack(side="right")
        pages._note(left, "A short drop of the stream doesn't count: it waits 5 minutes.", 0, HALF)

        pages._head(right, "HOW IT LOOKS IN DISCORD", 0)
        self._preview(right)
        pages._note(right, "Filled in: {channel}, {title}, {game} and {link} (type { for the list). Here with an example title. After the stream, "
                    "“is live!” becomes “was live”, and the picture goes.", 8, HALF)
        note = tk.Frame(right, bg=c["PANEL"])
        note.pack(fill="x", pady=(14, 0))
        tk.Frame(note, bg=c["ACCENT"], width=3).pack(side="left", fill="y")
        tk.Label(note, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 9), wraplength=HALF - 20, justify="left", padx=12, pady=7,
                 text="Also as an action: Add… › Post to Discord, in commands, timers and alerts, with the same webhook. "
                      "Such as a message when a raid comes in.").pack(side="left")
        self._show_faces()
        self.refresh()

    # ------------------------------------------------------------ the preview
    def _preview(self, page):
        box = tk.Frame(page, bg=DISCORD, padx=12, pady=10)
        box.pack(fill="x")
        self.shown_face = tk.Label(box, bg="#9b7fe0", width=4, height=2)
        self.shown_face.pack(side="left", anchor="n")
        body = tk.Frame(box, bg=DISCORD)
        body.pack(side="left", fill="x", expand=True, padx=(10, 0))
        top = tk.Frame(body, bg=DISCORD)
        top.pack(anchor="w")
        self.shown_name = tk.Label(top, text="Your webhook", bg=DISCORD, fg=NAME, font=("Segoe UI", 9, "bold"))
        self.shown_name.pack(side="left")
        tk.Label(top, text=" APP ", bg="#5865f2", fg=NAME, font=("Segoe UI", 7, "bold")).pack(side="left", padx=4)
        tk.Label(top, text="Today", bg=DISCORD, fg=SOFT, font=("Segoe UI", 8)).pack(side="left")
        self.shown = tk.Label(body, bg=DISCORD, fg="#dbdee1", font=("Segoe UI", 9), wraplength=HALF - 60, justify="left")
        self.shown.pack(anchor="w")
        self.shown_card = tk.Frame(body, bg=CARD)
        tk.Frame(self.shown_card, bg="#9b7fe0", width=4).pack(side="left", fill="y")
        inside = tk.Frame(self.shown_card, bg=CARD, padx=10, pady=8)
        inside.pack(side="left", fill="x", expand=True)
        self.shown_title = tk.Label(inside, bg=CARD, fg=LINK, font=("Segoe UI", 9, "bold"))
        self.shown_title.pack(anchor="w")
        self.shown_game = tk.Label(inside, bg=CARD, fg=SOFT, font=("Segoe UI", 8))
        self.shown_game.pack(anchor="w")
        tk.Label(inside, text="a picture of the stream", bg="#34363c", fg=SOFT, font=("Segoe UI", 8), height=4).pack(fill="x", pady=(6, 0))

    def _picture(self, size):
        """The chosen picture (or the one on the webhook), round as in Discord, or None."""
        path = self.chosen or self.discord.picture
        if not path:
            return None
        try:
            from PIL import Image, ImageDraw, ImageOps, ImageTk
            with Image.open(path) as image:
                image = ImageOps.fit(ImageOps.exif_transpose(image).convert("RGBA"), (size * 3, size * 3), Image.LANCZOS)
        except Exception:
            return None
        mask = Image.new("L", image.size, 0)
        ImageDraw.Draw(mask).ellipse((0, 0, *image.size), fill=255)
        back = Image.new("RGBA", image.size, (0, 0, 0, 0))
        back.paste(image, mask=mask)
        self._pictures[size] = ImageTk.PhotoImage(back.resize((size, size), Image.LANCZOS))
        return self._pictures[size]

    def _show_faces(self):
        for label, size, color in ((self.face, 56, self.colors["BG"]), (self.shown_face, 32, DISCORD)):
            picture = self._picture(size)
            if picture is not None:
                label.configure(image=picture, width=size, height=size, bg=color)
            else:
                label.configure(image="", width=6 if size > 40 else 4, height=3 if size > 40 else 2, bg="#9b7fe0")

    def _choose(self):
        path = filedialog.askopenfilename(parent=self.win, title="A picture for the webhook",
                                          filetypes=[("Pictures", "*.png *.jpg *.jpeg *.gif *.webp *.bmp"), ("All files", "*.*")])
        if path:
            self.chosen = path
            self._show_faces()
            self.look_told.configure(text="Not on the webhook yet.")

    def _put_look(self):
        self._keep_link()
        self.look_told.configure(text="Sending…")

        def told(problem):
            if not self.look_told.winfo_exists():
                return
            if not problem:
                self.chosen = ""
                self._show_faces()
            self.look_told.configure(text=problem or "Done: Discord shows them from now on.")
        self.discord.set_look(self.name.get(), self.chosen, told)

    def _show_preview(self):
        self.shown_name.configure(text=" ".join(self.name.get().split()) or self.discord.rule("name") or "Your webhook")
        values = self.discord.values(EXAMPLE_TITLE, EXAMPLE_GAME)[0]
        text = fill(" ".join(self._text().split(" ")), values).strip()
        call = MENTIONS.get(self.mention.value, "") if self.mention.value else ""
        self.shown.configure(text=(call + " " if call else "") + text)
        if self.card.get():
            self.shown_card.pack(fill="x", pady=(6, 0))
            self.shown_title.configure(text=values["title"])
            self.shown_game.configure(text=values["game"])
        else:
            self.shown_card.pack_forget()
        self.ended = ended(text)

    # ------------------------------------------------------------ changes
    def _text(self):
        return "\n".join(self.text.get())

    def _change(self, name, value):
        self.discord.change_rule(name, value)
        self._show_preview()

    def _typed(self):
        if self._soon is not None:
            self.win.after_cancel(self._soon)
        self._soon = self.win.after(TYPED, self._keep_text)
        self._show_preview()

    def _keep_text(self):
        if self._soon is not None:
            self.win.after_cancel(self._soon)
            self._soon = None
        text = self._text()[:1500]
        if text.strip() and text != self.discord.rule("text"):
            self._change("text", text)

    def _keep_link(self):
        why = self.discord.set_link(self.link.get())
        self.told.configure(text=why or ("Kept, encrypted on this PC." if self.discord.link else ""))
        self.refresh()

    def _test(self):
        self._keep_link()
        self._keep_text()
        if not self.discord.link:
            self.told.configure(text="Paste the link first.")
            return
        self.told.configure(text="Sending…")
        self.discord.test(lambda problem: self.told.winfo_exists() and self.told.configure(text=problem))

    def refresh(self):
        for var, name in ((self.live, "live"), (self.card, "card")):
            if var.get() != self.discord.rule(name):
                var.set(self.discord.rule(name))
        for box, name in ((self.mention, "mention"), (self.end, "end")):
            if box.value != self.discord.rule(name) and self.discord.rule(name) in box.choices:
                box.current(box.choices.index(self.discord.rule(name)))
        self._show_preview()
