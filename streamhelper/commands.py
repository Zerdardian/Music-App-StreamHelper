"""The commands in chat. The Twitch plugin does the talking: plugin.py is a guest of its extras.py.

A command is an item (see actions.py) with "name" (such as "!hug"), "also" (its other names), "says" and "whole" (see keywords.py), "who" and "wait" (seconds).
"""

import time

from .actions import Run, new_item, say
from .words import LONGEST, lines

MOST = 500                      # commands
NAMES = {"twitch": "the Twitch plugin", "soundeffects": "Sound effects"}
WHO = {"all": "Everyone", "subs": "Subs, VIPs and mods", "vips": "VIPs and mods", "mods": "Mods and me", "me": "Only me"}
ROLES = {"subs": {"subscriber", "vip"}, "vips": {"vip"}}        # next to the mods
ADD, EDIT, REMOVE = FROM_CHAT = ("!addcom", "!editcom", "!delcom")


def word(text):
    """A command as the user means it: one word with a ! in front, or ""."""
    name = "".join(text.split()).lstrip("!")[:30]
    return "!" + name.casefold() if name else ""


def words(text):
    """More of them, such as "!died, !rip"."""
    return list(dict.fromkeys(filter(None, (word(part) for part in text.replace(",", " ").split()))))[:20]


def new_command(name, *actions, **values):
    return new_item(**{"name": name, "also": [], "says": [], "whole": False, "who": "all", "wait": 10, "do": list(actions), **values})


class Commands:
    def __init__(self, plugin):
        self.plugin = plugin
        self._used = {}                 # (command, viewer or "") -> when

    @property
    def list(self):
        return self.plugin.settings["commands"]

    def find(self, name):
        return next((c for c in self.list if name == c["name"] or name in c["also"]), None)

    # ------------------------------------------------------------ for the Twitch plugin
    def words(self):
        settings = self.plugin.settings
        if settings["paused"]:
            return []
        return self.plugin.standard.other_names() + [name for c in self.list if c["on"] for name in (c["name"], *c["also"])] + (
            list(FROM_CHAT) if settings["from_chat"] else [])

    def typed(self, name, rest, message):
        name, settings, mod = name.casefold(), self.plugin.settings, message["mod"]
        if name in FROM_CHAT and settings["from_chat"]:
            if mod:
                message["answer"](self._from_chat(name, rest))
            return
        command = self.find(name)
        if command is None or not command["on"] or not self.may(command["who"], message) or \
                settings["live_commands"] and not self.plugin.live:
            return
        if not (mod and settings["mods_free"]):
            now, viewer = time.monotonic(), (command["id"], "" if settings["wait_together"] else message["user_id"])
            if now - self._used.get(viewer, -1e9) < command["wait"]:
                return
            if len(self._used) > 5000:
                self._used.clear()
            self._used[viewer] = now
        Run(self.plugin, command, message["user"], rest, message["answer"]).start()

    @staticmethod
    def may(who, message):
        if "broadcaster" in message["roles"] or who != "me" and message["mod"]:
            return True
        return not message["blocked"] and (who == "all" or bool(message["roles"] & ROLES.get(who, set())))

    # ------------------------------------------------------------ changing them
    def problem(self, name, command=None):
        """Why this can't be the name of a (this) command, or "". command: one of ours, or a standard one."""
        for one in self.plugin.standard.list:
            if (command is None or one["id"] != command["id"]) and (one["on"] and name == one["name"].casefold() or name in one["also"]):
                return f"{name} is a command already: {one['about'][0].lower()}{one['about'][1:]}."
        if name in FROM_CHAT and self.plugin.settings["from_chat"]:
            return f"{name} is for changing commands in chat."
        other = next((c for c in self.list if (command is None or c["id"] != command["id"]) and
                      name in (c["name"], *c["also"])), None)
        if other is not None:
            return f"{name} is a command already." if name == other["name"] else f"{name} is another name of {other['name']}."
        twitch = self.plugin.twitch
        owner = twitch.taken_by(name, self.plugin.api.id) if twitch is not None and not (command and command.get("owner")) else ""
        return f"{name} is a command of {NAMES.get(owner, owner)} already." if owner else ""

    def add(self, *commands):
        self.list.extend(commands)
        self.plugin.changed()

    def _from_chat(self, what, rest):
        """!addcom, !editcom or !delcom. Returns what to say."""
        typed = rest.split(None, 1)
        name = word(typed[0]) if typed else ""
        text = " ".join(typed[1].split())[:LONGEST] if len(typed) > 1 else ""
        if not name or not text and what != REMOVE:
            return f"Type {what} !name" + (" and what it should say." if what != REMOVE else "")
        command = self.find(name)
        if what == ADD:
            problem = self.problem(name) or (len(self.list) >= MOST and "There are too many commands.")
            if problem:
                return f"{problem} Change it with {EDIT}." if command is not None else problem
            self.add(new_command(name, say(text)))
            return f"{name} is added."
        if command is None:
            return f"There's no command {name}."
        if what == REMOVE:
            self.plugin.remove(command)
            return f"{command['name']} is removed."
        old = next((a for a in command["do"] if a["do"] == "say"), None)
        if old is None:
            command["do"].append(say(text))
        else:
            old["texts"] = lines(text)
        self.plugin.changed()
        return f"{command['name']} is changed."
