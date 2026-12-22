"""The standard commands: those of the Twitch plugin, such as !sr, of Sound effects, and our own (ours.py). They do what they do there; here they're in one
list with the user's own, and they can have other names, their own rules, and more that happens after it.

Those plugins share an object with standard() and change_standard(), see extras.py of the Twitch plugin. What's only ours is in
the settings: {"twitch:sr": an item (see actions.py) with "also", "who", "wait" and "each" (None: as it's there), and "off"}.
"""

from .actions import Run, new_item
from .commands import everywhere_of, shared_ok

ROLES = {"subs": {"subscriber", "vip"}, "vips": {"vip"}, "mods": set(), "me": set()}        # next to the mods
FROM = {"twitch": "Songs", "soundeffects": "Sounds", "streamhelper": "Stream"}
MODS = "Mods"            # (where our own for mods are)


class Standard:
    def __init__(self, plugin):
        self.plugin = plugin

    @property
    def saved(self):
        return self.plugin.settings["standard"]

    def owner(self, name):
        """The object that a plugin shares, or None while it's off."""
        if name == "streamhelper":
            return self.plugin.ours
        shared = self.plugin.twitch if name == "twitch" else self.plugin.player
        return shared if hasattr(shared, "standard") else None

    @property
    def list(self):
        """[{"id", "owner", "key", "name", "first", "on", "about", "title", "also", "who", "wait", "each", "do", …}], as they are now."""
        found = []
        for name in FROM if self.plugin.twitch is not None else ():
            owner = self.owner(name)
            for one in owner.standard() if owner is not None else ():
                saved = self.saved.get(f"{name}:{one['key']}") or {}
                own = {key: saved[key] for key in ("who", "wait", "each") if saved.get(key) is not None}
                found.append({**one, **own, "id": f"{name}:{one['key']}", "owner": name, "also": saved.get("also", []),
                              "says": saved.get("says", []), "whole": saved.get("whole", False),
                              "do": saved.get("do", []), "on": not saved.get("off", False) if one["on"] is None else one["on"],
                              "shared_say": saved.get("shared_say", ""), "shared_use": saved.get("shared_use", "")})
        return found

    def get(self, iid):
        return next((one for one in self.list if one["id"] == iid), None)

    def named(self, word):
        """The one with this name. (One that's on comes first.)"""
        them = [one for one in self.list if one["name"].casefold() == word]
        return next((one for one in them if one["on"]), them[0] if them else None)

    def other_names(self):
        return [name for saved in self.saved.values() for name in saved["also"]]

    # ------------------------------------------------------------ changing them
    def turn(self, one, on):
        if one["on"] is None or one["key"].startswith("sound:"):
            self.keep(one["id"], off=not on)
        else:
            self.owner(one["owner"]).change_standard(one["key"], on=on)
        self.plugin.changed()

    def keep(self, iid, **values):
        self.saved[iid] = {**new_item(id=iid, also=[], says=[], whole=False, who=None, wait=None, each=None, off=False), **self.saved.get(iid, {}), **values}

    def change(self, one, now):
        """now: what was chosen in its window: "name", "also", "says", "whole", "who", "wait", "each", "do" and "ticks"."""
        owner, before = self.owner(one["owner"]), next(o for o in self.owner(one["owner"]).standard() if o["key"] == one["key"])
        theirs = {**now["ticks"], **({"name": now["name"]} if now["name"] != one["name"] else {})}
        who = now["who"]
        if "whos" in one:                       # (that plugin keeps this itself)
            if who != one["who"]:
                theirs["who"] = who
            who = None
        if theirs:
            owner.change_standard(one["key"], **theirs)
        self.keep(one["id"], also=now["also"], says=now["says"], whole=now["whole"], do=now["do"],
                  shared_say=now.get("shared_say", ""), shared_use=now.get("shared_use", ""), **{
            key: None if value == before[key] else value for key, value in (("wait", now["wait"]), ("each", now["each"]))},
            who=None if who == before["who"] else who)
        self.plugin.changed()

    def reset(self, one):
        """As it was when it was new, also its texts."""
        owner = self.owner(one["owner"])
        self.saved.pop(one["id"], None)
        if hasattr(owner, "reset"):
            owner.reset(one["key"])
        else:
            owner.change_standard(one["key"], name=one["first"], **({"who": "all"} if "whos" in one else {}))
        if hasattr(owner, "text_groups"):
            for _, them in owner.text_groups(one["key"]):
                for tid, _ in them:
                    owner.change_text(tid, owner.text(tid)["standard"], "", False)
        self.plugin.changed()

    # ------------------------------------------------------------ for the Twitch plugin
    def main_word(self, word):
        iid = next((iid for iid, saved in self.saved.items() if word in saved["also"]), None)
        one = self.get(iid) if iid else None
        return one["name"] if one is not None and one["on"] else word

    def rule(self, word, message):
        one = self.named(word)
        if one is None or one["id"] not in self.saved:
            return None
        who = "all" if "whos" in one else one["who"]
        mine, mod = "broadcaster" in message["roles"], message["mod"]
        may = mine or who != "me" and (mod or who == "all" or bool(message["roles"] & ROLES[who]))
        return {"may": may and one["on"] and shared_ok(self.plugin, one, message), "wait": one["wait"], "each": one["each"],
                "everywhere": everywhere_of(one)}       # (None: as chosen in Settings)

    def worked(self, word, rest, message, values):
        one = self.named(word)
        saved = self.saved.get(one["id"]) if one is not None else None
        if saved and saved["do"]:
            Run(self.plugin, saved, message["user"], rest, message["answer"], values=values).start()
