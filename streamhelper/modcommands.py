"""The commands to change commands from chat: !addcom, !editcom and !delcom. They're standard commands, so this has the same
standard(), texts and so on as the object that the Twitch plugin shares (see its extras.py).

What's changed is in settings["mod_commands"], {"add": {"on", "name", "who"}}, and settings["mod_texts"], {id of a text: {"text",
"way", "all"}}.
"""

import re
import time

FIELD = re.compile(r"\{(\w+)\}")
FIRST = {"add": "!addcom", "edit": "!editcom", "delete": "!delcom"}
DOES = {"add": ("Adds a command from chat", "Add a command"), "edit": ("Changes what a command says", "Change a command"),
        "delete": ("Removes a command", "Remove a command")}
WHO = {"mods": "Mods and me", "me": "Only me"}         # (nobody else: they could make you say anything)
HOW = {"add": "{addcom} !socials Find me on…", "edit": "{editcom} !socials Now on…", "delete": "{delcom} !socials"}
# id: (when it's said, the text, the words in it besides the names of the three)
TEXTS = {
    "add_done": ("It's added", "{command} is added.", ("command", "user")),
    "add_how": ("Something is missing", "Type {addcom} !name and what it should say.", ("user",)),
    "add_mine": ("It's there already", "{command} is a command already. Change it with {editcom}.", ("command", "user")),
    "add_no": ("That name can't be used", "{why}", ("why", "command", "user")),
    "edit_done": ("It's changed", "{command} is changed.", ("command", "user")),
    "edit_how": ("Something is missing", "Type {editcom} !name and what it should say.", ("user",)),
    "edit_none": ("There's no such command", "There's no command {command}.", ("command", "user")),
    "delete_done": ("It's removed", "{command} is removed.", ("command", "user")),
    "delete_how": ("Something is missing", "Type {delcom} !name", ("user",)),
    "delete_none": ("There's no such command", "There's no command {command}.", ("command", "user")),
}
ABOUT = {"command": "the command that they typed", "user": "who typed it", "why": "why not, such as “!sr is a command already”",
         "addcom": "the command to add one", "editcom": "the command to change one", "delcom": "the command to remove one"}


class ModCommands:
    def __init__(self, plugin):
        self.plugin = plugin
        self._used = {}                 # (command, viewer or "") -> when
        if not plugin.settings.pop("from_chat", True):          # (one tick for all of them, before they were in the list)
            plugin.settings["mod_commands"] = {key: {"on": False} for key in FIRST}

    @property
    def _changed(self):
        return self.plugin.settings["mod_commands"]

    def names(self):
        return {key: self._changed.get(key, {}).get("name") or first for key, first in FIRST.items()}

    def standard(self):
        names = self.names()
        return [{"key": key, "name": names[key], "first": first, "on": self._changed.get(key, {}).get("on", True), "about": DOES[key][0],
                 "title": DOES[key][1], "who": self._changed.get(key, {}).get("who", "mods"), "whos": WHO, "first_who": "mods",
                 "wait": 0, "each": True} for key, first in FIRST.items()]

    def change_standard(self, key, **values):
        """on, name and who."""
        self._changed[key] = {**self._changed.get(key, {}), **values}

    def words(self):
        return [one["name"] for one in self.standard() if one["on"]]

    def how(self):
        """How to type those that are on."""
        names = self.names()
        return "\n".join(self._fill(HOW[one["key"]], names) for one in self.standard() if one["on"])

    # ------------------------------------------------------------ their texts
    @staticmethod
    def _fill(text, names, **values):
        values = {**values, "addcom": names["add"], "editcom": names["edit"], "delcom": names["delete"]}
        return FIELD.sub(lambda m: str(values.get(m[1], m[0])), text)

    def text_groups(self, key):
        return [("Texts", [(tid, when) for tid, (when, _, _) in TEXTS.items() if tid.startswith(key + "_")])]

    def text(self, tid):
        return {"text": TEXTS[tid][1], "way": "", "all": False, **self.plugin.settings["mod_texts"].get(tid, {}),
                "standard": TEXTS[tid][1], "part": False}

    def change_text(self, tid, text, way, sends_all):
        text = "\n".join(line for line in (" ".join(line.split()) for line in text.split("\n")) if line)
        now = {"text": text, "way": way, "all": sends_all}
        if not text or now == {"text": TEXTS[tid][1], "way": "", "all": False}:         # (empty: the standard one)
            self.plugin.settings["mod_texts"].pop(tid, None)
        else:
            self.plugin.settings["mod_texts"][tid] = now
        self.plugin.save_soon()

    def text_words(self, tid):
        return [(name, ABOUT[name]) for name in (*TEXTS[tid][2], "addcom", "editcom", "delcom")]

    @property
    def ways(self):
        return self.plugin.twitch.ways if self.plugin.twitch is not None else {}

    def connected(self):
        return self.plugin.connected

    def example(self, tid, line, way="", user="Ann"):
        values = {"user": user, "command": "!socials", "why": "!sr is a command already: requests a song."}
        return ("@Ann " if way == "mention" else "") + self._fill(line, self.names(), **{k: values[k] for k in TEXTS[tid][2]})

    def test_text(self, tid, line, way=""):
        return self.plugin.twitch.say(self.example(tid, line, user=self.plugin.streamer), self.plugin.streamer, way or "message") if self.connected() else ""

    # ------------------------------------------------------------ somebody typed one
    def typed(self, word, rest, message):
        """Returns True if it's one of these."""
        one = next((o for o in self.plugin.standard.list if o["owner"] == "streamhelper" and o["on"] and o["name"].casefold() == word), None)
        if one is None:
            return False
        if not message["mod"] or one["who"] == "me" and "broadcaster" not in message["roles"]:
            return True
        now, viewer = time.monotonic(), (one["key"], message["user_id"] if one["each"] else "")
        if now - self._used.get(viewer, -1e9) < one["wait"]:
            return True
        self._used[viewer] = now
        said, values = self.plugin.chat.from_chat(one["key"], rest)
        tid = f"{one['key']}_{said}"
        text = self.text(tid)
        lines = [line for line in text["text"].split("\n") if line]
        lines = lines if text["all"] else [self.plugin.pick(tid, lines)]
        if text["way"] != "none":
            message["answer"]("\n".join(self._fill(line, self.names(), user=message["user"], **values) for line in lines), text["way"])
        if said == "done":
            self.plugin.standard.worked(word, rest, message, {})
        return True
