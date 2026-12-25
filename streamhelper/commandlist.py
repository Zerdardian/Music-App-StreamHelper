"""The list of commands on Discord (Commands › On Discord, commandlistpage.py): every command that's on, grouped, as cards in one
message (or a few, if it's long) that the webhook posts once and then changes when the commands change, so it stays the same
message. !commands sends viewers there (see streamcommands.py).

settings["command_list"]: what's different from RULES: own_hook (its own webhook instead of the live message's), auto (change it on
Discord by itself), mods (also the commands for mods), left_out (ids of commands that aren't in it), title, posted (see posted()),
invite (the user's own invite link to their Discord: {link} of !commands, as a webhook can't make one).
"""

import hashlib
import json
import os
import re

from . import secret, webhook
from .actions import texts
from .commands import games

RULES = {"own_hook": False, "auto": True, "mods": False, "left_out": [], "title": "Commands", "posted": {}, "invite": ""}
STEP = 30 * 1000                # ms between two looks: has the list changed?
CARDS, CARD, MESSAGE = 10, 3800, 5800       # (Discord: 10 cards a message, 4096 characters in one, 6000 in a message)
COLORS = {"own": 0x5B9BFF, "twitch": 0x57C98A, "soundeffects": 0xFF6BA9, "stream": 0x9B7FE0, "league": 0xC8A24B, "mods": 0xE0A030}
NAMES = {"own": "My commands", "twitch": "Music", "soundeffects": "Sound effects", "stream": "Stream", "league": "League of Legends",
         "mods": "For mods"}
ORDER = tuple(NAMES)
FOR_MODS = ("mods", "me")
WHO = {"subs": "subs, VIPs and mods", "vips": "VIPs and mods"}
WORD = re.compile(r"\{[^{}]*\}")
INVITE = re.compile(r"(?:https?://)?(?:www\.)?(?:discord\.gg|discord(?:app)?\.com/invite)/[\w-]+/?", re.I)


def about_own(item):
    """What one of the user's own commands does, in a few words: its first text, or what happens."""
    lines = [line for line in texts(item) if line.strip()]
    if lines:
        text = " ".join(WORD.sub("…", lines[0]).split())
        return text if len(text) <= 90 else text[:88].rstrip() + "…"
    kinds = {action["do"] for action in item["do"]}
    return "Plays a sound" if "sound" in kinds else "Shows something on stream" if kinds & {"alert", "effect", "source"} else \
        "Does something on stream"


class CommandList:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self._file = os.path.join(self.api.data_dir, "command_list_webhook.bin")
        self._link = None
        self._busy = False
        self._failed = ""               # (the list that couldn't be changed by itself: not again until it's another one)
        self.api.after(STEP, self._step)

    # ------------------------------------------------------------ the settings
    def rule(self, name):
        value = self.plugin.settings.setdefault("command_list", {}).get(name, RULES[name])
        return list(value) if isinstance(value, list) else dict(value) if isinstance(value, dict) else value

    def change_rule(self, name, value):
        self.plugin.settings.setdefault("command_list", {})[name] = value
        self.plugin.changed()

    @property
    def own_link(self):
        if self._link is None:
            self._link = secret.load(self._file)
        return self._link

    def set_own_link(self, link):
        """Returns why it can't be this one, or ""."""
        link = link.strip()
        if link and not webhook.DISCORD.fullmatch(link):
            return webhook.problem(link) or "That's not the link of a Discord webhook. Copy it there with “Copy Webhook URL”."
        if link != self.own_link:
            self._link = link
            secret.save(self._file, link, self.api.log)
        return ""

    def set_invite(self, link):
        """Returns why it can't be this one, or ""."""
        link = link.strip()
        if link and not INVITE.fullmatch(link):
            return "That's not an invite link: make one in Discord (Invite People › Edit invite link: Never expire), such as discord.gg/abc."
        if link and not link.lower().startswith("http"):
            link = "https://" + link
        if link != self.rule("invite"):
            self.change_rule("invite", link)
        return ""

    def words(self):
        """For !commands: link (the invite, or else the message) and message (the list itself)."""
        message = self.posted().get("link", "")
        return {"link": self.rule("invite") or message, "message": message}

    def link(self):
        """The webhook that the list is posted with."""
        return self.own_link if self.rule("own_hook") else self.plugin.discord.link

    # ------------------------------------------------------------ what's in it
    def commands(self):
        """[(group, id, name, what it does, a note such as “subs, VIPs and mods”)] of every command that's on, also those left out
        (see left_out)."""
        found = []
        for one in self.plugin.standard.list:
            if not one["on"] or not one.get("name"):
                continue
            group = "mods" if one.get("group") == "mods" or one["who"] in FOR_MODS else \
                "twitch" if one.get("group") == "songs" or one["owner"] == "twitch" else \
                "league" if one["owner"] == "streamhelper" and one["about"].startswith("League") else \
                "soundeffects" if one["owner"] == "soundeffects" else "stream"
            found.append((group, one["id"], one["name"], one["about"].removeprefix("League: "), WHO.get(one["who"], "")))
        for item in self.plugin.settings["commands"]:
            if not item["on"]:
                continue
            note = ", ".join(part for part in (WHO.get(item["who"], ""), *(f"while playing {game}" for game in games(item))) if part)
            found.append(("mods" if item["who"] in FOR_MODS else "own", item["id"], item["name"], about_own(item), note))
        return sorted(found, key=lambda one: (ORDER.index(one[0]), one[2].casefold()))

    def shown(self):
        """Those that are in the list on Discord."""
        left_out, mods = set(self.rule("left_out")), self.rule("mods")
        return [one for one in self.commands() if one[1] not in left_out and (mods or one[0] != "mods")]

    def cards(self):
        """The cards of the list: one per group, longer ones in parts."""
        cards = []
        for group in ORDER:
            lines = [f"**{webhook.plain(name)}**  {webhook.plain(about)}" + (f"  *({webhook.plain(note)})*" if note else "")
                     for kind, _, name, about, note in self.shown() if kind == group]
            part = []
            for line in lines + [None]:
                if line is None or sum(len(one) + 1 for one in part) + len(line) > CARD:
                    if part:
                        cards.append({"title": NAMES[group] + (" (more)" if any(c["title"].startswith(NAMES[group]) for c in cards) else ""),
                                      "description": "\n".join(part), "color": COLORS[group]})
                    part = []
                if line is not None:
                    part.append(line)
        return cards

    def bodies(self):
        """The messages: the title above the first, and as many cards in each as Discord takes."""
        messages, now = [], []
        for card in self.cards() or [{"title": NAMES["own"], "description": "No commands yet.", "color": COLORS["own"]}]:
            size = len(card["title"]) + len(card["description"])
            if now and (len(now) >= CARDS or sum(len(c["title"]) + len(c["description"]) for c in now) + size > MESSAGE):
                messages.append(now)
                now = []
            now.append(card)
        messages.append(now)
        title = webhook.plain(self.rule("title").strip() or RULES["title"])
        return [{"content": f"## {title}" if not n else "", "embeds": cards, "allowed_mentions": {"parse": []}}
                for n, cards in enumerate(messages)]

    @staticmethod
    def _hash(bodies):
        return hashlib.sha1(json.dumps(bodies, sort_keys=True).encode()).hexdigest()[:16]

    # ------------------------------------------------------------ on Discord
    def posted(self):
        """{"messages": [ids], "thread": id of its thread (a forum channel) or "", "link": of the first message, "hash", "hook"}, or {}."""
        return self.rule("posted")

    def changed_since(self):
        """Is the list on Discord older than the commands?"""
        posted = self.posted()
        return bool(posted) and posted.get("hash") != self._hash(self.bodies())

    def failed(self):
        """Did changing this list by itself not work? (Then it isn't tried again until the list is another one.)"""
        return bool(self._failed) and self._failed == self._hash(self.bodies())

    def post(self, told, again=False):
        """Post the list, or change the one that's there. again: post a new one (the old one stays). told(problem or "")."""
        link = self.link()
        if not link:
            told("There's no webhook yet.")
            return
        if self._busy:
            told("It's being sent already.")
            return
        bodies, before = self.bodies(), {} if again else self.posted()
        if before.get("hook") != self._hash([link]):
            before = {}                 # (another webhook can't change the old one)
        title = self.rule("title").strip() or RULES["title"]
        self._busy = True

        def over(posted, error):
            self._busy = False
            if error is None:
                self._failed = ""
                first = not self.posted()
                self.change_rule("posted", {**posted, "hash": self._hash(bodies), "hook": self._hash([link])})
                self.api.log(f"the commands on Discord: {'posted' if not before else 'changed'}")
                if first:
                    self.plugin.ours.first_list()
                    if self.changed_since():        # (!commands is in it now too)
                        self.post(lambda problem: told(problem))
                        return
            told(str(error) if error else "")
        self.api.run_in_background(lambda: self._send(link, bodies, before, title), over)

    @staticmethod
    def _send(link, bodies, before, title):
        """(In the background.) Change the messages that are there, post the ones that are new, take away those left over."""
        thread, ids = before.get("thread", ""), list(before.get("messages", []))
        there = webhook.in_thread(link, thread) if thread else link
        kept, first = [], None
        for n, body in enumerate(bodies):
            if n < len(ids):
                try:
                    webhook.edit(there, ids[n], body)
                    kept.append(ids[n])
                    continue
                except OSError as exc:
                    gone = "isn't there any more" in str(exc) and "webhook" not in str(exc) or \
                        any(code in str(exc) for code in ("(10003)", "(10008)"))     # (its thread, or the message, was taken away)
                    if not gone:
                        raise
                    if n == 0:          # (the first was taken away on Discord: all of it anew)
                        return CommandList._send(link, bodies, {}, title)
                    ids = ids[:n]
            if thread:
                answer = webhook.answer(there, body)
            else:
                try:
                    answer = webhook.answer(link, body)
                except webhook.Forum:
                    answer = webhook.answer(link, {**body, "thread_name": title[:100]})
                    thread = str(answer.get("channel_id") or "")
                    there = webhook.in_thread(link, thread)
            kept.append(str(answer.get("id") or ""))
            first = first or answer
        for gone in ids[len(bodies):]:
            try:
                webhook.remove(there, gone)
            except OSError:
                pass
        link_to = before.get("link", "")
        if first is not None and not link_to:
            guild = str(webhook.about(link).get("guild_id") or "")
            channel = str(first.get("channel_id") or thread)
            link_to = f"https://discord.com/channels/{guild}/{channel}/{kept[0]}" if guild and channel else ""
        return {"messages": kept, "thread": thread, "link": link_to}

    def _step(self):
        self.api.after(STEP, self._step)
        if self.rule("auto") and not self._busy and self.link() and self.changed_since() and self._hash(self.bodies()) != self._failed:
            now = self._hash(self.bodies())

            def told(problem):
                if problem:
                    self._failed = now
                    self.api.log(f"the commands on Discord weren't changed: {problem}")
            self.post(told)

    def same_look(self, told):
        """Put the name and picture of the live message (Settings › Discord) on the own webhook too."""
        self.plugin.schedule.same_look.__func__(self, told)
