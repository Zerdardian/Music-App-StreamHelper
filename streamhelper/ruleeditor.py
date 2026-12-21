"""The window of one rule for chat (see moderation.py): what happens, what it looks at, what it says in chat, and what else happens."""

import tkinter as tk
from tkinter import ttk

from .actions import WAYS, Run
from .editor import LEFT, MENU, Choice, Editor
from .moderation import DOES, RULES, SECONDS, WORDS, long, site
from .textbox import TextBox, entry
from .words import fill

SAY = {way: text for way, text in WAYS.items() if way != "reply"} | {"none": "Say nothing"}         # (what it's about can be gone already)
MOST_LINES = 200
ABOUT = {"words": ("THESE WORDS AND SENTENCES", "One on each line. Capitals, punctuation and accents in between don't matter, and it only finds whole words."),
         "bots": ("WHAT THEY SAY", "One on each line. Only in the first message of somebody, never of a sub or a VIP: a viewer can make a joke about it."),
         "links": ("NOT FOR THESE SITES", "One on each line. A link in a song request is fine too.")}


class SaysCard:
    """What it says the first time, or again."""

    def __init__(self, editor, number, title, texts, way, standard, seconds):
        self.editor, self.standard, self.seconds = editor, standard, seconds
        c = editor.colors
        self.frame = tk.Frame(editor.inside, bg=c["PANEL"])
        tk.Frame(self.frame, bg="#ff6b6b", width=3).pack(side="left", fill="y")
        page = tk.Frame(self.frame, bg=c["PANEL"])
        page.pack(side="left", fill="both", expand=True, padx=12, pady=(7, 10))
        head = tk.Frame(page, bg=c["PANEL"])
        head.pack(fill="x")
        tk.Label(head, text=number, bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 10)).pack(side="left")
        tk.Label(head, text=title, bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10, "bold")).pack(side="left", padx=8)
        self.many = tk.Label(head, bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9))
        self.many.pack(side="right")
        self.text = TextBox(c, page, texts, max(2, min(5, len(texts))))
        self.text.box.pack(fill="x", pady=(7, 0))
        self.text.box.bind("<KeyRelease>", lambda e: self._count(), add="+")
        editor.plugin.api.field_menu(self.text.box, WORDS)
        row = tk.Frame(page, bg=c["PANEL"])
        row.pack(fill="x", pady=(7, 0))
        self.way = Choice(row, SAY, way, 19, self._count)
        self.way.pack(side="left")
        self.back = ttk.Button(row, text="Standard text", takefocus=0, command=self._standard)
        self.back.pack(side="right")
        self.test = ttk.Button(row, text="Send a test", takefocus=0, command=self._test)
        self.test.pack(side="right", padx=6)
        self._count()

    def _count(self):
        n = len(self.text.get())
        self.many.configure(text=f"{n} texts, one of them" if n > 1 else "1 text" if n else "no text")
        self.test.state(["!disabled" if n and self.way.value != "none" and self.editor.plugin.connected else "disabled"])

    def _standard(self):
        self.text.set("\n".join(self.standard))
        self._count()

    def _test(self):
        """Say an example in the real chat."""
        plugin, texts = self.editor.plugin, self.text.get()
        name = plugin.streamer
        text = fill(plugin.pick("rule:test", texts), plugin.moderation.values(self.editor.item["name"], name, self.seconds(), 1))
        said = plugin.twitch.say(text, name, self.way.value) if plugin.connected else ""
        self.editor.told.configure(text=f"Sent:  {said}" if said else "It wasn't sent.")


class RuleEditor(Editor):
    WHAT, START, HAPPENS, REPLY, NUMBER, BEGIN, HIGH = "rule", "WHAT HAPPENS", "WHAT IT SAYS IN CHAT", False, 3, (), 760

    def __init__(self, plugin, over, key):
        self.key, self.now_ = key, plugin.moderation.rule(key)
        super().__init__(plugin, over, plugin.moderation.item(key))

    @property
    def words(self):
        known = dict(WORDS)
        return [*WORDS, *((name, about) for name, about in super().words if name not in known)]

    # ------------------------------------------------------------ the left side
    def _starts(self, page):
        now, self.does, self.fors = self.now_, {}, {}
        self.on = tk.BooleanVar(self.win, now["on"])
        self.name = ttk.Checkbutton(page, text="This rule is on", variable=self.on, takefocus=0)
        self.name.pack(anchor="w", pady=(0, 9))
        can = {**DOES, **({"ban": "Ban"} if self.key == "bots" else {})}
        for which, text in (("first", "The first time"), ("again", "Again in this stream")):
            self.does[which] = Choice(self._row(page, text), can, now[which], 22, self._show_for)
            self.does[which].pack(side="right")
            row = self._row(page, "For")
            self.fors[which] = row, Choice(row, SECONDS, now[which + "_for"], 22, unknown=long)
            self.fors[which][1].pack(side="right")
        self._show_for()

    def _show_for(self):
        for which, (row, _) in self.fors.items():
            if self.does[which].value != "timeout":
                row.pack_forget()
            elif not row.winfo_manager():
                row.pack(fill="x", pady=(0, 7), after=self.does[which].master)

    def _number(self, page, text, value, after):
        row = self._row(page, text)
        ttk.Label(row, text=after, style="Muted.TLabel").pack(side="right", padx=(8, 0))
        box = entry(self.colors, row, str(value), 6)
        box.pack(side="right", ipady=3)
        return box

    def _more(self, left):
        key, now, self.lines, self.numbers = self.key, self.now_, None, {}
        if key in ABOUT:
            title, about = ABOUT[key]
            self._head(left, title)
            them = now["sites" if key == "links" else "words"]
            self.lines = TextBox(self.colors, left, [], 6 if key == "links" else 11)
            self.lines.set("\n".join(them))
            self.lines.box.pack(fill="x")
            self._about(left, about)
        else:
            self._head(left, "WHEN")
            if key == "repeat":
                self.numbers = {"times": (self._number(left, "The same message", now["times"], "times"), 2, 30),
                                "within": (self._number(left, "Within", now["within"], "seconds"), 5, 600)}
                self._about(left, "By the same viewer. Commands don't count.")
            elif key == "caps":
                self.numbers = {"percent": (self._number(left, "More than", now["percent"], "% capitals"), 10, 99),
                                "letters": (self._number(left, "In at least", now["letters"], "letters"), 3, 400)}
                self._about(left, "The names of emotes don't count.")
            else:
                self.numbers = {"most": (self._number(left, "More than", now["most"], "emotes"), 1, 200)}
                self._about(left, "The emotes of Twitch. Those of BetterTTV, FrankerFaceZ and 7TV are ordinary words for Twitch.")
        if key == "links":
            command = self.plugin.ours.name("permit")
            self._head(left, command.upper())
            self._about(left, f"You and your mods type {command} Ann, and Ann can post one link in the next minute. It's a standard command: its name, other names "
                              "and texts are on the page Commands, under Mods.", 0)

    def _about(self, page, text, top=5):
        ttk.Label(page, style="Muted.TLabel", text=text, wraplength=LEFT - 10, justify="left").pack(anchor="w", pady=(top, 0))

    # ------------------------------------------------------------ the right side
    def _first(self):
        now, standard = self.now_, RULES[self.key]
        seconds = lambda which: lambda: self.fors[which][1].value if self.does[which].value == "timeout" else 0
        self.says = SaysCard(self, "1", "The first time", now["texts"], now["way"], standard["texts"], seconds("first"))
        self.again = SaysCard(self, "2", "Again in this stream", now["texts2"], now["way2"], standard["texts2"], seconds("again"))
        for card in (self.says, self.again):
            card.frame.pack(fill="x", pady=(0, 6))
        about = tk.Frame(self.inside, bg=self.colors["BG"])
        about.pack(fill="x", pady=(0, 6))
        self._about(about, "Type { for the words: {user} {rule} {minutes} {times} {permit}. “Say nothing” does it in silence. With “warn”, the viewer also gets "
                           "Twitch's own warning, which they have to accept before they can chat again.", 0)
        about.winfo_children()[-1].configure(wraplength=500)
        self._head(about, "THEN ALSO, IF YOU LIKE")

    def _left_button(self, buttons):
        ttk.Button(buttons, text="Back to standard…", command=self._reset).pack(side="left")

    def _reset(self):
        from tkinter import messagebox
        if messagebox.askyesno("Back to standard", f"Make “{self.item['name']}” as it was at first: what happens, what it looks at and its texts, and nothing "
                               "added to it?", parent=self.win):
            self.close()
            self.plugin.moderation.change_rule(self.key, **RULES[self.key])

    # ------------------------------------------------------------ done
    def now(self):
        now = {"on": bool(self.on.get()), "texts": self.says.text.get(), "way": self.says.way.value, "texts2": self.again.text.get(),
               "way2": self.again.way.value, "do": [card.get() for card in self.cards]}
        for which, box in self.does.items():
            now.update({which: box.value, which + "_for": self.fors[which][1].value})
        for name, (box, least, most) in self.numbers.items():
            digits = "".join(c for c in box.get() if c in "0123456789")[:5]
            now[name] = max(least, min(most, int(digits))) if digits else self.now_[name]
        if self.lines is not None:
            them = [" ".join(line.split())[:100] for line in self.lines.box.get("1.0", "end-1c").splitlines()]
            them = [site(one) if self.key == "links" else one for one in them if one]
            now["sites" if self.key == "links" else "words"] = list(dict.fromkeys(filter(None, them)))[:MOST_LINES]
        return now

    def _problem(self, now):
        if self.key == "links":
            wrong = next((line.strip() for line in self.lines.box.get("1.0", "end-1c").splitlines() if line.strip() and not site(line)), "")
            if wrong:
                return f"“{wrong}” isn't a site, such as youtube.com."
        return next(filter(None, (card.problem() for card in self.cards)), "")

    def try_it(self):
        """What was added, for real, but nobody is touched."""
        self.wrong.configure(text="")
        told, now, name = [], self.now(), self.plugin.streamer

        def say(text):
            told.append(text)
            if self.win.winfo_exists():
                self.told.configure(text="\n".join(told[-4:]))
        self.told.configure(text="")
        if now["do"]:
            Run(self.plugin, {**self.item, "do": now["do"]}, name, "", test=True, told=say, values=self.plugin.moderation.values(self.item["name"], name, 0, 1)).start()
        if not told:
            say("Done: only what you added." if now["do"] else "Nothing is added yet. “Send a test” says one of its texts.")

    def save(self):
        now = self.now()
        problem = self._problem(now)
        if problem:
            self.wrong.configure(text=problem)
            return
        self.close()
        self.plugin.moderation.change_rule(self.key, **now)
