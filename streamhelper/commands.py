"""The commands in chat. The Twitch plugin does the talking: plugin.py is a guest of its extras.py.

A command is an item (see actions.py) with "name" (such as "!hug"), "also" (its other names), "says" and "whole" (see keywords.py), "who" and "wait" (seconds).
"""

import inspect
import time

from .actions import Run, new_item, say
from .words import LONGEST, lines

MOST = 500                      # commands
NAMES = {"twitch": "the Twitch plugin", "soundeffects": "Sound effects"}
WHO = {"all": "Everyone", "subs": "Subs, VIPs and mods", "vips": "VIPs and mods", "mods": "Mods and me", "me": "Only me"}
ROLES = {"subs": {"subscriber", "vip"}, "vips": {"vip"}}        # next to the mods
SHARED = {"": "As in Settings", "yes": "Yes", "no": "No"}       # "shared_say" and "shared_use" of a command (Stream together)


def word(text):
    """A command as the user means it: one word with a ! in front, or ""."""
    name = "".join(text.split()).lstrip("!")[:30]
    return "!" + name.casefold() if name else ""


def words(text):
    """More of them, such as "!died, !rip"."""
    return list(dict.fromkeys(filter(None, (word(part) for part in text.replace(",", " ").split()))))[:20]


def new_command(name, *actions, **values):
    return new_item(**{"name": name, "also": [], "says": [], "whole": False, "who": "all", "wait": 10, "do": list(actions), **values})


def shared_ok(plugin, item, message):
    """Typed in another chat of a shared chat (Stream together): may it be used there? Its own choice, else the one in Settings."""
    if not message.get("from"):
        return True
    use = item.get("shared_use") or ""
    if use:
        return use == "yes"
    twitch = plugin.twitch
    return bool(twitch is not None and hasattr(twitch, "shared_rule") and twitch.shared_rule("commands"))


def everywhere_of(item):
    """Are its answers seen in all chats of a shared chat? None: as chosen in Settings."""
    return {"yes": True, "no": False}.get(item.get("shared_say") or "")


def answering(message, item):
    """The message, with answers that are seen in the other chats or not, as that command says."""
    everywhere, answer = everywhere_of(item), message["answer"]
    try:
        knows = "everywhere" in inspect.signature(answer).parameters
    except (TypeError, ValueError):
        knows = False
    if everywhere is None or not knows:         # (an older Twitch plugin: as chosen for all)
        return message
    return {**message, "answer": lambda text, way="": answer(text, way, everywhere=everywhere)}


def games(item):
    """The games a command is only for: [] for any."""
    return [game.strip() for game in item.get("game", "").split(",") if game.strip()]


class Commands:
    def __init__(self, plugin):
        self.plugin = plugin
        self._used = {}                 # (command, viewer or "") -> when

    @property
    def list(self):
        return self.plugin.settings["commands"]

    def find(self, name):
        return next((c for c in self.list if name == c["name"] or name in c["also"]), None)

    def in_game(self, item):
        """Is the game on Twitch one that this command is for? ("game": "" for any, or names with commas between them.)"""
        wanted = games(item)
        if not wanted:
            return True
        twitch = self.plugin.twitch
        now = (twitch.stream["game"] if twitch is not None else "").casefold()
        return now in {game.casefold() for game in wanted}

    # ------------------------------------------------------------ for the Twitch plugin
    def words(self):
        settings = self.plugin.settings
        if settings["paused"]:
            return []
        return self.plugin.standard.other_names() + [name for c in self.list if c["on"] for name in (c["name"], *c["also"])] + \
            self.plugin.ours.words()

    def typed(self, name, rest, message):
        name, settings, mod = name.casefold(), self.plugin.settings, message["mod"]
        if self.plugin.ours.typed(name, rest, message):
            self.plugin.keywords.take_said(name, message)
            return
        command = self.find(name)
        if command is None or not command["on"] or not self.in_game(command) or not self.may(command["who"], message) or \
                settings["live_commands"] and not self.plugin.live or not shared_ok(self.plugin, command, message):
            return
        message = answering(message, command)
        if not (mod and settings["mods_free"]):
            now, viewer = time.monotonic(), (command["id"], "" if settings["wait_together"] else message["user_id"])
            if now - self._used.get(viewer, -1e9) < command["wait"]:
                return
            if len(self._used) > 5000:
                self._used.clear()
            self._used[viewer] = now
        said = self.plugin.keywords.take_said(name, message) if not rest else None
        self.plugin.event_log.command(command["name"], rest, message["user"])
        run = Run(self.plugin, command, message["user"], rest, message["answer"], roles=message["roles"], said=said)
        run.reply = message.get("reply")       # (the message it answers, for "The message they reply to")
        run.mid, run.user_id, run.in_chat = message.get("id") or "", message.get("user_id") or "", True
        run.start()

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

    def from_chat(self, what, rest):
        """For streamcommands.py. what: add, edit or delete. Returns (which of its texts to say, what's filled in there)."""
        typed = rest.split(None, 1)
        name = word(typed[0]) if typed else ""
        text = " ".join(typed[1].split())[:LONGEST] if len(typed) > 1 else ""
        if not name or not text and what != "delete":
            return "how", {}
        command = self.find(name)
        if what == "add":
            if command is not None and name == command["name"]:
                return "mine", {"command": name}
            why = self.problem(name) or (len(self.list) >= MOST and "There are too many commands.")
            if why:
                return "no", {"command": name, "why": why}
            self.add(new_command(name, say(text)))
            return "done", {"command": name}
        if command is None:
            return "none", {"command": name}
        if what == "delete":
            self.plugin.remove(command)
            return "done", {"command": command["name"]}
        old = next((a for a in command["do"] if a["do"] == "say"), None)
        if old is None:
            command["do"].append(say(text))
        else:
            old["texts"] = lines(text)
        self.plugin.changed()
        return "done", {"command": command["name"]}
