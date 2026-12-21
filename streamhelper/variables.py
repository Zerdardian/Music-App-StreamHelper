"""Variables: {var.name} in any text, kept in the settings ("variables") for all commands, timers and rewards. The action "var" changes
one (see actions.py); the tab Variables on the page Commands shows them (see settings.py).

A variable is {"value", "start" (what it goes back to with a new stream, if "vars_reset"), "by" (what changed it last), "at"}.
"""

import json
import time

from .actions import every, number
from .words import LONGEST, var_name

MOST = 200


class Variables:
    def __init__(self, plugin):
        self.plugin = plugin

    @property
    def all(self):
        return self.plugin.settings["variables"]

    def get(self, name):
        one = self.all.get(var_name(name))
        return one["value"] if one is not None else ""

    def set(self, name, value, by="", start=False):
        """Returns False if there are too many already."""
        name = var_name(name)
        if not name or name not in self.all and len(self.all) >= MOST:
            return False
        value = " ".join(str(value).split())[:LONGEST]
        old = self.all.get(name)
        self.all[name] = {"value": value, "start": value if start or old is None else old["start"], "by": by, "at": time.time()}
        self.plugin.save_soon()
        if self.plugin.page is not None:
            self.plugin.page.variables_changed()
        return True

    def change(self, name, how, to, by=""):
        """how: set, up or down."""
        if how == "set":
            return self.set(name, to, by)
        by_ = number(to, 1)
        return self.set(name, number(self.get(name), 0) + (by_ if how == "up" else -by_), by)

    def remove(self, name):
        self.all.pop(name, None)
        self.plugin.changed()

    def new_stream(self):
        if self.plugin.settings["vars_reset"]:
            for one in self.all.values():
                one["value"] = one["start"]

    def used_in(self, name):
        """The names of what uses it."""
        word, found = "{var." + name + "}", []
        them = [(item.get("name") or "a timer", item) for item in self.plugin.items] + \
               [(one["name"], one) for one in self.plugin.standard.list if one.get("do")] + \
               [(f"after {key.rpartition(':')[2]}", item) for key, item in self.plugin.settings["after_rewards"].items()] + \
               [(f"the rule {item['name']}", item) for item in self.plugin.moderation.items] + \
               [(item["name"], item) for item in self.plugin.polls.items]
        for title, item in them:
            actions = list(every(item.get("do", ())))
            if word in json.dumps(actions, ensure_ascii=False).casefold() or any(a["do"] == "var" and a["name"] == name for a in actions):
                found.append(title)
        return list(dict.fromkeys(found))
