"""What the plugin “Discord bot” asks of Stream helper (api.share("for_discord", …)): if the stream is live, the webhooks (to find
their channels), and the songs of a stream. Everything here runs on the app's thread and only reads.
"""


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
        for kind, link in (("live", lambda: plugin.discord.link), ("patchnotes", lambda: plugin.patch_notes.link),
                           ("schedule", plugin.schedule.link), ("commandlist", plugin.command_list.link), ("modlog", plugin.mod_log.link),
                           ("clips", lambda: (plugin.ours.setting("clip", "webhook") or {}).get("link", "")),
                           ("screenshots", lambda: plugin.discord.link), ("action", lambda: plugin.discord.link)):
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
