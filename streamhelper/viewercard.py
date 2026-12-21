"""One viewer, in the tool Moderator (modtool.py), instead of the rest of it: who they are, a note of the user, what they said in this stream, what the player
counted (viewers.py), and the buttons to moderate them."""

import re
import time
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk

from .chatlog import readable
from .streamcommands import day, plural

FEW, PICTURE, KEEP = 5, 64, 700             # messages at first, pixels, and ms after the last key before the note is kept
BOTH = 640                      # pixels: from what width the two halves are next to each other
LOGIN = re.compile(r"\w{1,25}")


class ViewerCard:
    def __init__(self, tool, frame):
        self.tool, self.plugin, self.frame, self.colors = tool, tool.plugin, frame, tool.colors
        self.key = None                 # (name, id) of the viewer that's drawn
        self.note = self._soon = None
        self._typed = None              # the note, while it isn't kept yet
        self._all, self._now, self._both = False, {}, None

    @property
    def uid(self):
        viewer = self.tool.viewer
        return viewer["id"] or self.tool.about(viewer["name"]).get("id", "")

    def _text(self, parent, text, color="FG", size=10, bold=False):
        return self.tool._text(parent, text, self.colors[color], size, bold)

    @staticmethod
    def _wraps(label):
        label.configure(justify="left")
        label.bind("<Configure>", lambda e: e.widget.configure(wraplength=max(80, e.width - 4)))
        return label

    def _changed(self, part, now):
        if part in self._now and self._now[part] == now:
            return False
        self._now[part] = now
        return True

    # ------------------------------------------------------------ made once for each viewer
    def _make(self):
        tool, c, page = self.tool, self.colors, self.frame
        for child in page.winfo_children():
            child.destroy()
        self._now, self._all, self._both, self._typed = {}, False, None, None
        self.held = self._text(page, "", "ACCENT", 9)
        self.held.configure(cursor="hand2")
        self.held.bind("<Button-1>", lambda e: tool.close_viewer())
        head = self.head = tk.Frame(page, bg=c["BG"])
        head.pack(fill="x")
        buttons = self.buttons = tk.Frame(head, bg=c["BG"])
        for text, does, pad in (("Shoutout", lambda: tool.shoutout(tool.viewer["name"]), 0), ("Open on Twitch", self._open, 8), ("Close  ✕", tool.close_viewer, 0)):
            tool._button(buttons, text, does, pad=pad)
        self.picture = tk.Label(head, bg=c["BG"], borderwidth=0)
        self.who = tk.Frame(head, bg=c["BG"])
        columns = self.columns = tk.Frame(page, bg=c["BG"])
        columns.pack(fill="x")
        left, right = self.left, self.right = tk.Frame(columns, bg=c["BG"]), tk.Frame(columns, bg=c["BG"])

        tool._title(left, "MY NOTE", 12)
        box = self.note = tk.Text(left, height=3, width=10, wrap="word", bg=c["PANEL"], fg=c["FG"], insertbackground=c["FG"], relief="flat", font=("Segoe UI", 10), padx=10,
                                  pady=7, undo=True, highlightthickness=1, highlightbackground=c["TRACK_BG"], highlightcolor=c["ACCENT"])
        box.pack(fill="x")
        self._fill_note()
        box.bind("<<Modified>>", self._modified)
        box.bind("<FocusOut>", lambda e: self.keep())
        self._wraps(self._text(left, "Only for you. It's kept on your computer, and shows as ✎ behind their name in the chat.", "MUTED", 9)).pack(fill="x", pady=(5, 0))
        self.said_title = tool._title(left, "SAID IN THIS STREAM")
        self.said = tk.Frame(left, bg=c["PANEL"], padx=12, pady=7)
        self.said.pack(fill="x")
        self.more = self._text(left, "", "ACCENT", 9)
        self.more.configure(cursor="hand2")
        self.more.bind("<Button-1>", lambda e: (setattr(self, "_all", not self._all), tool._draw()))

        tool._title(right, "ABOUT THEM", 12)
        self.facts = tk.Frame(right, bg=c["BG"])
        self.facts.pack(fill="x")
        tool._title(right, "MODERATE")
        self.moderate = tk.Frame(right, bg=c["BG"])
        self.moderate.pack(fill="x")
        self.told = self._wraps(self._text(right, "", "MUTED", 9))
        self.told.pack(fill="x", pady=(6, 0))
        tool._title(right, "WHAT THE PLAYER COUNTS", 8)
        self._wraps(self._text(right, "It starts now: Twitch doesn't tell what was before. It stays on your computer.", "MUTED", 9)).pack(fill="x")
        self.counts = tk.BooleanVar(tool.win, self.plugin.viewers.counts)
        ttk.Checkbutton(right, text="Count this for all viewers", variable=self.counts, takefocus=0,
                        command=lambda: self.plugin.viewers.turn(bool(self.counts.get()))).pack(anchor="w", pady=(6, 6))
        self.empty = ttk.Button(right, text="Empty it for this viewer…", takefocus=0, command=self._empty)
        self.empty.pack(anchor="w")

    # ------------------------------------------------------------ the note
    def _fill_note(self):
        self.note.delete("1.0", "end")
        self.note.insert("1.0", self.plugin.viewers.note(self.uid))
        self.note.edit_reset()
        self.note.edit_modified(False)

    def _modified(self, event):
        if self.note.edit_modified():
            self.note.edit_modified(False)
            self._typed = self.note.get("1.0", "end-1c")
            if self._soon is not None:
                self.tool.win.after_cancel(self._soon)
            self._soon = self.tool.win.after(KEEP, self.keep)

    def keep(self):
        """Keep the note. (Also just before another viewer is shown, or when the tool closes.)"""
        if self._soon is not None:
            self.tool.win.after_cancel(self._soon)
            self._soon = None
        if self._typed is not None and self.key is not None:
            name, uid = self.key
            uid = uid or self.tool.about(name).get("id", "")
            if uid:                             # (otherwise once Twitch told who they are)
                text, self._typed = self._typed, None
                self.plugin.viewers.change_note(uid, name, text)

    # ------------------------------------------------------------ the buttons
    def _open(self):
        login = self.tool.viewer["login"]
        if LOGIN.fullmatch(login):
            webbrowser.open(f"https://www.twitch.tv/{login}")

    def _empty(self):
        name = self.tool.viewer["name"]
        if messagebox.askyesno("Empty", f"Forget what the player counted about {name}? Your note stays.", parent=self.tool.win):
            self.plugin.viewers.empty(self.uid)
            self.tool._draw()

    # ------------------------------------------------------------ now
    def draw(self):
        """Returns True if something is different."""
        tool, viewer = self.tool, self.tool.viewer
        new = self.key is None or viewer["name"].casefold() != self.key[0].casefold()
        if new:
            self.key = viewer["name"], self.uid
            self._make()
        self.key = viewer["name"], self.uid
        parts = [self._draw_head(viewer), self._draw_said(viewer), self._draw_facts(), self._draw_buttons(viewer)]
        n = len(self.plugin.moderation.held)
        if self._changed("held", n):
            self.held.configure(text=f"AutoMod holds {plural(n, 'message')}: look at {'it' if n == 1 else 'them'}")
            if n:
                self.held.pack(anchor="w", pady=(0, 8), before=self.head)
            else:
                self.held.pack_forget()
            parts.append(True)
        if self._changed("uid", self.uid) and not new:          # (Twitch told who they are)
            if self._typed is None:
                self._fill_note()
            else:
                self.keep()
        if self.counts.get() != self.plugin.viewers.counts:
            self.counts.set(self.plugin.viewers.counts)
        if tool.told.cget("text") != self.told.cget("text"):
            self.told.configure(text=tool.told.cget("text"))
            parts.append(True)
        return new or any(parts)

    def fit(self, wide):
        """Next to each other, or not."""
        both = wide >= BOTH
        if self.key is None or both == self._both:
            return
        self._both = both
        for widget in (self.buttons, self.picture, self.who):
            widget.pack_forget()
        self.buttons.pack(**({"side": "right"} if both else {"side": "bottom", "anchor": "w", "pady": (8, 0)}))
        self.picture.pack(side="left", padx=(0, 14))
        self.who.pack(side="left", fill="x", expand=True)
        for n in (0, 1):
            self.columns.columnconfigure(n, weight=1 if both or not n else 0, uniform="half" if both else "")
        self.left.grid(row=0, column=0, sticky="new", padx=(0, 28) if both else 0)
        self.right.grid(row=0 if both else 1, column=1 if both else 0, sticky="new", padx=0)

    def _draw_head(self, viewer):
        log, pictures = self.plugin.chat_log, self.plugin.pictures
        about, look, kept = self.tool.about(viewer["name"]), log._people.get(viewer["name"].casefold(), {}), self.plugin.viewers.get(self.uid)
        badges = [pictures.get(link, 20, self.tool.refresh) for link in (log.badge(look, one) for one in look.get("badges", ())) if link]
        link = about.get("picture", "")
        photo = pictures.get(link, PICTURE, self.tool.refresh, round=True) if link.startswith("https://") else None
        months, streams, roles = look.get("months", 0), kept.get("streams", 0), viewer["roles"]
        parts = ["your channel" if "broadcaster" in roles else "moderator" if "moderator" in roles else "VIP" if "vip" in roles else "",
                 f"sub for {plural(months, 'month')}" if months else "sub" if "subscriber" in roles else "",
                 f"here in {plural(streams, 'stream')} of yours" if streams else "", "isn't on Twitch" if about.get("nobody") else ""]
        text, color = " · ".join(filter(None, parts)), look.get("color", "")
        if not self._changed("head", (viewer["name"], color, text, [str(one) for one in badges], str(photo))):
            return False
        for child in self.who.winfo_children():
            child.destroy()
        bg = self.colors["BG"]
        row = tk.Frame(self.who, bg=bg)
        row.pack(anchor="w")
        for one in badges:
            if one is not None:
                label = tk.Label(row, image=one, bg=bg, borderwidth=0)
                label.photo = one
                label.pack(side="left", padx=(0, 6))
        name = self._text(row, viewer["name"], size=14, bold=True)
        if color:
            name.configure(fg=readable(color, sum(int(bg[n:n + 2], 16) for n in (1, 3, 5)) < 384))
        name.pack(side="left")
        if text:
            self._text(self.who, text, "MUTED", 9).pack(anchor="w")
        self.picture.configure(image=photo or "")
        self.picture.photo = photo
        return True

    def _draw_said(self, viewer):
        them, count = list(viewer["said"]), viewer["count"]
        shown = them if self._all else them[-FEW:]
        if not self._changed("said", (count, self._all, [(one["at"], one["gone"]) for one in shown])):
            return False
        self.said_title.configure(text="SAID IN THIS STREAM" + (f": {count}" if count else ""))
        for child in self.said.winfo_children():
            child.destroy()
        if not shown:
            self._text(self.said, "Nothing yet.", "MUTED", 9).pack(anchor="w")
        for one in shown:
            row = tk.Frame(self.said, bg=self.colors["PANEL"])
            row.pack(fill="x")
            self._text(row, time.strftime("%H:%M", time.localtime(one["at"])), "MUTED", 9).pack(side="left", anchor="n", padx=(0, 10))
            text = self._wraps(self._text(row, one["text"], "MUTED" if one["gone"] else "FG"))
            if one["gone"]:
                text.configure(font=("Segoe UI", 10, "overstrike"))
            text.pack(side="left", fill="x", expand=True)
        self.more.configure(text="Show less  ▴" if self._all else f"Show all {len(them)}  ▾" if len(them) >= count else f"Show the last {len(them)}  ▾")
        if len(them) > FEW:
            self.more.pack(anchor="w", pady=(5, 0))
        else:
            self.more.pack_forget()
        return True

    def _draw_facts(self):
        about, viewers = self.tool.about(self.tool.viewer["name"]), self.plugin.viewers
        kept, unknown = viewers.get(self.uid), "Twitch didn't tell" if about else "…"
        songs, mostly, none = kept.get("songs", 0), viewers.mostly(kept), "None" if viewers.counts else "Not counted"

        def many(*them):
            return ", ".join(f"{kept[key]} Bits" if key == "bits" else plural(kept[key], word) for key, word in them if kept.get(key)) or none
        follows = "That's you" if about.get("own") else unknown if "followed" not in about or about.get("unsure") else \
            day(about["followed"]) if about["followed"] is not None else "They don't follow you"
        rows = [("Follows you since", follows), ("Account made", day(about["made"]) if about.get("made") else unknown),
                ("First seen by the player", day(kept["first"]) if kept.get("first") else "Not yet" if viewers.counts else none),
                ("Songs requested", f"{songs}, mostly {mostly}" if mostly else str(songs) if songs else none),
                ("Bits and gifts", many(("bits", "Bits"), ("gifts", "gift sub"))),
                ("Timeouts and warnings", many(("timeouts", "timeout"), ("warnings", "warning")))]
        self.empty.state(["!disabled" if set(kept) - {"name", "last", "note"} else "disabled"])
        if not self._changed("facts", rows):
            return False
        for child in self.facts.winfo_children():
            child.destroy()
        self.facts.columnconfigure(1, weight=1)
        for n, (name, value) in enumerate(rows):
            self._text(self.facts, name, "MUTED").grid(row=n * 2, column=0, sticky="nw", padx=(0, 18), pady=4)
            self._wraps(self._text(self.facts, value)).grid(row=n * 2, column=1, sticky="new", pady=4)
            tk.Frame(self.facts, bg=self.colors["TRACK_BG"], height=1).grid(row=n * 2 + 1, column=0, columnspan=2, sticky="ew")
        return True

    def _draw_buttons(self, viewer):
        tool, free = self.tool, not self.plugin.moderation.never(viewer)
        drawn = self._changed("free", free)
        if drawn:
            for child in self.moderate.winfo_children():
                child.destroy()
            if not free:
                self._text(self.moderate, "You and your mods can't be moderated here.", "MUTED", 9).pack(anchor="w")
                return True
            above, below = tk.Frame(self.moderate, bg=self.colors["BG"]), tk.Frame(self.moderate, bg=self.colors["BG"])
            above.pack(fill="x")
            below.pack(fill="x", pady=(6, 0))
            self.delete = tool._button(above, "Delete last", tool._delete)
            tool._button(above, "Warn…", tool._warn)
            tool.timeout = tool._button(above, "Timeout ▾", tool._timeouts, pad=0)
            tool._button(below, "Ban…", tool._ban)
            tool._button(below, "Allow a link", tool._permit, pad=0)
        if free:
            self.delete.state(["!disabled" if tool._last_said() else "disabled"])
        return drawn
