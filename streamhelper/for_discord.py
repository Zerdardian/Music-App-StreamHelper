"""What the plugin “Discord bot” asks of Stream helper (api.share("for_discord", …)): if the stream is live, the webhooks (to find
their channels), the songs of a stream, the schedule and goals for /schedule and /goals, and your commands that are also on
Discord (run here, with the same answer, counter and wait as on Twitch). Everything here runs on the app's thread.
"""

import re
import time

from .actions import Run, every
from .commands import games

TWITCH_ONLY = ("me",)           # (“Only me” isn't on Discord: there's no way to know it's you there)


def discord_name(name):
    """!Hype-Train! → hype-train: what Discord allows (lowercase letters, numbers, - and _; at most 32)."""
    return re.sub(r"[^a-z0-9_-]", "", name.casefold())[:32]


class ForDiscord:
    def __init__(self, plugin):
        self.plugin = plugin

    def live(self):
        """{"live", "game", "title", "url", "began" (time.time() it went live, or None)}"""
        plugin = self.plugin
        twitch = plugin.twitch
        stream = getattr(twitch, "stream", None) or {}
        _values, login = plugin.discord.values("", "")
        return {"live": bool(plugin.live), "game": stream.get("game", "") or "", "title": plugin.discord.rule("title") or "",
                "url": f"https://twitch.tv/{login}" if login else "", "began": stream.get("began") or None if plugin.live else None}

    def webhook_links(self):
        """{kind: the link of its webhook} (kinds as in the bot's Messages page), only those with one."""
        plugin, links = self.plugin, {}
        hooks = plugin.webhooks
        for kind, link in (("live", lambda: hooks.link("live")), ("patchnotes", lambda: hooks.link("patch")),
                           ("schedule", lambda: hooks.link("schedule")), ("commandlist", lambda: hooks.link("list")),
                           ("modlog", lambda: hooks.link("modlog")), ("clips", lambda: hooks.link("clip")),
                           ("screenshots", lambda: hooks.link("screenshots")), ("action", lambda: hooks.link("action"))):
            try:
                found = link()
            except Exception:
                found = ""
            if found:
                links[kind] = found
        return links

    def stream_songs(self, stream_id):
        """The songs of a stream, one a line ("" when it isn't known)."""
        log = self.plugin.stream_log
        stream = log.find(stream_id) if stream_id else log.current
        return log.as_list(stream) if stream else ""

    # ------------------------------------------------------------ /schedule, /goals, /commands
    def schedule(self):
        """([(start as time.time(), what)] of the coming week, at most 7; the day you're back after a vacation, or "")."""
        plan = self.plugin.schedule
        week = plan.coming(7 * 24 * 3600)[:7]
        return [(one["start"], one["game"] or one["title"] or "a stream") for one in week], plan.word("schedule.back")

    def goals(self):
        """[{"kind", "text", "now", "target"}] of the goals that are on."""
        goals, found = self.plugin.goals, []
        for goal in goals.all:
            if goal.get("on", True):
                found.append({"kind": goal["kind"], "text": goal["text"], "now": max(0, goals.now(goal)), "target": goal["target"]})
        return found

    def command_list_link(self):
        """The link to the list of commands on Discord, or ""."""
        return (self.plugin.command_list.posted() or {}).get("link", "")

    # ------------------------------------------------------------ your commands, on Discord
    def commands(self):
        """[{"id", "name" (for Discord), "twitch" (!name), "about", "who"}] of the commands with “Also on Discord”."""
        found, names = [], set()
        for command in self.plugin.settings["commands"]:
            if not command.get("discord") or not command["on"] or command["who"] in TWITCH_ONLY:
                continue
            name = discord_name(command["name"])
            if not name or name in names:
                continue
            names.add(name)
            said = next((text for action in every(command["do"]) if action["do"] == "say" for text in action.get("texts", ()) if text), "")
            about = f"{command['name']} · " + (said or "on Twitch too")
            found.append({"id": command["id"], "name": name, "twitch": command["name"], "about": about[:100], "who": command["who"]})
        return found

    def run(self, command_id, user, user_id, rest, actions, answer):
        """Use a command from Discord: answer(text) for what it says. actions: may it start its sounds, alerts and OBS too?
        Returns why it can't be used now, or ""."""
        plugin = self.plugin
        command = next((c for c in plugin.settings["commands"] if c["id"] == command_id), None)
        if command is None or not command["on"] or not command.get("discord"):
            return "That command isn't there any more."
        settings = plugin.settings
        if settings["paused"]:
            return "The commands are paused right now."
        if settings["live_commands"] and not plugin.live:
            return "That command only works while the stream is live."
        if not plugin.chat.in_game(command):
            return "That command is only for " + ", ".join(games(command)) + "."
        actions = actions and command.get("discord_actions")
        if not actions and not any(a["do"] == "say" for a in every(command["do"])):
            return f"{command['name']} only does something on stream."
        used, now = plugin.chat._used, time.monotonic()
        viewer = (command["id"], "" if settings["wait_together"] else "discord:" + str(user_id))
        left = command["wait"] - (now - used.get(viewer, -1e9))
        if left > 0:
            return f"Wait {max(1, round(left))} s before using it again."
        used[viewer] = now
        plugin.event_log.command(command["name"], rest, user)
        run = Run(plugin, command, user, rest, lambda text, way="", **_: answer(str(text)), roles=set())
        run.user_id, run.discord = "discord:" + str(user_id), "actions" if actions else "text"
        run.start()
        return ""
