"""Patch notes on Discord: what's new, gone or changed in the sounds (of Sound effects), the chat commands and the rewards, collected
in a list that the user looks over and posts in one go (Settings › Patch notes, patchnotespage.py), with a webhook of its own.

Nothing is kept per change. At the last post (or the first time) a picture is taken of how everything was ("base"); the list is what's
different from that now. So a sound that's added and removed again before posting isn't in it, two renames are one line, and what's
changed back isn't there any more. The user can change the words of a line or leave it out ("edits": {key: {"was": the words it had
then, "text" or "off"}}: forgotten when that line's words aren't the same any more) and add lines of their own ("own").

The settings are in "patch_notes": base ({part: {id: what it was}}, a part only once it could be read), since (when that was), edits,
own, title, collect ({"sounds", "commands", "rewards"}: True/False), last ({"at", "count"} of the last post), name (put on the webhook).
The picture put on the webhook is kept as patchnotes_picture.png, only to show it.
"""

import hashlib
import json
import os
import re
import time

from . import secret, webhook
from .actions import texts

PARTS = {"sounds": ("sounds",), "commands": ("own_commands", "commands"), "rewards": ("own_rewards", "rewards")}
HEADS = {"sounds": "🔊 Sound effects", "commands": "💬 Chat commands", "rewards": "🎁 Rewards & Power-ups", "own": "📝 Also"}
TITLE = "Patch notes · {date}"
PURPLE = 0x9B7FE0
LONGEST = 3900                  # characters in one card (Discord takes 4096)
NOT_YET = "Paste the link of a Discord webhook first."
MARKS = re.compile(r"([\\*_~`|>])")


def md(text):
    """A name as it is, not as Discord's bold or strikethrough, and not calling anybody."""
    return webhook.plain(MARKS.sub(r"\\\1", str(text)))


def price_of(one):
    return f"{one['price']} {'Bits' if one['bits'] else 'points'}"


class PatchNotes:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self._file = os.path.join(self.api.data_dir, "patchnotes_webhook.bin")
        self._link = None
        self.problem = ""

    @property
    def saved(self):
        notes = self.plugin.settings.setdefault("patch_notes", {})
        for key, value in (("base", {}), ("since", 0), ("edits", {}), ("own", []), ("title", TITLE),
                           ("collect", {"sounds": True, "commands": True, "rewards": True}), ("last", {})):
            notes.setdefault(key, value)
        return notes

    # ------------------------------------------------------------ the webhook (its own)
    @property
    def link(self):
        if self._link is None:
            self._link = secret.load(self._file)
        return self._link

    def set_link(self, link):
        """Returns why it can't be this one, or ""."""
        link = link.strip()
        if link and not webhook.DISCORD.fullmatch(link):
            return webhook.problem(link) or "That's not the link of a Discord webhook. Copy it there with “Copy Webhook URL”."
        if link != self.link:
            self._link = link
            secret.save(self._file, link, self.api.log)
        return ""

    # ------------------------------------------------------------ the webhook's own name and picture (Discord shows them with every post)
    @property
    def picture(self):
        path = os.path.join(self.api.data_dir, "patchnotes_picture.png")
        return path if os.path.exists(path) else ""

    def set_look(self, name, picture, told):
        """A name and (a file) a picture of its own. told(problem or "")."""
        from .discord import _square_png
        name = " ".join(name.split())[:80]
        try:
            png = _square_png(picture) if picture else b""
        except OSError:
            told("That picture can't be read.")
            return
        self._look(name, png, told)

    def same_look(self, told):
        """The name and picture of the live message (Settings › Discord)."""
        discord = self.plugin.discord
        png = b""
        if discord.picture:
            try:
                with open(discord.picture, "rb") as f:
                    png = f.read()
            except OSError:
                pass
        name = discord.rule("name")
        if not name and not png:
            told("The live message has no name or picture of its own yet (Settings › Discord).")
            return
        self._look(name, png, told)

    def _look(self, name, png, told):
        link = self.link
        if not link:
            told(NOT_YET)
            return
        if not name and not png:
            told("Type a name or choose a picture first.")
            return

        def work():
            webhook.look(link, name, png)
            if png:
                os.makedirs(self.api.data_dir, exist_ok=True)
                with open(os.path.join(self.api.data_dir, "patchnotes_picture.png"), "wb") as f:
                    f.write(png)

        def over(answer, error):
            if error is None and name:
                self.saved["name"] = name
                self.plugin.save()
            told(str(error) if error else "")
        self.api.run_in_background(work, over)

    # ------------------------------------------------------------ how everything is now
    def now(self):
        """{part: {id: what it is}} of the parts that can be read now (Sound effects or Twitch may be off)."""
        plugin, found = self.plugin, {}
        player = plugin.rewards_list.player
        commands = {}
        if player is not None and hasattr(player, "sounds"):
            commands = {one["key"][6:]: one["name"] for one in player.standard() if one["key"].startswith("sound:")}
            found["sounds"] = {one["id"]: {"name": one["name"], "command": commands.get(one["id"], "")} for one in player.sounds()}
        found["own_commands"] = {one["id"]: {"name": one["name"], "on": bool(one["on"]),
                                             "text": hashlib.sha1(json.dumps(texts(one)).encode()).hexdigest()[:10]}
                                 for one in plugin.settings["commands"] if one.get("name")}
        if plugin.twitch is not None:
            found["commands"] = {one["id"]: {"name": one["name"], "on": bool(one["on"])}
                                 for one in plugin.standard.list if not one["key"].startswith("sound:") and one.get("name")}
        found["own_rewards"] = {one["id"]: {"name": one["name"], "on": bool(one["on"]), "price": one.get("price", 0), "bits": bool(one.get("bits"))}
                                for one in plugin.rewards_list.own if one.get("name")}
        if plugin.twitch is not None:
            found["rewards"] = {one["id"]: {"name": one["name"], "on": bool(one["on"]), "price": one.get("price") or 0, "bits": bool(one.get("bits"))}
                                for one in plugin.rewards_list.standard if one.get("name")}
        return found

    def check(self):
        """A part that could be read for the first time: how it is now is where the list starts."""
        notes, now = self.saved, self.now()
        new = {part: value for part, value in now.items() if part not in notes["base"]}
        if new:
            notes["base"].update(new)
            notes["since"] = notes["since"] or time.time()
            self.plugin.save()
        return now

    # ------------------------------------------------------------ the list
    def lines(self, now=None):
        """[(group, key, sign, words)] of what's different now: sign "+", "-" or "~". The user's own words aren't in it yet."""
        now = self.check() if now is None else now
        notes, found = self.saved, []
        for group, parts in PARTS.items():
            if not notes["collect"].get(group, True):
                continue
            for part in parts:
                if part in now and part in notes["base"]:
                    found += [(group, f"{part}:{iid}", sign, words) for iid, sign, words in self._different(part, notes["base"][part], now[part])]
        return found

    def _different(self, part, before, after):
        rows = []
        for iid, one in after.items():
            was = before.get(iid)
            if was is None:
                if one.get("on", True):
                    rows.append((iid, "+", self._new(part, one)))
                continue
            words = self._changed(part, was, one)
            if words:
                rows.append((iid, "~" if one.get("on", True) or not was.get("on", True) else "-", words))
        for iid, was in before.items():
            if iid not in after and was.get("on", True):
                rows.append((iid, "-", f"Removed: **{md(was['name'])}**"))
        return rows

    @staticmethod
    def _new(part, one):
        name = f"**{md(one['name'])}**"
        if part == "sounds":
            return f"New sound: {name}" + (f" ({md(one['command'])})" if one["command"] else "")
        if part in ("own_rewards", "rewards"):
            return f"New {'Power-up' if one['bits'] else 'reward'}: {name} ({price_of(one)})"
        return f"New: {name}"

    @staticmethod
    def _changed(part, was, one):
        """The words for what's different about one that was there already, or ""."""
        old, name = f"**{md(was['name'])}**", f"**{md(one['name'])}**"
        if was.get("on", True) and not one.get("on", True):
            return f"{old} is off for now"
        parts = []
        if was["name"] != one["name"]:
            parts.append(f"{old} is now {name}")
        if part == "sounds" and was["command"] != one["command"]:
            parts.append(f"command {md(one['command'])}" if one["command"] else "no command any more")
        if part == "own_commands" and was["text"] != one["text"]:
            parts.append("a new text")
        if part in ("own_rewards", "rewards") and (was["price"], was["bits"]) != (one["price"], one["bits"]):
            parts.append(f"{price_of(was)} → {price_of(one)}")
        if not was.get("on", True) and one.get("on", True):
            parts.append("back again")
        if not parts:
            return ""
        if was["name"] == one["name"]:
            return f"{name}: " + ", ".join(parts)
        return ", ".join(parts)

    def shown(self, now=None):
        """[(group, key, sign, words, off, own words)] as the list shows them: with the user's own words, and those left out.
        Edits of a line whose words changed since are forgotten."""
        notes, rows = self.saved, []
        lines = self.lines(now)
        edits = notes["edits"]
        for key in [key for key, edit in edits.items() if not any(k == key and words == edit["was"] for _, k, _, words in lines)]:
            del edits[key]
        for group, key, sign, words in lines:
            edit = edits.get(key, {})
            rows.append((group, key, sign, edit.get("text") or words, bool(edit.get("off")), bool(edit.get("text"))))
        return rows

    def edit(self, key, text=None, off=None):
        """Other words for a line (""/None: its own again), or leave it out (off)."""
        notes = self.saved
        words = next((words for _, k, _, words in self.lines() if k == key), None)
        if words is None:
            return
        edit = {**notes["edits"].get(key, {}), "was": words}
        if text is not None:
            text = " ".join(text.split())[:300]
            edit.pop("text", None) if not text or text == words else edit.update(text=text)
        if off is not None:
            edit.pop("off", None) if not off else edit.update(off=True)
        if set(edit) == {"was"}:
            notes["edits"].pop(key, None)
        else:
            notes["edits"][key] = edit
        self.plugin.save()

    def add_own(self, text):
        text = " ".join(text.split())[:300]
        if text:
            self.saved["own"].append(text)
            self.plugin.save()

    def change_own(self, index, text):
        own = self.saved["own"]
        if 0 <= index < len(own):
            text = " ".join(text.split())[:300]
            if text:
                own[index] = text
            else:
                del own[index]
            self.plugin.save()

    def count(self):
        """How many lines would be posted now."""
        return sum(not off for *_, off, _ in self.shown()) + len(self.saved["own"])

    def clear(self, now=None):
        """Start again from how everything is now (also after posting)."""
        notes, now = self.saved, self.now() if now is None else now
        notes["base"].update(now)
        notes.update(since=time.time(), edits={}, own=[])
        self.plugin.save()

    # ------------------------------------------------------------ posting
    def title(self):
        day = time.localtime()
        return self.saved["title"].replace("{date}", f"{day.tm_mday} {time.strftime('%b', day)}").replace(
            "{channel}", self.plugin.streamer or "")[:250] or "Patch notes"

    def messages(self, rows):
        """The bodies to post: one card each, the first with the title (more if it's too long for one)."""
        groups = {}
        for group, _key, sign, words, off, _own in rows:
            if not off:
                groups.setdefault(group, []).append({"+": "＋ ", "-": "－ ", "~": "✎ "}[sign] + words)
        if self.saved["own"]:
            groups["own"] = [md(text) for text in self.saved["own"]]
        blocks = [f"**{HEADS[group]}**\n" + "\n".join(groups[group]) for group in (*PARTS, "own") if group in groups]
        cards, text = [], ""
        for block in blocks:
            for piece in [block] if len(block) <= LONGEST else [block[i:i + LONGEST] for i in range(0, len(block), LONGEST)]:
                if text and len(text) + 2 + len(piece) > LONGEST:
                    cards.append(text)
                    text = ""
                text = (text + "\n\n" + piece) if text else piece
        if text:
            cards.append(text)
        since = time.localtime(self.saved["since"] or time.time())
        count = sum(len(lines) for lines in groups.values())
        bodies = []
        for n, card in enumerate(cards):
            embed = {"description": card, "color": PURPLE}
            if n == 0:
                embed["title"] = self.title()
            if n == len(cards) - 1:
                embed["footer"] = {"text": f"{count} change{'s' * (count != 1)} since {since.tm_mday} {time.strftime('%b', since)}"}
            bodies.append({"embeds": [embed], "allowed_mentions": {"parse": []}})
        return bodies

    def post(self, told):
        """Post the list, then start a new one. told(problem or "", posted count)."""
        link, now = self.link, self.now()
        rows = self.shown(now)
        count = sum(not off for *_, off, _ in rows) + len(self.saved["own"])
        if not link:
            told(NOT_YET, 0)
            return
        if not count:
            told("There's nothing to post yet.", 0)
            return
        bodies = self.messages(rows)

        def work():
            for body in bodies:
                webhook.post(link, body)

        def over(answer, error):
            self.problem = "" if error is None else str(error) or "It didn't work."
            if error is None:
                self.clear(now)
                self.saved["last"] = {"at": time.time(), "count": count}
                self.plugin.save()
                self.api.log(f"Patch notes: posted {count} line{'s' * (count != 1)} on Discord")
            else:
                self.api.log(f"Patch notes: {self.problem}")
            told(self.problem, count if error is None else 0)
        self.api.run_in_background(work, over)

    def test(self, told):
        link = self.link
        if not link:
            told(NOT_YET)
            return
        body = {"embeds": [{"title": "Patch notes", "description": "The patch notes will be posted here.", "color": PURPLE}],
                "allowed_mentions": {"parse": []}}
        self.api.run_in_background(lambda: webhook.post(link, body), lambda answer, error: told(str(error) if error else "Sent."))
