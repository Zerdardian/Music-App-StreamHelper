"""Preview… of the patch notes: the post as Discord will show it (the webhook's name and picture, the ping, the title, the pictures and
every card, ◀ ▶ between them), drawn here: nothing goes to Discord until Post. Copy as text gives the same patch notes as plain text."""

import io
import re
import time
import tkinter as tk
from tkinter import ttk

DISCORD_BG, EMBED_BG, TEXT, MUTED, NAME = "#313338", "#2b2d31", "#dbdee1", "#949ba4", "#f2f3f5"
MENTION_BG, MENTION_FG, BADGE, YELLOW = "#3c4270", "#c9cdfb", "#5865f2", "#f0b232"
WIDEST = 430                    # pixels of a picture in an embed
MARKS = re.compile(r"\\(.)|(\*\*)|(\*)")


def pieces(text):
    """[(words, (tags))] of Discord's words: **bold**, *italic*, \\ before a mark."""
    found, bold, italic, last = [], False, False, 0
    words = []

    def flush():
        if words:
            found.append(("".join(words), tuple(tag for tag, on in (("bold", bold), ("italic", italic)) if on)))
            words.clear()
    for match in MARKS.finditer(text):
        words.append(text[last:match.start()])
        last = match.end()
        if match.group(1) is not None:
            words.append(match.group(1))
            continue
        flush()
        if match.group(2):
            bold = not bold
        else:
            italic = not italic
    words.append(text[last:])
    flush()
    return [(words.replace("@\u200b", "@"), tags) for words, tags in found if words]


class Preview:
    def __init__(self, page, layout, messages, post, changing=""):
        """post(): Post was clicked here. changing: the title of a post that's being changed (Change… of Posted): then its button
        saves the change, and nobody gets pinged again."""
        self.page, self.notes, self.plugin = page, page.notes, page.plugin
        self.layout, self.messages, self._post = layout, messages, post
        self.card, self._pictures = 0, []
        c = self.colors = self.plugin.api.colors()
        win = self.win = self.plugin.api.open_window("Preview · how it looks on Discord", "640x780")
        win.minsize(520, 420)
        top = tk.Frame(win, bg=c["PANEL"], padx=14, pady=8)
        top.pack(fill="x")
        thread = bool(self.notes.saved["last"].get("thread"))
        title = changing or self.notes.title()
        self.where = tk.Label(top, bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9), anchor="w", justify="left", wraplength=380,
                              text=(f"# Changed in place: “{title}” (Discord shows “(edited)”)" if changing else
                                    f"# A forum channel: posted as a new thread “{title}”" if thread else
                                    f"# Your patch notes channel (in a forum channel: a new thread “{title}”)"))
        self.where.pack(side="left", fill="x", expand=True)
        self.next = ttk.Button(top, text="▶", width=3, takefocus=0, command=lambda: self.show(self.card + 1))
        self.next.pack(side="right")
        self.which = tk.Label(top, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 9))
        self.which.pack(side="right", padx=6)
        self.back = ttk.Button(top, text="◀", width=3, takefocus=0, command=lambda: self.show(self.card - 1))
        self.back.pack(side="right")

        bottom = tk.Frame(win, bg=c["PANEL"], padx=14, pady=10)
        bottom.pack(side="bottom", fill="x")
        call = self.notes.ping()[0]
        warn = "" if changing else \
            {"@everyone": "⚠ Pings @everyone", "@here": "⚠ Pings @here"}.get(call, f"⚠ Pings the role {self.notes.saved['role']}" if call else "")
        self.warning = tk.Label(bottom, bg=c["PANEL"], fg=YELLOW if warn else c["MUTED"], font=("Segoe UI", 9),
                                text=warn or ("Nobody gets pinged again" if changing else "Nobody gets pinged"))
        self.warning.pack(side="left")
        ttk.Button(bottom, text="Save on Discord" if changing else "Post", style="Accent.TButton", takefocus=0,
                   command=self._posting).pack(side="right")
        ttk.Button(bottom, text="Back", takefocus=0, command=win.destroy).pack(side="right", padx=8)
        ttk.Button(bottom, text="Copy as text", takefocus=0, command=self._copy).pack(side="right")
        self.told = tk.Label(bottom, bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9))
        self.told.pack(side="right", padx=8)

        middle = tk.Frame(win, bg=DISCORD_BG)
        middle.pack(fill="both", expand=True)
        bar = ttk.Scrollbar(middle, orient="vertical")
        self.canvas = tk.Canvas(middle, bg=DISCORD_BG, highlightthickness=0, borderwidth=0, yscrollcommand=bar.set)
        bar.configure(command=self.canvas.yview)
        bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inside = tk.Frame(self.canvas, bg=DISCORD_BG)
        self._in = self.canvas.create_window(0, 0, window=self.inside, anchor="nw")
        self.inside.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._in, width=e.width))
        win.bind("<MouseWheel>", self._wheel)
        self._face = self._avatar()
        self.show(0)

    # ------------------------------------------------------------ a card
    def show(self, card):
        self.card = max(0, min(card, len(self.messages) - 1))
        for child in self.inside.winfo_children():
            child.destroy()
        self._pictures = [self._face] if self._face is not None else []
        total = len(self.messages)
        self.which.configure(text=f"Card {self.card + 1} of {total}")
        self.back.state(["!disabled" if self.card else "disabled"])
        self.next.state(["!disabled" if self.card < total - 1 else "disabled"])
        if not self.messages:
            tk.Label(self.inside, text="There's nothing to post yet.", bg=DISCORD_BG, fg=MUTED, font=("Segoe UI", 10)).pack(pady=40)
            return
        body, files = self.messages[self.card]
        files = dict(files)
        row = tk.Frame(self.inside, bg=DISCORD_BG, padx=16, pady=14)
        row.pack(fill="x")
        face = tk.Label(row, bg=DISCORD_BG, image=self._face) if self._face is not None else \
            tk.Label(row, bg="#9b7fe0", width=4, height=2)
        face.pack(side="left", anchor="n")
        side = tk.Frame(row, bg=DISCORD_BG)
        side.pack(side="left", fill="x", expand=True, padx=(12, 0))
        head = tk.Frame(side, bg=DISCORD_BG)
        head.pack(fill="x")
        tk.Label(head, text=self.notes.saved.get("name") or "Patch notes", bg=DISCORD_BG, fg=NAME, font=("Segoe UI Semibold", 10)).pack(side="left")
        tk.Label(head, text="APP", bg=BADGE, fg="white", font=("Segoe UI Semibold", 7), padx=3).pack(side="left", padx=(5, 0))
        tk.Label(head, text=f"Today at {time.strftime('%H:%M')}", bg=DISCORD_BG, fg=MUTED, font=("Segoe UI", 8)).pack(side="left", padx=(6, 0))
        if body.get("content"):
            ping = re.match(r"(@everyone|@here|<@&(\d+)>)\s*", body["content"])
            intro = body["content"][ping.end():] if ping else body["content"]
            line = tk.Frame(side, bg=DISCORD_BG)
            line.pack(fill="x", pady=(2, 0))
            if ping:
                name = f"@role {ping[2]}" if ping[2] else ping[1]
                tk.Label(line, text=name, bg=MENTION_BG, fg=MENTION_FG, font=("Segoe UI", 10), padx=2).pack(side="left", anchor="n")
            if intro:                       # (the intro, after the ping)
                words = tk.Frame(line, bg=DISCORD_BG)
                words.pack(side="left", fill="x", expand=True, padx=(4, 0) if ping else 0)
                self._words(words, intro, DISCORD_BG)
        for embed in body["embeds"]:
            self._embed(side, embed, files)
        self.canvas.yview_moveto(0)

    def _embed(self, parent, embed, files):
        edge = tk.Frame(parent, bg=f"#{embed.get('color', 0x9B7FE0):06x}")
        edge.pack(fill="x", pady=(6, 0), padx=(0, 10))
        box = tk.Frame(edge, bg=EMBED_BG, padx=14, pady=10)
        box.pack(fill="x", padx=(4, 0))
        if embed.get("title"):
            tk.Label(box, text=embed["title"], bg=EMBED_BG, fg=NAME, font=("Segoe UI Semibold", 11), anchor="w", justify="left",
                     wraplength=WIDEST).pack(fill="x")
        if embed.get("description"):
            self._words(box, embed["description"])
        image = (embed.get("image") or {}).get("url", "")
        if image.startswith("attachment://") and image[13:] in files:
            picture = self._picture(files[image[13:]])
            if picture is not None:
                tk.Label(box, image=picture, bg=EMBED_BG).pack(anchor="w", pady=(8, 0))
        if embed.get("footer"):
            tk.Label(box, text=embed["footer"]["text"], bg=EMBED_BG, fg=MUTED, font=("Segoe UI", 8), anchor="w").pack(fill="x", pady=(8, 0))

    def _words(self, parent, text, bg=EMBED_BG):
        box = tk.Text(parent, bg=bg, fg=TEXT, font=("Segoe UI", 10), relief="flat", borderwidth=0, highlightthickness=0,
                      wrap="word", height=1, width=10, cursor="arrow", padx=0, pady=2, spacing1=1, spacing3=1)
        box.tag_configure("bold", font=("Segoe UI Semibold", 10), foreground=NAME)
        box.tag_configure("italic", font=("Segoe UI", 10, "italic"))
        box.tag_configure("bolditalic", font=("Segoe UI Semibold", 10, "italic"))
        for words, tags in pieces(text):
            box.insert("end", words, ("bolditalic",) if len(tags) == 2 else tags)
        box.configure(state="disabled")
        box.pack(fill="x", pady=(4, 0))

        def fit(event=None):
            try:
                lines = box.count("1.0", "end", "displaylines")
            except tk.TclError:
                return
            box.configure(height=max(1, (lines[0] if isinstance(lines, tuple) else lines or 1)))
        box.bind("<Configure>", fit)
        box.after(10, fit)

    # ------------------------------------------------------------ pictures
    def _picture(self, data):
        try:
            from PIL import Image, ImageTk
            with Image.open(io.BytesIO(data)) as image:
                image = image.convert("RGBA")
            if image.width > WIDEST:
                image = image.resize((WIDEST, round(image.height * WIDEST / image.width)), Image.LANCZOS)
            picture = ImageTk.PhotoImage(image, master=self.win)
        except Exception:
            return None
        self._pictures.append(picture)
        return picture

    def _avatar(self):
        path = self.notes.picture
        if not path:
            return None
        try:
            from PIL import Image, ImageDraw, ImageOps, ImageTk
            with Image.open(path) as image:
                image = ImageOps.fit(image.convert("RGBA"), (120, 120), Image.LANCZOS)
            mask = Image.new("L", image.size, 0)
            ImageDraw.Draw(mask).ellipse((0, 0, *image.size), fill=255)
            back = Image.new("RGBA", image.size, (0, 0, 0, 0))
            back.paste(image, mask=mask)
            return ImageTk.PhotoImage(back.resize((40, 40), Image.LANCZOS), master=self.win)
        except Exception:
            return None

    # ------------------------------------------------------------ the buttons
    def _wheel(self, event):
        self.canvas.yview_scroll(int(-event.delta / 120) * 2, "units")

    def _copy(self):
        self.to_clipboard(self.notes.plain(self.layout))
        self.told.configure(text="Copied")

    def to_clipboard(self, text):
        self.win.clipboard_clear()
        self.win.clipboard_append(text)

    def _posting(self):
        self.win.destroy()
        self._post()
