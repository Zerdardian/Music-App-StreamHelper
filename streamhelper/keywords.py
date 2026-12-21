"""Keywords: a command that also answers when somebody says something, such as "where is your discord", without typing the command.

An item has "says" (words or short sentences) and "whole" (only if that's the whole message). Standard ones can have them too, if they
don't need something typed after them and can't do harm (see NOT).
"""

import re
import time

LEAST = 30                      # seconds between two answers to what's said, for everybody: it's easy to set off
MOST, LONGEST = 20, 60          # of them for a command, and characters in one
NOT = {"twitch:sr", "twitch:wrongsong", "twitch:skip", "twitch:requests", "streamhelper:add", "streamhelper:edit", "streamhelper:delete",
       "streamhelper:break", "streamhelper:permit"}
_ELSE = re.compile(r"https?://\S+|\S+\.\w+/\S*|@\w+")       # a link or a name isn't something that's said
_QUOTES = re.compile("['’‘`´]")
_WORD = re.compile(r"\w+")


def meaning(text):
    """Its words, so capitals, punctuation and "where's" or "wheres" don't matter."""
    return tuple(_WORD.findall(_QUOTES.sub("", _ELSE.sub(" ", text)).casefold()))


def sentences(text):
    """What the user typed in the field: with commas between them."""
    return list({meaning(one) or one: one for one in (" ".join(part.split())[:LONGEST] for part in text.split(",")) if one}.values())[:MOST]


def is_said(them, words, whole):
    if whole:
        return them == words
    return any(words[n:n + len(them)] == them for n in range(len(words) - len(them) + 1))


class Keywords:
    def __init__(self, plugin):
        self.plugin = plugin
        self._used = {}                 # id of the command -> when
        self.said = None                # (command, id of the viewer, the message): see take_said

    @property
    def list(self):
        """[(a command, its "says")] of every command that has them."""
        return [(one, one["says"]) for one in (*self.plugin.standard.list, *self.plugin.settings["commands"]) if one.get("says")]

    def find(self, text):
        """The command that's on and has the longest one that's in this text, or None."""
        words, best = meaning(text), (0, None)
        for one, says in self.list if words else ():
            for them in map(meaning, says) if one["on"] else ():
                if len(them) > best[0] and is_said(them, words, one.get("whole", False)):
                    best = len(them), one
        return best[1]

    def heard(self, message):
        """Somebody said something that isn't a command. Returns the command that it's for, or ""."""
        plugin, text = self.plugin, message["text"].strip()
        if text.startswith("!") or message["blocked"] and not message["mod"]:
            return ""
        one = self.find(text)
        if one is None:
            return ""
        if "owner" in one:
            may = plugin.standard.rule(one["name"].casefold(), message)["may"]
        else:
            may = plugin.chat.may(one["who"], message) and (plugin.live or not plugin.settings["live_commands"]) and plugin.chat.in_game(one)
        now = time.monotonic()
        if not may or now - self._used.get(one["id"], -1e9) < max(LEAST, one["wait"]):
            return ""
        self._used[one["id"]] = now
        if "owner" not in one:
            self.said = (one["name"].casefold(), message["user_id"], text)
        return one["name"].casefold()

    def take_said(self, name, message):
        """The message, if a keyword of ours started this command just now. (Then the Twitch plugin gives nothing after it.)"""
        said, self.said = self.said, None
        return said[2] if said is not None and said[:2] == (name, message["user_id"]) else None

    def problem(self, says, item):
        """Why this command can't have these, or ""."""
        mine = {}
        for text in says:
            if not meaning(text):
                return f"“{text}” has no words in it."
            mine[meaning(text)] = text
        for one, theirs in self.list:
            if one["id"] != item["id"]:
                for text in theirs:
                    if meaning(text) in mine:
                        return f"“{mine[meaning(text)]}” is for {one['name']} already."
        return ""
