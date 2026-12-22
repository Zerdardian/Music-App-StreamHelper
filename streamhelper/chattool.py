"""The tool Chat, in the Tools panel or a window of its own, and the block Chat for the player's window (see chatlog.py)."""

import tkinter as tk
from tkinter import ttk

from .chatlog import readable
from .chatview import SIZES, ChatView
from .editor import Choice
from .textbox import entry

SHOW_AD = 5 * 60                # seconds before an ad that it's shown
SIDE, BOTH = 250, 720           # pixels: the width of the right side, and from what width there's room for it
SHOW = (("events", "Subs, follows, raids and Bits"), ("time", "Time"), ("tool_badges", "Badges"), ("bot", "Commands and what the bot says"),
        ("gone", "Deleted messages, crossed out"))
HINT = "Say something, or a command…"
LONGEST = 500


class ChatTool:
    def __init__(self, plugin, host):
        self.plugin, self.log, self.api, self.host = plugin, plugin.chat_log, plugin.api, host
        self.seen, self.reply, self._both = False, None, None
        c, win = self.api.colors(), host.frame
        self.win, self.colors = win, c
        ttk.Style(win).configure("Row.TButton", padding=(8, 1), width=0)
        self.side = ttk.Frame(win, width=SIDE)
        self.main = ttk.Frame(win)
        self.main.pack(side="left", fill="both", expand=True)
        self.status = ttk.Label(self.main, style="Muted.TLabel", wraplength=420, justify="left")

        # below the list
        self.low = low = ttk.Frame(self.main)
        low.pack(side="bottom", fill="x")
        self.strip = ttk.Frame(low)             # what's large on stream, while there's no right side
        ttk.Button(self.strip, text="Take it off", takefocus=0, command=lambda: self.log.show_one(None)).pack(side="right")
        self.strip_text = ttk.Label(self.strip)
        self.strip_text.pack(side="left", fill="x", expand=True)
        self.reply_row = ttk.Frame(low)
        self.reply_text = ttk.Label(self.reply_row, style="Muted.TLabel")
        self.reply_text.pack(side="left")
        cross = ttk.Label(self.reply_row, text="✕", style="Muted.TLabel", cursor="hand2", padding=(8, 0))
        cross.pack(side="left")
        cross.bind("<Button-1>", lambda e: self.reply_to(None))
        row = self.say_row = ttk.Frame(low)
        row.pack(fill="x", pady=(8, 0))
        ttk.Button(row, text="Send", style="Accent.TButton", takefocus=0, command=self.send).pack(side="right")
        ttk.Button(row, text="As announcement", takefocus=0, command=lambda: self.send(True)).pack(side="right", padx=8)
        self.more = ttk.Button(row, text="Show  ▾", takefocus=0, command=self._menu)
        self.box = entry(c, row, "", 20)
        self.box.pack(side="left", fill="x", expand=True, ipady=5)
        self.hint = tk.Label(self.box, text=HINT, bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 10), cursor="xterm")
        self.hint.bind("<Button-1>", lambda e: self.box.focus_set())
        for event in ("<KeyRelease>", "<FocusIn>", "<FocusOut>"):
            self.box.bind(event, lambda e: self._hint(), add="+")
        self.box.bind("<Return>", lambda e: self.send())
        self.told = ttk.Label(low, style="Muted.TLabel", wraplength=420, justify="left")

        # on top of the chat, only while something is read aloud
        self.reader = plugin.read_aloud
        self.reading = tk.Frame(self.main, bg=c["PANEL"], padx=12, pady=8)
        top = tk.Frame(self.reading, bg=c["PANEL"])
        top.pack(fill="x")
        ttk.Button(top, text="Stop all", takefocus=0, command=self.reader.stop_all).pack(side="right")
        ttk.Button(top, text="Skip", takefocus=0, command=self.reader.skip).pack(side="right", padx=(0, 6))
        self.read_now = tk.Label(top, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10), anchor="w", justify="left")
        self.read_now.pack(side="left", fill="x", expand=True)
        self.read_next = tk.Label(self.reading, bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9), anchor="w", justify="left")
        self.reader.shows.append(self)
        # an ad that's coming (see ads.py)
        self.ad_row = tk.Frame(self.main, bg=c["PANEL"], padx=12, pady=6)
        self.snooze = ttk.Button(self.ad_row, text="Snooze", takefocus=0, command=lambda: plugin.ads.snooze(self.tell))
        self.snooze.pack(side="right")
        self.ad_text = tk.Label(self.ad_row, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10), anchor="w")
        self.ad_text.pack(side="left", fill="x", expand=True)
        plugin.ads.shows.append(self)

        self.view = ChatView(plugin, self.main, lambda: self.api.colors()["BG"], self)
        self.view.frame.pack(fill="both", expand=True)
        self._sides()
        win.bind("<Configure>", lambda e: e.widget is win and self._fit())
        self._hint()
        self.one_changed()
        self.reading_changed()
        self._tick()

    # ------------------------------------------------------------ for the player (see add_tool)
    def shown(self):
        self.seen = True
        self.log.looked()
        self._fit()

    def hidden(self):
        self.seen = False

    def closed(self):
        self.seen = False
        if self in self.reader.shows:
            self.reader.shows.remove(self)
        if self in self.plugin.ads.shows:
            self.plugin.ads.shows.remove(self)
        self.view.close()

    def ads_changed(self):
        ads = self.plugin.ads
        left = ads.left()
        if left is None or left > SHOW_AD:
            if self.ad_row.winfo_ismapped():
                self.ad_row.pack_forget()
            return
        minutes, seconds = divmod(int(left), 60)
        length = f" · {ads.seconds} seconds" if ads.seconds else ""
        self.ad_text.configure(text=f"📺  An ad in {minutes}:{seconds:02d}{length}")
        self.snooze.configure(text=f"Snooze ({ads.snoozes} left)")
        self.snooze.state(["!disabled" if ads.snoozes else "disabled"])
        if not self.ad_row.winfo_ismapped():
            self.ad_row.pack(fill="x", pady=(0, 8), before=self.view.frame)

    def reading_changed(self):
        """What's read aloud is different."""
        reader, now = self.reader, self.reader.now
        if now is None and not reader.waiting:
            self.reading.pack_forget()
            return
        if now is None:
            self.read_now.configure(text="🔊  Soon: the next one")
        else:
            text = now["message"] if len(now["message"]) < 90 else now["message"][:88] + "…"
            self.read_now.configure(text=f"🔊  {now['user'] + ': ' if now['user'] else ''}{text}")
        if reader.waiting:
            lines = [f"{one['user'] or 'A test'}: {one['message'][:60]}" for one in reader.waiting[:3]]
            more = len(reader.waiting) - len(lines)
            self.read_next.configure(text=f"WAITING: {len(reader.waiting)}\n" + "\n".join(lines) + (f"\n… and {more} more" if more > 0 else ""))
            self.read_next.pack(fill="x", pady=(6, 0))
        else:
            self.read_next.pack_forget()
        self.read_now.configure(wraplength=max(200, self.main.winfo_width() - 200))
        if not self.reading.winfo_ismapped():
            self.reading.pack(fill="x", pady=(0, 8), before=self.view.frame)

    # ------------------------------------------------------------ the right side
    def _sides(self):
        side, log, win, c = self.side, self.log, self.win, self.colors
        side.pack_propagate(False)
        ttk.Label(side, text="SHOW", style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        self.ticks = {}
        for name, text in SHOW:
            var = self.ticks[name] = tk.BooleanVar(win, log.rule(name))
            ttk.Checkbutton(side, text=text, variable=var, takefocus=0, command=lambda name=name, var=var: log.change_rule(name, bool(var.get()))).pack(
                anchor="w", pady=(0, 4))
        ttk.Label(side, text="TEXT", style="Section.TLabel").pack(anchor="w", pady=(12, 6))
        row = ttk.Frame(side)
        row.pack(fill="x")
        ttk.Label(row, text="Size").pack(side="left")
        self.size = Choice(row, {key: text for key, (text, _) in SIZES.items()}, log.rule("tool_size"), 14, lambda: log.change_rule("tool_size", self.size.value))
        self.size.pack(side="right")
        ttk.Label(side, text="ON STREAM NOW", style="Section.TLabel").pack(anchor="w", pady=(18, 6))
        self.one = tk.Frame(side, bg=c["PANEL"], padx=12, pady=8)
        self.one.pack(fill="x")
        self.one_user = tk.Label(self.one, bg=c["PANEL"], font=("Segoe UI", 10, "bold"), anchor="w")
        self.one_text = tk.Label(self.one, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10), anchor="w", justify="left", wraplength=SIDE - 30)
        self.one_off = ttk.Button(self.one, text="Take it off", takefocus=0, command=lambda: log.show_one(None))
        self.about = ttk.Label(side, style="Muted.TLabel", wraplength=SIDE - 4, justify="left")
        self.about.pack(anchor="w", pady=(10, 0))
        ttk.Button(side, text="How it looks in OBS…", takefocus=0, command=self.plugin.open_chat_page).pack(anchor="w", pady=(10, 0))

    def _menu(self):
        """The same, while there's no room for the right side."""
        menu, sizes = tk.Menu(self.win, tearoff=False), tk.Menu(self.win, tearoff=False)
        for name, text in SHOW:
            menu.add_checkbutton(label=text, variable=self.ticks[name], command=lambda name=name: self.log.change_rule(name, bool(self.ticks[name].get())))
        self._size = tk.StringVar(self.win, self.log.rule("tool_size"))
        for key, (text, _) in SIZES.items():
            sizes.add_radiobutton(label=text, value=key, variable=self._size, command=lambda: self.log.change_rule("tool_size", self._size.get()))
        menu.add_cascade(label="Text size", menu=sizes)
        menu.add_separator()
        menu.add_command(label="How it looks in OBS…", command=self.plugin.open_chat_page)
        menu.tk_popup(self.more.winfo_rootx(), self.more.winfo_rooty() + self.more.winfo_height())

    def _fit(self):
        wide = self.win.winfo_width()
        both = wide >= BOTH
        if both != self._both and wide > 50:
            self._both = both
            if both:
                self.more.pack_forget()
                self.side.pack(side="right", fill="y", padx=(22, 0), before=self.main)
            else:
                self.side.pack_forget()
                self.more.pack(side="right", padx=(8, 0), before=self.box)
            self.one_changed()

    def one_changed(self):
        """What's large on stream is different."""
        row, c = self.log.one, self.colors
        for widget in (self.one_user, self.one_text, self.one_off, self.strip):
            widget.pack_forget()
        if row is None:
            self.one_text.configure(text="Nothing. Point at a message and press “On stream”.", fg=c["MUTED"], font=("Segoe UI", 9))
            self.one_text.pack(anchor="w")
            return
        self.one_user.configure(text=row["user"], fg=readable(row["color"], self.view.dark))
        self.one_text.configure(text=row["text"], fg=c["FG"], font=("Segoe UI", 10))
        for widget in (self.one_user, self.one_text):
            widget.pack(anchor="w")
        self.one_off.pack(anchor="w", pady=(6, 0))
        short = row["text"] if len(row["text"]) < 60 else row["text"][:58] + "…"
        self.strip_text.configure(text=f"On stream: {row['user']}: {short}")
        if not self._both:
            self.strip.pack(fill="x", pady=(8, 0), before=self.say_row)

    # ------------------------------------------------------------ the buttons of a message
    def does(self, row):
        """[(its text, what it does with that button)]"""
        if row["event"] or row["gone"] or row["ask"]:
            return []
        moderation, found = self.plugin.moderation, []
        person = moderation.people.get(row["user_id"]) or {"id": row["user_id"], "name": row["user"], "roles": row["roles"], "said": ()}
        if row["id"] and not row["from"]:
            if not row["ours"]:
                found.append(("Reply", lambda button: self.reply_to(row)))
            if row["user_id"] and not moderation.never(person):
                found.append(("Delete", lambda button: moderation.delete(person, row["id"], "you, in the chat", self._over)))
                found.append(("Timeout  ▾", lambda button: self.view.timeouts(button, lambda seconds: moderation.timeout(
                    person, seconds, "", "you, in the chat", self._over))))
        if self.log.rule("no_first") and row["first"] and not row["allowed"]:
            found.append(("Allow", lambda button: self.log.allow(row)))
        found.append(("Off stream", lambda button: self._large(None)) if self.log.one is row else ("On stream", lambda button: self._large(row)))
        return found

    def _large(self, row):
        self.log.show_one(row)
        self.view._hide_buttons()
        obs = self.log.obs
        self.tell("" if row is None else "Turn on the plugin OBS overlay to have it on stream." if obs is None else "" if obs.one_watched else
                  "It isn't seen in OBS now: add “One message, large” there as a source (its link is on the page Chat).")

    def _over(self, problem):
        self.tell(f"{problem}." if problem else "")

    def tell(self, text):
        if self.win.winfo_exists():
            self.told.configure(text=text)
            self.told.pack(anchor="w", pady=(4, 0)) if text else self.told.pack_forget()

    # ------------------------------------------------------------ saying something
    def _hint(self):
        try:
            here = self.win.focus_get() is self.box
        except KeyError:                        # (the list of a Combobox)
            here = False
        if self.box.get() or here:
            self.hint.place_forget()
        else:
            self.hint.place(x=4, rely=.5, anchor="w")

    def reply_to(self, row):
        self.reply = row
        if row is None:
            self.reply_row.pack_forget()
            return
        self.reply_text.configure(text=f"A reply to {row['user']}: {row['text'][:60]}")
        self.reply_row.pack(fill="x", pady=(8, 0), before=self.say_row)
        self.box.focus_set()

    def send(self, announce=False):
        text, twitch = " ".join(self.box.get().split())[:LONGEST], self.plugin.twitch
        if not text:
            return
        if twitch is None or not hasattr(twitch, "type") or not twitch.type(text, self.reply["id"] if self.reply else "", announce):
            self.tell("It isn't sent: the plugin Twitch isn't connected.")
            return
        self.box.delete(0, "end")
        self.reply_to(None)
        self._hint()
        self.tell("")
        self.view.to_newest()

    # ------------------------------------------------------------ every second
    def _tick(self):
        if not self.win.winfo_exists():
            return
        text = "" if self.plugin.connected else "The plugin Twitch isn't connected, so there's no chat now."
        if bool(text) != bool(self.status.winfo_manager()):
            self.status.configure(text=text)
            self.status.pack(anchor="w", pady=(0, 8), before=self.low) if text else self.status.pack_forget()
        for name, var in self.ticks.items():
            if var.get() != self.log.rule(name):
                var.set(self.log.rule(name))
        obs = self.log.obs
        why = "" if obs is None else self.log.why_hidden() or ("" if obs.watched else "its source isn't in the scene that's on")
        self.about.configure(text="" if obs is None else f"The chat isn't on stream now: {why}." if why else "The chat is on stream now.")
        self.win.after(1000, self._tick)


class ChatBlock:
    """In the player's window: only the messages. Clicking a name shows that viewer in the tool Moderator."""

    def __init__(self, plugin, block):
        self.view = ChatView(plugin, block.frame, lambda: block.bg)
        self.view.frame.pack(fill="both", expand=True)
