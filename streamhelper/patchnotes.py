"""Patch notes on Discord: what's new, gone or changed in the sounds (of Sound effects), the chat commands and the rewards, collected
in a list that the user looks over and posts in one go (Settings › Patch notes, patchnotespage.py), with a webhook of its own.

Nothing is kept per change. At the last post (or the first time) a picture is taken of how everything was ("base"); the list is what's
different from that now. So a sound that's added and removed again before posting isn't in it, two renames are one line, and what's
changed back isn't there any more. The user can change the words of a line or leave it out ("edits": {key: {"was": the words it had
then, "text" or "off"}}: forgotten when that line's words aren't the same any more) and add lines of their own ("own").
A line can have a note ("notes": {key: words}), and lines can go in other sections, also of the user's own ("sections", see
sections()); both are forgotten when the line goes away, and kept when it gets other words. In a forum channel, a post starts a
thread (_send).

The settings are in "patch_notes": base ({part: {id: what it was}}, a part only once it could be read), since (when that was), edits,
own ([{"id", "text"}]), notes, sections, made (ids given out), title (the standard one), once (this time's title, "" for the
standard: back to that after posting), ping (one of PING), role (its id, for "role"), collect ({"sounds", "commands", "rewards"}: True/False), last ({"at", "count", "thread"} of the last post), name (put on the webhook).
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
PING = {"": "Nobody", "everyone": "@everyone", "here": "@here", "role": "A role…"}       # who a post pings (only its first message)
ROLE = re.compile(r"\d{5,25}")
PURPLE = 0x9B7FE0
LONGEST = 3900                  # characters in one card (Discord takes 4096)
NOT_YET = "Paste the link of a Discord webhook first."
MARKS = re.compile(r"([\\*_~`|])")
CHANNEL = re.compile(r"(<#\d+>)")      # a link to a channel: Discord shows it as #name, and nobody is called


def md(text):
    """A name as it is, not as Discord's bold or strikethrough or a quote, and not calling anybody. <#channel> stays a link."""
    text = "".join(part if CHANNEL.fullmatch(part) else MARKS.sub(r"\\\1", part) for part in CHANNEL.split(str(text)))
    return webhook.plain(re.sub(r"(?m)^(\s*)>", r"\1\\>", text))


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
        for key, value in (("base", {}), ("since", 0), ("edits", {}), ("own", []), ("notes", {}), ("sections", []), ("title", TITLE), ("once", ""), ("ping", ""), ("role", ""),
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
        Edits of a line whose words changed since are forgotten (only of parts that can be read now: Twitch may be off)."""
        now = self.check() if now is None else now
        notes, rows = self.saved, []
        lines = self.lines(now)
        edits, readable = notes["edits"], self._readable(now)
        for key in [key for key, edit in edits.items() if key.split(":")[0] in readable
                    and not any(k == key and words == edit["was"] for _, k, _, words in lines)]:
            del edits[key]
        for group, key, sign, words in lines:
            edit = edits.get(key, {})
            rows.append((group, key, sign, edit.get("text") or words, bool(edit.get("off")), bool(edit.get("text"))))
        return rows

    def _readable(self, now):
        """The parts whose lines are all known now: what's not among them is really gone."""
        notes = self.saved
        return {part for group, parts in PARTS.items() if notes["collect"].get(group, True)
                for part in parts if part in now and part in notes["base"]}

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

    # ------------------------------------------------------------ lines of the user's own
    def _own(self):
        """[{"id", "text"}] (it was a list of words before 1.10.0)."""
        own = self.saved["own"]
        for n, one in enumerate(own):
            if isinstance(one, str):
                own[n] = {"id": self._new_id("o"), "text": one}
        return own

    def _new_id(self, start):
        notes = self.saved
        notes["made"] = notes.get("made", 0) + 1
        return f"{start}{notes['made']}"

    def add_own(self, text):
        text = " ".join(text.split())[:300]
        if text:
            self._own().append({"id": self._new_id("o"), "text": text})
            self.plugin.save()

    def change_own(self, key, text):
        """key: "own:<id>". Empty text: remove it (and its note)."""
        own = self._own()
        one = next((one for one in own if f"own:{one['id']}" == key), None)
        if one is None:
            return
        text = " ".join(text.split())[:300]
        if text:
            one["text"] = text
        else:
            own.remove(one)
            self.saved["notes"].pop(key, None)
        self.plugin.save()

    # ------------------------------------------------------------ notes under lines
    def note(self, key, text):
        """A note under a line ("": none). It goes when its line goes, and stays when the line gets other words."""
        text = " ".join(text.split())[:300]
        notes = self.saved["notes"]
        if text:
            notes[key] = text
        elif key in notes:
            del notes[key]
        else:
            return
        self.plugin.save()

    # ------------------------------------------------------------ sections, and where the lines are
    def sections(self):
        """[{"id", "name" (only if it has another), "keys", "mine" (a section of the user's own)}] in their order."""
        sections = self.saved["sections"]
        for group in (*PARTS, "own"):
            if not any(one["id"] == group for one in sections):
                sections.append({"id": group, "keys": []})
        return sections

    @staticmethod
    def name_of(section):
        return section.get("name") or HEADS.get(section["id"], "")

    def layout(self, now=None):
        """[(section, [line])] as it's posted, in order; line: {"key", "group", "sign", "words", "off", "mine", "note"}.
        A line goes where the user put it, or else at the bottom of its own section. Where and notes of lines that are gone
        are forgotten."""
        now = self.check() if now is None else now
        notes = self.saved
        found = {key: {"key": key, "group": group, "sign": sign, "words": words, "off": off, "mine": mine}
                 for group, key, sign, words, off, mine in self.shown(now)}
        for one in self._own():
            key = f"own:{one['id']}"
            found[key] = {"key": key, "group": "own", "sign": "own", "words": one["text"], "off": False, "mine": False}
        readable = self._readable(now) | {"own"}
        gone = lambda key: key not in found and key.split(":")[0] in readable
        sections, changed, placed, out = self.sections(), False, set(), []
        for section in sections:
            keep = [key for key in section["keys"] if not gone(key)]
            if keep != section["keys"]:
                section["keys"], changed = keep, True
            shown = [key for key in keep if key in found and key not in placed]
            placed.update(shown)
            out.append((section, shown))
        own = {section["id"]: shown for section, shown in out}
        for key, line in found.items():
            if key not in placed:
                own[line["group"]].append(key)
        for key in [key for key in notes["notes"] if gone(key)]:
            del notes["notes"][key]
            changed = True
        if changed:
            self.plugin.save()
        return [(section, [{**found[key], "note": notes["notes"].get(key, "")} for key in shown]) for section, shown in out]

    def add_section(self, name):
        name = " ".join(name.split())[:60]
        if not name:
            return None
        section = {"id": self._new_id("s"), "name": name, "keys": [], "mine": True}
        self.sections().insert(0, section)
        self.plugin.save()
        return section["id"]

    def rename_section(self, sid, name):
        """Another name; empty: a section of the user's own keeps its name, one of the standard ones gets its own back."""
        section = next((one for one in self.sections() if one["id"] == sid), None)
        name = " ".join(name.split())[:60]
        if section is None or (not name and section.get("mine")):
            return
        section.pop("name", None) if not name or name == HEADS.get(sid) else section.update(name=name)
        self.plugin.save()

    def remove_section(self, sid):
        """Only one of the user's own: its lines go back to their own sections."""
        sections = self.sections()
        section = next((one for one in sections if one["id"] == sid and one.get("mine")), None)
        if section is not None:
            sections.remove(section)
            self.plugin.save()

    def move(self, key, sid, index):
        """Put a line in a section, as the index-th line there (as it's shown, without the line itself)."""
        layout = self.layout()
        if not any(line["key"] == key for _, lines in layout for line in lines):
            return
        for section, lines in layout:
            keys = [line["key"] for line in lines if line["key"] != key]
            if section["id"] == sid:
                keys.insert(max(0, min(index, len(keys))), key)
            section["keys"] = keys
        self.plugin.save()

    def move_section(self, sid, index):
        sections = self.sections()
        section = next((one for one in sections if one["id"] == sid), None)
        if section is not None:
            sections.remove(section)
            sections.insert(max(0, min(index, len(sections))), section)
            self.plugin.save()

    def standard_order(self):
        """Every line back in its own section, and those in their order; the user's own sections stay (empty), at the end."""
        sections = self.sections()
        for section in sections:
            section["keys"] = []
        standard = {one["id"]: one for one in sections if not one.get("mine")}
        sections[:] = [standard[group] for group in (*PARTS, "own")] + [one for one in sections if one.get("mine")]
        self.plugin.save()

    def count(self, layout=None):
        """How many lines would be posted now."""
        return sum(not line["off"] for _, lines in (layout or self.layout()) for line in lines)

    def clear(self, now=None):
        """Start again from how everything is now (also after posting). The sections stay, empty."""
        notes, now = self.saved, self.now() if now is None else now
        notes["base"].update(now)
        notes.update(since=time.time(), edits={}, own=[], notes={})
        for section in self.sections():
            section["keys"] = []
        self.plugin.save()

    # ------------------------------------------------------------ posting
    def standard_title(self):
        return self._fill_title(self.saved["title"])

    def title(self):
        """This time's title (see set_once), else the standard one."""
        return self._fill_title(self.saved["once"]) if self.saved["once"].strip() else self.standard_title()

    def set_once(self, text):
        """The title of the next post only ("", or the standard one: the standard)."""
        text = " ".join(str(text).split())[:250]
        once = "" if not text or text == self.standard_title() else text
        if once != self.saved["once"]:
            self.saved["once"] = once
            self.plugin.save()

    # ------------------------------------------------------------ who a post pings
    def ping(self):
        """(What goes before it in the message, allowed_mentions): only what was chosen can ping."""
        notes = self.saved
        if notes["ping"] in ("everyone", "here"):
            return "@" + notes["ping"], {"parse": ["everyone"]}
        if notes["ping"] == "role" and ROLE.fullmatch(notes["role"]):
            return f"<@&{notes['role']}>", {"parse": [], "roles": [notes["role"]]}
        return "", {"parse": []}

    def ping_name(self):
        """Who gets pinged, for the question before posting."""
        notes = self.saved
        if notes["ping"] in ("everyone", "here"):
            return "@" + notes["ping"] + " gets pinged."
        if notes["ping"] == "role" and ROLE.fullmatch(notes["role"]):
            return f"The role with the id {notes['role']} gets pinged."
        return "Nobody gets pinged."

    def set_ping(self, ping, role=""):
        """Returns why it can't be this, or ""."""
        role = str(role).strip().lstrip("<@&").rstrip(">")
        if ping == "role" and not ROLE.fullmatch(role):
            return "Paste the id of the role: only digits (in Discord: Server Settings › Roles, right-click the role › Copy Role ID)."
        self.saved.update(ping=ping if ping in PING else "", role=role if ping == "role" else self.saved["role"])
        self.plugin.save()
        return ""

    def _fill_title(self, title):
        day = time.localtime()
        return title.replace("{date}", f"{day.tm_mday} {time.strftime('%b', day)}").replace(
            "{channel}", self.plugin.streamer or "")[:250] or "Patch notes"

    def messages(self, layout):
        """The bodies to post: one card each, the first with the title (more if it's too long for one)."""
        blocks, count = [], 0
        for section, lines in layout:
            said = []
            for line in lines:
                if line["off"]:
                    continue
                words = md(line["words"]) if line["sign"] == "own" else line["words"]
                said.append({"+": "＋ ", "-": "－ ", "~": "✎ ", "own": ""}[line["sign"]] + words +
                            (f"\n　↳ *{md(line['note'])}*" if line["note"] else ""))
            if said:
                count += len(said)
                blocks.append(f"**{md(self.name_of(section))}**\n" + "\n".join(said))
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
        bodies, (call, allowed) = [], self.ping()
        for n, card in enumerate(cards):
            embed = {"description": card, "color": PURPLE}
            if n == 0:
                embed["title"] = self.title()
            if n == len(cards) - 1:
                embed["footer"] = {"text": f"{count} change{'s' * (count != 1)} since {since.tm_mday} {time.strftime('%b', since)}"}
            body = {"embeds": [embed], "allowed_mentions": {"parse": []}}
            if n == 0 and call:            # (only the first one pings; in a forum, it starts the thread)
                body.update(content=call, allowed_mentions=allowed)
            bodies.append(body)
        return bodies

    @staticmethod
    def _send(link, bodies, name):
        """(In the background.) Post them one after the other. In a forum channel the first starts a thread called name, and the
        others go in it. Returns whether it became a thread."""
        thread = ""
        for body in bodies:
            if thread:
                webhook.post(webhook.in_thread(link, thread), body)
                continue
            try:
                webhook.post(link, body)
            except webhook.Forum:
                answer = webhook.answer(link, {**body, "thread_name": name[:100]})
                thread = str(answer.get("channel_id") or answer.get("id") or "")
                if not thread:
                    break
        return bool(thread)

    def post(self, told):
        """Post the list, then start a new one. told(problem or "", posted count)."""
        link, now = self.link, self.now()
        layout = self.layout(now)
        count = self.count(layout)
        if not link:
            told(NOT_YET, 0)
            return
        if not count:
            told("There's nothing to post yet.", 0)
            return
        bodies, name = self.messages(layout), self.title()

        def over(thread, error):
            self.problem = "" if error is None else str(error) or "It didn't work."
            if error is None:
                self.clear(now)
                self.saved["once"] = ""
                self.saved["last"] = {"at": time.time(), "count": count, "thread": bool(thread)}
                self.plugin.save()
                self.api.log(f"Patch notes: posted {count} line{'s' * (count != 1)} on Discord" + (" as a new thread" if thread else ""))
            else:
                self.api.log(f"Patch notes: {self.problem}")
            told(self.problem, count if error is None else 0)
        self.api.run_in_background(lambda: self._send(link, bodies, name), over)

    def test(self, told):
        link = self.link
        if not link:
            told(NOT_YET)
            return
        body = {"embeds": [{"title": "Patch notes", "description": "The patch notes will be posted here.", "color": PURPLE}],
                "allowed_mentions": {"parse": []}}
        self.api.run_in_background(lambda: self._send(link, [body], "Patch notes (a test)"), lambda thread, error: told(
            str(error) if error else "Sent, as a new thread: it's a forum channel." if thread else "Sent."))
