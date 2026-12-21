"""Quotes: something funny that was said on stream, for !quote (see ours.py for its texts) and the word {quote}. On the tab Quotes of the page
Commands (quotepage.py).

A quote is {"n" (its number, which stays its own), "text", "game" ("": not known), "at" (time.time(), 0: not known), "by" (who added it)}, in the
settings ("quotes", the oldest first). Who can add and remove them from chat: "adds" and "deletes" of settings["mod_commands"]["quote"].
"""

import random
import re
import time
from datetime import datetime

from .streamcommands import MONTHS, day

MOST, LONGEST = 5000, 400
NUMBER = re.compile(r"#?(\d{1,6})")
NUMBERED = re.compile(r"\s*(?:#\d{1,6}\s*[:.)\-,;]?|\d{1,6}\s*[:.),;])\s*")       # what other bots put in front of one
ADD, DELETE = {"add", "+"}, {"delete", "del", "remove", "-"}
MARKS = "\"“”„'‘’ "


def tidy(text):
    """Without what's around it."""
    text = " ".join(text.split())
    if len(text) > 2 and text[0] in "\"“„" and text[-1] in "\"”“":
        text = text[1:-1].strip()
    return text[:LONGEST]


def short_day(then):
    """Such as "14 December", with the year if it's another one."""
    date = datetime.fromtimestamp(then)
    return day(then) if date.year != datetime.now().year else f"{date.day} {MONTHS[date.month - 1]}"


class Quotes:
    def __init__(self, plugin):
        self.plugin = plugin

    @property
    def all(self):
        return self.plugin.settings["quotes"]

    def who(self, what):
        """what: "adds" or "deletes"."""
        return self.plugin.ours.setting("quote", what) or "mods"

    def change_who(self, what, who):
        self.plugin.ours.change_standard("quote", **{what: who})
        self.plugin.save_soon()

    def _changed(self):
        self.plugin.save_soon()
        if self.plugin.page is not None:
            self.plugin.page.quotes_changed()

    def add(self, text, by, game=None, at=None):
        """The new one, or None: there's nothing in it, or there are too many."""
        text = tidy(text)
        if not text or len(self.all) >= MOST:
            return None
        twitch = self.plugin.twitch
        one = {"n": max((q["n"] for q in self.all), default=0) + 1, "text": text, "by": by, "at": time.time() if at is None else at,
               "game": (twitch.stream["game"] or "" if twitch is not None else "") if game is None else game}
        self.all.append(one)
        self._changed()
        return one

    def get(self, n):
        return next((one for one in self.all if one["n"] == n), None)

    def change(self, n, text):
        one, text = self.get(n), tidy(text)
        if one is not None and text:
            one["text"] = text
            self._changed()

    def remove(self, n):
        one = self.get(n)
        if one is not None:
            self.all.remove(one)
            self._changed()
        return one

    def import_lines(self, text):
        """One on each line. Returns how many were added."""
        there, n = {one["text"].casefold() for one in self.all}, 0
        for line in text.splitlines():
            line = tidy(NUMBERED.sub("", line, count=1))
            if line and line.casefold() not in there:
                there.add(line.casefold())
                n += self.add(line, "", game="", at=0) is not None
        return n

    def pick(self, them=None):
        """One of them, not the same twice in a row, or None."""
        them = self.all if them is None else them
        n = self.plugin.pick("quote", [str(one["n"]) for one in them]) if them else ""
        return self.get(int(n)) if n else None

    def word(self):
        """{quote}"""
        one = self.pick()
        return one["text"] if one is not None else ""

    # ------------------------------------------------------------ !quote
    def typed(self, rest, message, reply):
        first, _, more = rest.partition(" ")
        first = first.casefold()
        if first in ADD and self.plugin.chat.may(self.who("adds"), message):
            one = self.add(more, message["user"])
            reply("added", True, number=one["n"], quote=one["text"]) if one is not None else reply("how")
            return
        if first in DELETE and self.plugin.chat.may(self.who("deletes"), message):
            found = NUMBER.fullmatch(more.strip())
            one = self.remove(int(found[1])) if found else None
            if one is not None:
                reply("deleted", True, number=one["n"])
            else:
                reply("missing", text=f"number {found[1]}") if found else reply("how")
            return
        if not self.all:
            reply("none")
            return
        if not rest or first in ADD | DELETE:           # (who can't do that gets one)
            one = self.pick()
        elif NUMBER.fullmatch(rest):
            one = self.get(int(NUMBER.fullmatch(rest)[1]))
        else:
            asked = rest.strip(MARKS).casefold()
            one = self.pick([q for q in self.all if asked in q["text"].casefold() or asked in q["game"].casefold()] if asked else None)
        if one is None:
            reply("missing", text=f"number {NUMBER.fullmatch(rest)[1]}" if NUMBER.fullmatch(rest) else f"“{rest[:60]}”")
            return
        values = {"number": one["n"], "quote": one["text"], "by": one["by"]}
        if one["game"] and one["at"]:
            reply("done", True, **values, game=one["game"], date=short_day(one["at"]))
        else:
            reply("short", True, **values)
