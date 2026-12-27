"""The list of commands on Discord (Commands › On Discord, commandlistpage.py): every command that's on, grouped, as cards in one
message (or a few, if it's long) that the webhook posts once and then changes when the commands change, so it stays the same
message. !commands sends viewers there (see streamcommands.py).

settings["command_list"]: what's different from RULES: own_hook (its own webhook instead of the live message's), auto (change it on
Discord by itself), mods (also the commands for mods), left_out (ids of commands that aren't in it), title, posted (see posted()),
invite (the user's own invite link to their Discord: {link} of !commands, as a webhook can't make one), mods_hook (with mods: the
commands for mods are a list of their own, with another webhook, such as for a channel only mods see; then they're not in the
first list), mods_title and posted_mods (as posted, of that list).

Most methods take part: LIST (the list for everybody) or MODS (the list for mods, when mods_hook).
"""

import hashlib
import json
import os
import re
import types

from . import outlet, secret, webhook
from .actions import texts
from .commands import games

RULES = {"own_hook": False, "auto": True, "mods": False, "left_out": [], "title": "Commands", "posted": {}, "invite": "",
         "mods_hook": False, "mods_title": "Commands for mods", "posted_mods": {}}
LIST, MODS = "list", "mods"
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
        self._mods_file = os.path.join(self.api.data_dir, "command_list_mods_webhook.bin")
        self._link = self._mods_link = None
        self._busy = set()              # (parts)
        self._failed = {}               # part: the list that couldn't be changed by itself: not again until it's another one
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

    @property
    def mods_link(self):
        if self._mods_link is None:
            self._mods_link = secret.load(self._mods_file)
        return self._mods_link

    def set_own_link(self, link, part=LIST):
        """Returns why it can't be this one, or ""."""
        link = link.strip()
        if link and not webhook.DISCORD.fullmatch(link):
            return webhook.problem(link) or "That's not the link of a Discord webhook. Copy it there with “Copy Webhook URL”."
        if part == MODS and link and link in (self.own_link if self.rule("own_hook") else "", self.plugin.discord.link):
            return "That's the webhook of the list for everybody: the list for mods needs another one (in a channel only mods see)."
        if part == MODS and link != self.mods_link:
            self._mods_link = link
            secret.save(self._mods_file, link, self.api.log)
        elif part == LIST and link != self.own_link:
            self._link = link
            secret.save(self._file, link, self.api.log)
        return ""

    def apart(self):
        """Are the commands for mods a list of their own?"""
        return bool(self.rule("mods") and self.rule("mods_hook"))

    def parts(self):
        return (LIST, MODS) if self.apart() else (LIST,)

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

    def where(self, part=LIST):
        """The webhook, or the Discord bot's channel for the list (the list for mods stays on its own webhook: it's for mods only)."""
        return outlet.target(self.plugin, "commandlist", self.link(part)) if part == LIST else self.link(part)

    def link(self, part=LIST):
        """The webhook that the list is posted with."""
        if part == MODS:
            return self.mods_link if self.apart() else ""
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

    def shown(self, part=LIST):
        """Those that are in the list on Discord."""
        left_out, mods, apart = set(self.rule("left_out")), self.rule("mods"), self.apart()
        if part == MODS:
            return [one for one in self.commands() if one[1] not in left_out and one[0] == "mods"] if apart else []
        return [one for one in self.commands() if one[1] not in left_out and (mods and not apart or one[0] != "mods")]

    def cards(self, part=LIST):
        """The cards of the list: one per group, longer ones in parts."""
        cards, shown = [], self.shown(part)
        for group in ORDER:
            lines = [f"**{webhook.plain(name)}**  {webhook.plain(about)}" + (f"  *({webhook.plain(note)})*" if note else "")
                     for kind, _, name, about, note in shown if kind == group]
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

    def title(self, part=LIST):
        if part == MODS:
            return self.rule("mods_title").strip() or RULES["mods_title"]
        return self.rule("title").strip() or RULES["title"]

    def bodies(self, part=LIST):
        """The messages: the title above the first, and as many cards in each as Discord takes."""
        messages, now = [], []
        empty = {"title": NAMES[MODS if part == MODS else "own"], "description": "No commands yet.", "color": COLORS[MODS if part == MODS else "own"]}
        for card in self.cards(part) or [empty]:
            size = len(card["title"]) + len(card["description"])
            if now and (len(now) >= CARDS or sum(len(c["title"]) + len(c["description"]) for c in now) + size > MESSAGE):
                messages.append(now)
                now = []
            now.append(card)
        messages.append(now)
        title = webhook.plain(self.title(part))
        return [{"content": f"## {title}" if not n else "", "embeds": cards, "allowed_mentions": {"parse": []}}
                for n, cards in enumerate(messages)]

    @staticmethod
    def _hash(bodies):
        return hashlib.sha1(json.dumps(bodies, sort_keys=True).encode()).hexdigest()[:16]

    # ------------------------------------------------------------ on Discord
    def posted(self, part=LIST):
        """{"messages": [ids], "thread": id of its thread (a forum channel) or "", "link": of the first message, "hash", "hook"}, or {}."""
        return self.rule("posted_mods" if part == MODS else "posted")

    def changed_since(self, part=LIST):
        """Is the list on Discord older than the commands?"""
        posted = self.posted(part)
        return bool(posted) and posted.get("hash") != self._hash(self.bodies(part))

    def failed(self, part=LIST):
        """Did changing this list by itself not work? (Then it isn't tried again until the list is another one.)"""
        return bool(self._failed.get(part)) and self._failed[part] == self._hash(self.bodies(part))

    def post(self, told, again=False, part=LIST):
        """Post the list, or change the one that's there. again: post a new one (the old one stays). told(problem or "")."""
        link = self.where(part)
        if not link:
            told("There's no webhook yet." if part == LIST else "The list for mods has no webhook yet.")
            return
        if part in self._busy:
            told("It's being sent already.")
            return
        bodies, before = self.bodies(part), {} if again else self.posted(part)
        if before.get("hook") != self._hash([link]):
            before = {}                 # (another webhook can't change the old one)
        title = self.title(part)
        self._busy.add(part)

        def over(posted, error):
            self._busy.discard(part)
            if error is None:
                self._failed.pop(part, None)
                first = not self.posted(part)
                self.change_rule("posted_mods" if part == MODS else "posted", {**posted, "hash": self._hash(bodies), "hook": self._hash([link])})
                self.api.log(f"the commands{' for mods' if part == MODS else ''} on Discord: {'posted' if not before else 'changed'}")
                if first and part == LIST:
                    self.plugin.ours.first_list()
                    if self.changed_since():        # (!commands is in it now too)
                        self.post(lambda problem: told(problem))
                        return
                    if self.apart() and self.changed_since(MODS):
                        self.post(lambda problem: None, part=MODS)
            told(str(error) if error else "")
        named = self.plugin.webhooks.username("list") if part == LIST else {}
        self.api.run_in_background(lambda: self._send(link, bodies, before, title, named), over)

    @staticmethod
    def _send(link, bodies, before, title, named=None):
        """(In the background.) Change the messages that are there, post the ones that are new, take away those left over."""
        thread, ids = before.get("thread", ""), list(before.get("messages", []))
        there = outlet.in_thread(link, thread) if thread else link
        kept, first = [], None
        for n, body in enumerate(bodies):
            if n < len(ids):
                try:
                    outlet.edit(there, ids[n], body)
                    kept.append(ids[n])
                    continue
                except OSError as exc:
                    gone = "isn't there any more" in str(exc) and "webhook" not in str(exc) or \
                        any(code in str(exc) for code in ("(10003)", "(10008)"))     # (its thread, or the message, was taken away)
                    if not gone:
                        raise
                    if n == 0:          # (the first was taken away on Discord: all of it anew)
                        return CommandList._send(link, bodies, {}, title, named)
                    ids = ids[:n]
            body = {**body, **(named or {})}         # (a name of its own, for a new message: a change keeps the name it had)
            if thread:
                answer = outlet.answer(there, body)
            else:
                try:
                    answer = outlet.answer(link, body)
                except webhook.Forum:
                    answer = outlet.answer(link, {**body, "thread_name": title[:100]})
                    thread = str(answer.get("channel_id") or "")
                    there = outlet.in_thread(link, thread)
            kept.append(str(answer.get("id") or ""))
            first = first or answer
        for gone in ids[len(bodies):]:
            try:
                outlet.remove(there, gone)
            except OSError:
                pass
        link_to = before.get("link", "")
        if first is not None and not link_to:
            guild = str(outlet.about(link).get("guild_id") or "")
            channel = str(first.get("channel_id") or thread)
            link_to = f"https://discord.com/channels/{guild}/{channel}/{kept[0]}" if guild and channel else ""
        return {"messages": kept, "thread": thread, "link": link_to}

    def _step(self):
        self.api.after(STEP, self._step)
        if not self.rule("auto"):
            return
        for part in self.parts():
            if part not in self._busy and self.where(part) and self.changed_since(part) and not self.failed(part):
                self._post_by_itself(part)

    def _post_by_itself(self, part):
        now = self._hash(self.bodies(part))

        def told(problem):
            if problem:
                self._failed[part] = now
                self.api.log(f"the commands{' for mods' if part == MODS else ''} on Discord weren't changed: {problem}")
        self.post(told, part=part)

    def same_look(self, told, part=LIST):
        """Put the name and picture of the live message (Settings › Discord) on the own webhook too."""
        link = self.mods_link if part == MODS else self.own_link
        self.plugin.schedule.same_look.__func__(types.SimpleNamespace(plugin=self.plugin, api=self.api, own_link=link), told)
