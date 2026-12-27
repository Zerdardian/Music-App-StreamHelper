"""The moderator log on Discord (Moderation › Log on Discord, modlogpage.py): through a webhook, such as in a channel only mods see, a
card for each change to the own commands, for !title and !game in chat (old → new, and who), (new, changed, removed; who did it, if it was !addcom, !editcom or !delcom in chat), for
what Stream helper's moderation did (its rules, the Moderation tool, the chat in the player: moderation.py's log), and for what
mods did on Twitch itself (bans, timeouts, deleted messages, warnings, chat modes, VIPs and mods, blocked words, unban requests: the
alert "moderate" of the plugin Twitch 1.12.0, see mod_of in its chat.py). What Stream helper did itself and Twitch tells again is in
it once. Cards wait a few seconds and go together, at most 10 in a message.

settings["discord_mod_log"]: what's different from RULES. Its own webhook link is kept encrypted (modlog_webhook.bin), or it uses the one
of the list of commands for mods (commandlist.py)."""

import os
import time
import types
from datetime import datetime, timezone

from . import outlet, secret, webhook

RULES = {"on": False, "hook": "own", "commands": True, "stream": True, "ours": True, "twitch": True, "practice": False, "thread": {}}
THREAD = "Moderator log"           # (the name of its post, in a forum channel)
HOOKS = {"own": "Its own webhook", "mods": "The webhook of the list for mods (Commands › On Discord)"}
STEP = 5 * 1000                 # ms between two looks
SETTLE = 3                      # seconds before an entry of moderation.py is sent (so whether it worked is known)
SAME = 30                       # seconds: what Twitch tells of something Stream helper did itself
CARDS = 10                      # (Discord: 10 cards in a message)
MOST_WAITING = 50
BLUE, ORANGE, RED, GREEN, PURPLE, GREY = 0x5B9BFF, 0xE0A030, 0xE05A5A, 0x57C98A, 0x9B7FE0, 0x8A8F98
SCOPES = ("moderator:read:blocked_terms", "moderator:read:chat_settings", "moderator:read:unban_requests", "moderator:read:banned_users",
          "moderator:read:chat_messages", "moderator:read:warnings", "moderator:read:moderators", "moderator:read:vips")
WHO = {"all": "everybody", "everybody": "everybody", "subs": "subs, VIPs and mods", "vips": "VIPs and mods", "mods": "mods", "me": "only you"}
# moderation.py's log: what → (title, colour, group for SAME)
OURS = {"deleted": ("🗑️ Message deleted", ORANGE, "delete"), "warned": ("⚠️ Warned (message deleted)", ORANGE, "warn"),
        "warning": ("⚠️ Warned", ORANGE, "warn"), "timeout": ("⏱️ Timeout", RED, "timeout"), "banned": ("🔨 Banned", RED, "ban"),
        "ended": ("✅ Timeout or ban ended", GREEN, "end"), "allowed": ("✅ Held message allowed", GREEN, ""),
        "denied": ("⛔ Held message denied", ORANGE, ""), "chat": ("💬 The chat", PURPLE, "mode")}
# Twitch's actions → (title, colour, group for SAME)
TWITCH = {"ban": ("🔨 Banned", RED, "ban"), "timeout": ("⏱️ Timeout", RED, "timeout"), "unban": ("✅ Ban ended", GREEN, "end"),
          "untimeout": ("✅ Timeout ended", GREEN, "end"), "delete": ("🗑️ Message deleted", ORANGE, "delete"),
          "warn": ("⚠️ Warned", ORANGE, "warn"), "clear": ("🧹 Chat cleared", ORANGE, "mode"),
          "slow": ("🐢 Slow mode on", PURPLE, "mode"), "slowoff": ("🐢 Slow mode off", PURPLE, "mode"),
          "followers": ("👥 Followers-only on", PURPLE, "mode"), "followersoff": ("👥 Followers-only off", PURPLE, "mode"),
          "emoteonly": ("😀 Emote-only on", PURPLE, "mode"), "emoteonlyoff": ("😀 Emote-only off", PURPLE, "mode"),
          "subscribers": ("⭐ Subscribers-only on", PURPLE, "mode"), "subscribersoff": ("⭐ Subscribers-only off", PURPLE, "mode"),
          "uniquechat": ("🔁 Unique chat on", PURPLE, "mode"), "uniquechatoff": ("🔁 Unique chat off", PURPLE, "mode"),
          "vip": ("💎 Made VIP", BLUE, ""), "unvip": ("💎 No longer VIP", GREY, ""), "mod": ("🛡️ Made moderator", BLUE, ""),
          "unmod": ("🛡️ No longer moderator", GREY, ""), "raid": ("🚀 Raid started", PURPLE, ""), "unraid": ("🚀 Raid cancelled", GREY, ""),
          "add_blocked_term": ("🚫 Blocked words added", ORANGE, ""), "remove_blocked_term": ("🚫 Blocked words removed", GREY, ""),
          "add_permitted_term": ("✔️ Permitted words added", BLUE, ""), "remove_permitted_term": ("✔️ Permitted words removed", GREY, ""),
          "approve_unban_request": ("✅ Unban request approved", GREEN, ""), "deny_unban_request": ("⛔ Unban request denied", ORANGE, "")}


def short(text, most=300):
    text = " ".join(str(text).split())
    return text if len(text) <= most else text[:most - 1].rstrip() + "…"


def long(seconds):
    seconds = int(round(seconds))
    if seconds >= 86400:
        return f"{seconds // 86400} day{'s' * (seconds >= 172800)}"
    if seconds >= 3600:
        return f"{seconds // 3600} hour{'s' * (seconds >= 7200)}"
    if seconds >= 60:
        return f"{seconds // 60} minute{'s' * (seconds >= 120)}"
    return f"{seconds} second{'s' * (seconds != 1)}"


class ModLog:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        plugin.settings["discord_mod_log"] = {**RULES, **(plugin.settings.get("discord_mod_log") or {})}
        self._file = os.path.join(self.api.data_dir, "modlog_webhook.bin")
        self._link = None
        self.waiting = []               # cards to send
        self._sending = False
        self._seen = {one["id"] for one in plugin.moderation.log}
        self._ours = []                 # (group, user_id, monotonic) of what Stream helper did itself
        self._was = None                # the own commands, as last seen (see _commands)
        self._by = {}                   # name of a command: (who in chat, what, monotonic)
        self.problem = ""
        self.sent = 0
        self.api.after(STEP, self._step)

    # ------------------------------------------------------------ the settings
    @property
    def rules(self):
        return self.plugin.settings["discord_mod_log"]

    def rule(self, name):
        return self.rules[name]

    def change(self, **values):
        twitch = "twitch" in values or "on" in values
        self.rules.update(values)
        self.plugin.changed()
        if twitch:
            self.plugin.needs_changed()

    @property
    def own_link(self):
        if self._link is None:
            self._link = secret.load(self._file)
        return self._link

    def set_link(self, link):
        """Returns why it can't be this one, or ""."""
        link = link.strip()
        if link and not webhook.DISCORD.fullmatch(link):
            return webhook.problem(link) or "That's not the link of a Discord webhook. Copy it there with “Copy Webhook URL”."
        if link != self.own_link:
            self._link = link
            secret.save(self._file, link, self.api.log)
        return ""

    def same_look(self, told):
        """Put the name and picture of the live message (Settings › Discord) on its webhook too."""
        self.plugin.schedule.same_look.__func__(types.SimpleNamespace(plugin=self.plugin, api=self.api, own_link=self.link()), told)

    def where(self):
        """Its webhook, or the Discord bot's channel for it (a webhook by default: the log is for mods)."""
        return outlet.target(self.plugin, "modlog", self.link())

    def link(self):
        return self.plugin.command_list.mods_link if self.rule("hook") == "mods" else self.own_link

    def wanted(self):
        return ["moderate"] if self.rule("on") and self.rule("twitch") else []

    def needs(self):
        return set(SCOPES) if self.rule("on") and self.rule("twitch") else set()

    def missing(self):
        """Why Twitch's own moderating isn't seen, or ""."""
        if not (self.rule("on") and self.rule("twitch")):
            return ""
        twitch = self.plugin.twitch
        if twitch is None or not getattr(twitch, "mods_seen", False):
            return "What mods do on Twitch needs the plugin Twitch 1.12.0 or newer."
        if not all(twitch.can(scope) for scope in SCOPES):
            return "Twitch still has to allow seeing what your mods do."
        return ""

    # ------------------------------------------------------------ cards
    def _card(self, title, color, lines, footer=""):
        if not self.rule("on") or not self.link():
            return
        card = {"title": short(title, 250), "description": "\n".join(line for line in lines if line)[:4000], "color": color,
                "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        if footer:
            card["footer"] = {"text": short(footer, 200)}
        self.waiting.append(card)
        del self.waiting[:-MOST_WAITING]

    # ------------------------------------------------------------ the commands
    def by_chat(self, what, name, user):
        """!addcom, !editcom or !delcom in chat (streamcommands.py): who it was, for the card."""
        name = name.strip().casefold()
        if name and not name.startswith("!"):
            name = "!" + name
        self._by[name] = (user, what, time.monotonic())

    def _commands(self):
        """{id: {"name", "text", "who", "on"}} of the own commands."""
        found = {}
        for item in self.plugin.settings["commands"]:
            texts = [" / ".join(action.get("texts") or ()) for action in item.get("do", ()) if action.get("do") == "say"]
            found[item["id"]] = {"name": item["name"], "text": " | ".join(text for text in texts if text), "who": item.get("who", "everybody"),
                                 "on": bool(item.get("on", True))}
        return found

    def _who(self, *names):
        """Who changed it in chat (used once), or else it was in the player."""
        now = time.monotonic()
        for name in names:
            got = self._by.pop(name.casefold(), None)
            if got and now - got[2] < 30:
                return f"By {got[0]}, in chat"
        return "In the player"

    def _look_commands(self):
        now = self._commands()
        was, self._was = self._was, now
        if was is None or not self.rule("commands"):
            return
        for cid, one in now.items():
            before = was.get(cid)
            if before is None:
                self._card(f"➕ New command: {one['name']}", BLUE, [short(one["text"]) or "(no text: it does something else)",
                                                                   f"Who can use it: {WHO.get(one['who'], one['who'])}"],
                           self._who(one["name"]))
            elif before != one:
                lines = []
                if before["name"] != one["name"]:
                    lines.append(f"Name: {before['name']} → {one['name']}")
                if before["text"] != one["text"]:
                    lines.append(f"Text: {short(one['text']) or '(none)'}")
                    lines.append(f"Was: {short(before['text'], 200) or '(none)'}")
                if before["who"] != one["who"]:
                    lines.append(f"Who can use it: {WHO.get(before['who'], before['who'])} → {WHO.get(one['who'], one['who'])}")
                if before["on"] != one["on"]:
                    lines.append("Turned on" if one["on"] else "Turned off")
                self._card(f"✏️ Command changed: {one['name']}", BLUE, lines, self._who(one["name"], before["name"]))
        for cid, before in was.items():
            if cid not in now:
                self._card(f"🗑️ Command removed: {before['name']}", GREY, [short(before["text"], 200)], self._who(before["name"]))

    def keeps(self, key):
        return bool(self.rule("on") and self.rule(key) and self.link())

    def stream_changed(self, key, was, now, user):
        """!title or !game in chat (streamcommands.py) changed it."""
        if not self.keeps("stream"):
            return
        if key == "title":
            self._card("📝 Title changed", PURPLE, [f"**New:** {short(now)}", f"**Was:** {short(was)}" if was else ""], f"By {user}, in chat")
        else:
            self._card("🎮 Game changed", PURPLE, [f"{was} → {now}" if was and was != now else f"**New:** {now}"], f"By {user}, in chat")

    # ------------------------------------------------------------ Stream helper's moderation
    def _look_ours(self):
        now = time.time()
        for one in reversed(self.plugin.moderation.log):
            if one["id"] in self._seen or now - one["at"] < SETTLE:
                continue
            self._seen.add(one["id"])
            title, color, group = OURS.get(one["what"], (one["what"], ORANGE, ""))
            if group and not one["failed"]:
                self._ours.append((group, one.get("user_id", ""), time.monotonic()))
            if not self.rule("ours") or one["practice"] and not self.rule("practice"):
                continue
            if one["what"] == "timeout" and one.get("seconds"):
                title += f" ({long(one['seconds'])})"
            if one["practice"]:
                title += " (practice: nothing happened)"
            lines = [f"**Who:** {one['user']}" if one["user"] else "", f"**Why:** {one['why']}" if one["why"] else "",
                     short(one["text"]) if one.get("text") else "", f"**Didn't work:** {one['failed']}" if one["failed"] else ""]
            self._card(title, GREY if one["practice"] or one["failed"] else color, lines, "Stream helper")

    # ------------------------------------------------------------ Twitch (the alert "moderate")
    def heard(self, about):
        if not (self.rule("on") and self.rule("twitch")):
            return
        action = about.get("action", "")
        shared = action.startswith("shared_chat_")
        title, color, group = TWITCH.get(action.removeprefix("shared_chat_"), (action, GREY, ""))
        clock = time.monotonic()
        self._ours = [one for one in self._ours if clock - one[2] < SAME]
        if group and not shared and any(g == group and (uid == about.get("user_id", "") or group == "mode") for g, uid, _ in self._ours):
            return                      # (Stream helper did that itself: its card is there already)
        if action.removeprefix("shared_chat_") == "timeout" and about.get("until"):
            title += f" ({long(max(1, about['until'] - time.time()))})"
        if action in ("slow", "followers") and about.get("number") is not None:
            title += f" ({long(about['number'] * (60 if action == 'followers' else 1))})" if about["number"] else ""
        if action == "raid" and about.get("user"):
            title = f"🚀 Raid to {about['user']} started"
        lines = [f"**Who:** {about['user']}" if about.get("user") and action != "raid" else "",
                 f"**Why:** {about['reason']}" if about.get("reason") else "",
                 f"**Message:** {short(about['text'])}" if about.get("text") and action.endswith("delete") else
                 f"**Answer:** {short(about['text'])}" if about.get("text") else "",
                 f"**Words:** {short(', '.join(about['terms']))}" if about.get("terms") else "",
                 f"In {about['where']}'s chat (shared chat)" if shared and about.get("where") else ""]
        self._card(title, color, lines, f"By {about.get('by') or 'Twitch'}, on Twitch")

    # ------------------------------------------------------------ sending
    def _step(self):
        self.api.after(STEP, self._step)
        try:
            self._look_commands()
            self._look_ours()
        except Exception as exc:            # (a log never stops the plugin)
            self.api.log(f"the moderator log: {exc!r}")
        self.send()

    def send(self, told=None):
        link = self.where()
        if self._sending or not self.waiting or not link:
            if told is not None:
                told("" if self.waiting or not link else "Nothing to send.")
            return
        cards, self.waiting = self.waiting[:CARDS], self.waiting[CARDS:]
        self._sending = True

        def over(answer, error):
            self._sending = False
            self.problem = f"Not sent: {error}" if error else ""
            if error:
                self.api.log(f"the moderator log wasn't sent: {error}")
            else:
                self.sent += len(cards)
            if told is not None:
                told(self.problem)
        self._post(link, cards, over)

    def _post(self, link, cards, over):
        """In its post when the webhook is in a forum channel (made the first time, kept in settings["discord_mod_log"]["thread"])."""
        key = self._hash(link)
        thread = self.rule("thread").get(key, "")
        body = {"embeds": cards, "allowed_mentions": {"parse": []}}

        def work():
            if thread:
                try:
                    return outlet.answer(outlet.in_thread(link, thread), body), thread
                except OSError as exc:
                    if not any(code in str(exc) for code in ("(10003)", "isn't there any more")):
                        raise
            try:
                return outlet.answer(link, body), ""
            except webhook.Forum:
                answer = outlet.answer(link, {**body, "thread_name": THREAD})
                return answer, str(answer.get("channel_id") or "")

        def done(answer, error):
            if error is None and answer[1] != thread:
                self.change(thread={**self.rule("thread"), key: answer[1]} if answer[1] else
                            {k: v for k, v in self.rule("thread").items() if k != key})
            over(answer, error)
        self.api.run_in_background(work, done)

    @staticmethod
    def _hash(link):
        import hashlib
        return hashlib.sha1(link.encode()).hexdigest()[:12]

    def try_it(self, told):
        if not self.where():
            told("Paste the link of a webhook first." if self.rule("hook") == "own" else
                 "The list for mods has no webhook yet (Commands › On Discord).")
            return
        card = {"title": "🧪 The moderator log works", "description": "From now on, what's chosen in Moderation › Log on Discord shows up here.",
                "color": GREEN, "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), "footer": {"text": "Stream helper"}}
        self._post(self.where(), [card], lambda answer, error: told(f"Not sent: {error}" if error else "Sent: look in Discord."))
