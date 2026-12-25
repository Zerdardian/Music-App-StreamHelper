"""The window to change a reward: on the left what it is on Twitch, on the right the list of what happens. For those of other plugins,
what they do comes first; a Power-up that was made on Twitch can only get things that happen here."""

import tkinter as tk
from tkinter import messagebox, ttk

from .actions import Run, every, new_item
from .editor import LEFT, WAITS, Choice, Editor, StandardEditor
from .editor import MENU as ACTIONS
from .rewards import LEAST_BITS, LONGEST_ABOUT, LONGEST_NAME, MOST_BITS, MOST_POINTS
from .rising import BACK, about as prices
from .textbox import TextBox, entry
from .textcard import COLOR, TextCard
from .words import ALWAYS, REWARD, SOUND, VIEWER

COOLDOWNS = {**WAITS, 600: "10 minutes", 1800: "30 minutes", 7200: "2 hours"}
COOLDOWNS = {seconds: COOLDOWNS[seconds] for seconds in sorted(COOLDOWNS)}
TIMES = {0: "No limit", 1: "Once", **{n: f"{n} times" for n in (2, 3, 5, 10, 25, 50)}}
KIND = {False: "★ points", True: "◆ Bits"}
ABOUT = {"user": "who used it", "text": "what they typed with it", "target": "the name they typed, or who used it", "count": "how often it was used"}


class PlaysCard:
    """What Sound effects plays for it."""

    def __init__(self, editor, one):
        c, player = editor.colors, editor.plugin.rewards_list.player
        self.frame = tk.Frame(editor.inside, bg=c["PANEL"])
        tk.Frame(self.frame, bg=COLOR["soundeffects"], width=3).pack(side="left", fill="y")
        page = tk.Frame(self.frame, bg=c["PANEL"])
        page.pack(side="left", fill="both", expand=True, padx=12, pady=(7, 10))
        head = tk.Frame(page, bg=c["PANEL"])
        head.pack(fill="x")
        tk.Label(head, text="1", bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 10)).pack(side="left")
        tk.Label(head, text=one["title"], bg=c["PANEL"], fg=c["FG"], font=("Segoe UI", 10, "bold")).pack(side="left", padx=8)
        linked = one["owner"] == "linked"
        choices = {**({"": "No sound"} if linked else {}), **(player.plays() if player is not None else {})}
        self.box = Choice(page, choices, one["plays"], 44, unknown=lambda plays: "A sound that's gone")
        self.box.pack(anchor="w", pady=(7, 0))
        text = "With the texts and the alert of Sound effects." if player is not None else "Turn on the plugin Sound effects to choose a sound."
        tk.Label(page, text=text, bg=c["PANEL"], fg=c["MUTED"], font=("Segoe UI", 9)).pack(anchor="w", pady=(4, 0))


class RewardEditor(Editor):
    WHAT, LIST, START, REPLY, HIGH = "reward", "rewards", "ON TWITCH", False, 760

    def __init__(self, plugin, over, one, fresh=False):
        """fresh: one of Sound effects that was just made: it's taken away again if it isn't saved."""
        self.rewards, self.owner, self.fresh = plugin.rewards_list, one.get("owner", ""), fresh
        self.texts = self.plays = None
        if self.owner:
            self.BEGIN, self.NUMBER = (), 3 if self._says_texts() else 2
            self.MENU = tuple(kinds for kinds in ACTIONS if "count" not in kinds) + (("wait",),)
        super().__init__(plugin, over, one)

    @property
    def words(self):
        known = [(name, ABOUT.get(name, about)) for name, about in (*VIEWER, *REWARD, *(SOUND if self.owner == "soundeffects" else ()), *ALWAYS, *self.more_words)]
        return [(name, "the song it's about" if name == "song" and self.owner == "twitch" else about) for name, about in known]

    # ------------------------------------------------------------ the left side
    def _starts(self, page):
        one = self.item
        self._picture(page)
        self.name = self._field(page, "Name", one["name"])
        row = self._row(page, "Price")
        self.kind = None
        if not self.owner:
            self.kind = Choice(row, KIND, one["bits"], 12, self._other_kind)
            self.kind.pack(side="right")
        else:
            ttk.Label(row, text=KIND[one["bits"]], width=13).pack(side="right")
        self.price = entry(self.colors, row, str(self.rewards.rising.normal(one)), 9)
        self.price.pack(side="right", padx=8, ipady=3)
        self.cooldown = self.most = self.who = self.about = self.rises = None
        if self.owner == "linked":
            for box in (self.name, self.price):
                box.configure(state="disabled")
            ttk.Label(page, style="Muted.TLabel", wraplength=LEFT - 10, justify="left", text="You made this one on Twitch, so you change its name, price "
                      "and cooldown there, and the player can't pause it.").pack(anchor="w", pady=(4, 0))
            return
        if self.kind is not None or not one["bits"]:
            self._rising(page)
        self.cooldown = Choice(self._row(page, "Cooldown"), COOLDOWNS, one["cooldown"], 23, unknown=lambda n: f"{n} seconds")
        self.most = Choice(self._row(page, "Per stream"), TIMES, one["most"], 23, unknown=lambda n: f"{n} times")
        for box in (self.cooldown, self.most):
            box.pack(side="right")
        if "whos" in one:
            self.who = Choice(self._row(page, "Who can use it"), one["whos"], one["who"], 23)
            self.who.pack(side="right")
        if not self.owner or "prompt" in one:
            self.about_label = ttk.Label(page, text="Description")
            self.about_label.pack(anchor="w", pady=(2, 4))
            self.about = TextBox(self.colors, page, [one["prompt"] if self.owner else one["about"]], 3)
            self.about.box.pack(fill="x", pady=(0, 6))
            self.about.box.bind("<Return>", lambda e: "break")
        if not self.owner:
            self.asks = tk.BooleanVar(self.win, one["asks"])
            ttk.Checkbutton(page, text="Viewers type something with it", variable=self.asks, takefocus=0, command=self._other_kind).pack(anchor="w")
            self._other_kind()

    def _picture(self, page):
        """Its picture on Twitch, which only Twitch can change (see rewardpics.py)."""
        c, pictures = self.colors, self.plugin.reward_pictures
        row = tk.Frame(page, bg=c["BG"])
        row.pack(fill="x", pady=(0, 8))
        self.icon = tk.Label(row, bg=c["TRACK_BG"], width=7, height=3)
        self.icon.pack(side="left")
        words = tk.Frame(row, bg=c["BG"])
        words.pack(side="left", fill="x", expand=True, padx=(10, 0))
        self.icon_text = tk.Label(words, bg=c["BG"], fg=c["FG"], font=("Segoe UI", 10), anchor="w")
        self.icon_text.pack(fill="x")
        self.icon_color = tk.Label(words, bg=c["BG"], fg=c["MUTED"], font=("Segoe UI", 9), anchor="w")
        self.icon_color.pack(fill="x")
        buttons = tk.Frame(words, bg=c["BG"])
        buttons.pack(fill="x", pady=(4, 0))
        self.icon_buttons = []
        if not (self.item.get("bits") or self.owner == "linked"):
            self.icon_buttons = [ttk.Button(buttons, text="Change on Twitch…  ↗", takefocus=0, command=pictures.change_on_twitch),
                                 ttk.Button(buttons, text="↻  Look again", takefocus=0, command=self._look_again)]
            for button in self.icon_buttons:
                button.pack(side="left", padx=(0, 6))
        self._show_picture()

    def _show_picture(self):
        if not self.win.winfo_exists():
            return
        one, pictures = self.item, self.plugin.reward_pictures
        image, color, tip = pictures.icon(one, self.win, small=False, done=self._show_picture)
        self._icon_image = image                # (Tk forgets a picture nobody holds)
        if image is not None:
            self.icon.configure(image=image, width=56, height=56, bg=color or self.colors["TRACK_BG"])
        else:
            self.icon.configure(image="", width=7, height=3, bg=color or self.colors["TRACK_BG"])
        about = pictures.about(one)
        self.icon_text.configure(text=tip if about or one.get("bits") or self.owner == "linked" else
                                 "Twitch's standard picture, once it's on Twitch" if pictures.can() else tip)
        self.icon_color.configure(text=f"Colour behind it: {color.upper()}" if color else
                                  "Only Twitch can change the picture: the button opens the right page.")

    def _look_again(self):
        self.plugin.reward_pictures.look_again()
        self.icon_text.configure(text="Asking Twitch…")
        self.win.after(3000, self._show_picture)

    def _rising(self, page):
        """Does it get more expensive each time? (Not for Bits.)"""
        one, rising = self.item, self.rewards.rising
        rise = rising.of(one["id"]) or {}
        self.rise_box = ttk.Frame(page)
        self.rise_box.pack(fill="x")
        self.rises = tk.BooleanVar(self.win, bool(rise))
        self.rise_tick = ttk.Checkbutton(self.rise_box, text="More expensive each time it's used", variable=self.rises, takefocus=0,
                                         command=self._show_rise)
        self.rise_tick.pack(anchor="w", pady=(0, 7))
        self.rise_rows = ttk.Frame(self.rise_box, padding=(22, 0, 0, 0))
        row = self._row(self.rise_rows, "Goes up by")
        self.percent = Choice(row, {False: "points", True: "%"}, rise.get("percent", False), 7, self._show_rise)
        self.percent.pack(side="right")
        self.rise_by = entry(self.colors, row, str(rise.get("add", 50)), 9)
        self.rise_by.pack(side="right", padx=8, ipady=3)
        row = self._row(self.rise_rows, "Never more than")
        self.top = entry(self.colors, row, str(rise.get("top") or ""), 9)
        self.top.pack(side="right", ipady=3)
        self.back = Choice(self._row(self.rise_rows, "Goes back"), BACK, rise.get("back", 0), 23, unknown=lambda n: f"{n} minutes after the last")
        self.back.pack(side="right")
        self.rise_note = ttk.Label(self.rise_rows, style="Muted.TLabel", wraplength=LEFT - 34, justify="left")
        self.rise_note.pack(anchor="w", pady=(0, 7))
        for box in (self.price, self.rise_by, self.top):
            box.bind("<KeyRelease>", self._show_rise, add="+")
        self._show_rise()

    @staticmethod
    def _number(box):
        return min(int("".join(c for c in box.get() if c in "0123456789")[:9] or 0), MOST_POINTS)

    def _rise(self):
        """As it's chosen now, or None."""
        if self.rises is None or not self.rises.get() or self.kind is not None and self.kind.value:
            return None
        return {"add": self._number(self.rise_by), "percent": self.percent.value, "top": self._number(self.top), "back": self.back.value}

    def _show_rise(self, event=None):
        if self.kind is not None and self.kind.value:
            self.rise_box.pack_forget()
            return
        if not self.rise_box.winfo_manager():
            self.rise_box.pack(fill="x", after=self.price.master)
        rise, price, rising, one = self._rise(), self._number(self.price), self.rewards.rising, self.item
        if rise is None:
            self.rise_rows.pack_forget()
            return
        self.rise_rows.pack(fill="x")
        self.rise_note.configure(text=(f"{prices(rise, price)}" if price and rise["add"] else "") + (
            f"   (now {one['price']})" if rising.is_up(one) else ""))

    def _other_kind(self):
        """Power-ups have no description: only what's asked."""
        bits, asks, box = self.kind.value, self.asks.get(), self.about.box
        self._show_rise()
        self.about_label.configure(text="Description" if not bits else "What they have to type" if asks else "Power-ups have no description on Twitch")
        off = bits and not asks
        box.configure(state="disabled" if off else "normal", fg=self.colors["MUTED" if off else "FG"])

    def _more(self, left):
        one = self.item

        def text(about):
            ttk.Label(left, style="Muted.TLabel", text=about, wraplength=LEFT - 10, justify="left").pack(anchor="w")
        if not self.owner:
            self._head(left, "WHEN IS IT DONE?")
            self.waits = tk.BooleanVar(self.win, one["waits"])
            for value, about in ((False, "When everything on the right happened"), (True, "When I say so")):
                ttk.Radiobutton(left, text=about, variable=self.waits, value=value, takefocus=0).pack(anchor="w", pady=(0, 3))
            text("Then it waits on the page Rewards, and in a block for the player's window (Settings › Layout).")
            self._head(left, "IF IT CAN'T BE DONE")
            text("Is Sound effects off, or the line full? Then viewers get their points back by themselves. Bits can't be given back, so "
                 "one for Bits is paused while something is missing.")
            return
        if "more" in one:
            title, about, button, does = one["more"]
            self._head(left, title)
            text(about)
            ttk.Button(left, text=button, takefocus=0, command=lambda: self.save() and does()).pack(anchor="w", pady=(8, 0))
        self._head(left, {"twitch": "A STANDARD REWARD", "linked": "MADE ON TWITCH"}.get(self.owner, "FROM SOUND EFFECTS"))
        text("What it does can't be taken out, but you can add things after it. Those only happen if it worked." if self.owner == "twitch" else
             "Choose what happens when a viewer uses it." if self.owner == "linked" else
             "You can add things after the sound. Those only happen if it plays. This reward is also in the window of that sound." if
             one["plays"].startswith("sound:") else "You can add things after the sound. Those only happen if it plays.")

    # ------------------------------------------------------------ the right side
    def _first(self):
        if self.owner == "twitch":
            self.texts = TextCard(self, self.item, self.rewards.owner("twitch"))
            self.texts.frame.pack(fill="x", pady=(0, 6))
            command = self.plugin.standard.get("twitch:" + self.item["same"])
            if command is not None:
                row = tk.Frame(self.texts.page, bg=self.colors["PANEL"])
                row.pack(fill="x", pady=(9, 0))
                tk.Label(row, text=f"Everything else it says is the same as for {command['name']}.", bg=self.colors["PANEL"],
                         fg=self.colors["MUTED"], font=("Segoe UI", 9)).pack(side="left")
                ttk.Button(row, text=f"Texts of {command['name']}…", takefocus=0, command=self._others).pack(side="right")
        elif self.owner:
            self.plays = PlaysCard(self, self.item)
            self.plays.frame.pack(fill="x", pady=(0, 6))
            if self._says_texts():          # (what's said in chat, for channel points and Bits apart: Sound effects 1.6.0)
                key = "linked:" + self.item["key"] if self.owner == "linked" else self.item["key"]
                self.texts = TextCard(self, {**self.item, "key": key, "owner": "soundeffects", "title": "Says in chat"}, self.rewards.player, "2")
                self.texts.frame.pack(fill="x", pady=(0, 6))
        else:
            low = tk.Frame(self.inside, bg=self.colors["BG"])
            low.pack(side="bottom", fill="x")
            self._words_list(low)

    def _says_texts(self):
        return self.owner in ("soundeffects", "linked") and hasattr(self.rewards.player, "text_groups")

    def _others(self):
        command = self.plugin.standard.get("twitch:" + self.item["same"])
        StandardEditor(self.plugin, self.win, command)

    def _left_button(self, buttons):
        if self.owner == "twitch":
            ttk.Button(buttons, text="Back to standard…", command=self._reset).pack(side="left")
        elif self.owner == "soundeffects" and not self.fresh or not self.owner and not self.new:
            ttk.Button(buttons, text="Remove…", command=self._remove).pack(side="left")

    def _reset(self):
        if messagebox.askyesno("Back to standard", f"Make “{self.item['name']}” as it was at first: its name, price and texts, and nothing added "
                               "to it?", parent=self.win):
            self.close()
            self.rewards.reset(self.item)

    def _remove(self):
        if remove_reward(self.plugin, self.item, self.win):
            self.close()

    # ------------------------------------------------------------ done
    def now(self):
        do = [card.get() for card in self.cards]
        if self.owner == "linked":
            return {"do": do, "plays": self.plays.box.value}
        bits = self.item["bits"] if self.kind is None else self.kind.value
        digits = "".join(c for c in self.price.get() if c in "0123456789")[:9]
        price = int(digits or 0) and max(LEAST_BITS if bits else 1, min(int(digits), MOST_BITS if bits else MOST_POINTS))
        now = {"do": do, "name": " ".join(self.name.get().split())[:LONGEST_NAME], "price": price, "cooldown": self.cooldown.value,
               "most": self.most.value, "rise": self._rise()}
        about = " ".join(self.about.box.get("1.0", "end").split())[:LONGEST_ABOUT] if self.about is not None else ""
        if not self.owner:
            return {**now, "bits": bits, "about": about, "asks": self.asks.get(), "waits": self.waits.get()}
        return {**now, **({"prompt": about or self.item["prompt"]} if self.about is not None else {}),
                **({"who": self.who.value} if self.who is not None else {}), **({"plays": self.plays.box.value} if self.plays else {})}

    def add(self, kind):
        """(A question needs a text, so then viewers type one.)"""
        super().add(kind)
        if kind == "chat_ask" and not self.owner and not self.asks.get():
            self.asks.set(True)
            self._other_kind()

    def _problem(self, now):
        wrong = next(filter(None, (card.problem() for card in self.cards)), "")
        if self.owner == "linked":
            return wrong
        bits = now.get("bits", self.item["bits"])
        if not now["price"]:
            return f"How many {'Bits' if bits else 'points'} does it cost?"
        rise = now["rise"]
        if rise is not None and not rise["add"]:
            return "How much more expensive does it get each time?"
        if rise is not None and rise["top"] and rise["top"] <= now["price"]:
            return "“Never more than” has to be higher than the price."
        if not self.owner and bits != self.item["bits"] and any(w["reward"] == self.item["id"] for w in self.rewards.waiting):
            return "Somebody who used it is still waiting for you: press Done or Points back first."
        if not self.owner and not self.cards and not now["waits"]:
            return "Add something that happens, or choose “When I say so”."
        if not self.owner and not now["asks"] and any(action.get("message") == "text" for action in every(now["do"])):
            return "Tick “Viewers type something with it”, or choose “Their next message in chat”."
        if not self.owner and not now["asks"] and any(action["do"] == "chat_ask" for action in every(now["do"])):
            return "Tick “Viewers type something with it”, so they can type their question."
        return self.rewards.problem(self.item, now["name"], bits) or wrong

    def try_it(self):
        """For one of another plugin, only what was added."""
        self.wrong.configure(text="")
        told, now, one = [], self.now(), self.item

        def say(text):
            told.append(text)
            if self.win.winfo_exists():
                self.told.configure(text="\n".join(told[-4:]))
        self.told.configure(text="")
        bits, twitch = now.get("bits", one["bits"]), self.plugin.twitch
        price = f"{now.get('price', one['price'])} " + ("Bits" if bits else twitch is not None and twitch.points_name() or "points")
        if now["do"]:
            run = Run(self.plugin, new_item(id=one["id"], do=now["do"]), self.plugin.streamer, "", test=True, told=say,
                      values={"reward": now.get("name", one["name"]), "price": price})
            run.trial = one["count"]
            run.start()
        if not told:
            say(("Done: only what you added." if self.owner else "Done.") if now["do"] else
                "Nothing is added yet." if self.owner else "Nothing happens yet.")

    def save(self):
        """Returns True if it's saved."""
        now = self.now()
        problem = self._problem(now)
        if problem:
            self.wrong.configure(text=problem)
            return False
        if self.texts is not None:
            self.texts.save()
        fresh, self.fresh = self.fresh, False
        self.close()
        if self.owner:
            self.rewards.change(self.item, {**now, **({"on": True} if fresh else {})})
        else:
            self.rewards.keep({**(self.plugin.item(self.item["id"]) or self.item), **now})
        return True

    def close(self):
        if self.fresh:
            self.fresh = False
            self.rewards.remove(self.item)
        super().close()


def remove_reward(plugin, one, win):
    """Returns True if it's gone."""
    waiting = [w for w in plugin.rewards_list.waiting if w["reward"] == one["id"]]
    if waiting:
        messagebox.showinfo("Remove", f"{waiting[0]['user']} is still waiting for “{one['name']}”. Press Done or Points back first.", parent=win)
        return False
    if not messagebox.askyesno("Remove", f"Remove “{one['name']}”, also from your channel?", parent=win):
        return False
    plugin.rewards_list.remove(one)
    return True
