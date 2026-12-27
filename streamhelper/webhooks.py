"""Every webhook Stream helper posts with, in one place (Settings › Webhooks, see webhookspage.py; board 225).

The links stay where they were kept (each kind its own encrypted file, the clip's in its settings), so nothing has to be filled in again:
this only reads and changes them. A kind can share the webhook of the live message (the schedule, the command list, the screenshots and
the action "Post to Discord") and still post with a name of its own: Discord lets one message give another name ("username"). A picture
per message only comes from a web link, so a kind that shares has the picture of the live message's webhook.

settings["webhooks"]: {key: {"own" (screenshots, action: their own webhook), "name" (sharing: the name of its messages; its own: the
name put on that webhook)}}. Pictures of a webhook of its own: webhook_<key>.png in the data folder (the live message and the patch notes
keep theirs where they were).
"""

import os

from . import outlet, secret, webhook

# key, emoji, title, an example channel, a short tip, its kind for the Discord bot (outlet.py), may it share the live message's webhook
KINDS = [("live", "📣", "Live on Discord", "#going-live", "", "live", False),
         ("patch", "📝", "Patch notes", "#patch-notes", "a forum works too: each post its own thread", "patchnotes", False),
         ("schedule", "📅", "Schedule", "#going-live", "the week, posted on the day you chose", "schedule", True),
         ("screenshots", "📸", "Screenshots", "#going-live", "", "screenshots", True),
         ("action", "⚡", "Post to Discord", "#going-live", "the action in commands, timers and alerts", "action", True),
         ("list", "📋", "Command list", "#commands", "", "commandlist", True),
         ("mods_list", "📋", "Command list for mods", "#mod-commands", "a channel only mods see", "", False),
         ("modlog", "🛡", "Moderator log", "#mod-log", "best in a channel only you and your mods see", "modlog", False),
         ("clip", "🎬", "Clips (!clip)", "#clips", "", "clips", False)]
TITLES = {key: title for key, _e, title, *_ in KINDS}
NOT_A_WEBHOOK = "That's not the link of a Discord webhook. Copy it there with “Copy Webhook URL”."


class Webhooks:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self._links = {}                # key -> its link, of the kinds that are new here (screenshots, action)

    # ------------------------------------------------------------ settings
    def _rules(self, key):
        return self.plugin.settings.setdefault("webhooks", {}).setdefault(key, {})

    def _set(self, key, **values):
        self._rules(key).update(values)
        self.plugin.changed()

    def shown(self, key):
        """Is this row on the page now? (The list for mods only when it's a list of its own.)"""
        return key != "mods_list" or self.plugin.command_list.apart()

    # ------------------------------------------------------------ sharing
    def choices(self, key):
        """{value: text} of the dropdown of a row: its own webhook or another's; None: always its own."""
        if key == "modlog":
            mods = self.plugin.command_list.apart() or self.sharing(key) == "mods"
            return {"own": "Its own webhook", **({"mods": "Same as Command list for mods"} if mods else {})}
        if dict((k, s) for k, *_x, s in KINDS)[key]:
            return {"own": "Its own webhook", "live": "Same as Live on Discord"}
        return None

    def sharing(self, key):
        """"live" or "mods" (the webhook of the list for mods): whose webhook it uses; "": its own."""
        plugin = self.plugin
        if key == "schedule":
            return "" if plugin.schedule.rule("own_hook") else "live"
        if key == "list":
            return "" if plugin.command_list.rule("own_hook") else "live"
        if key == "modlog":
            return "mods" if plugin.mod_log.rule("hook") == "mods" else ""
        if key in ("screenshots", "action"):
            return "" if self._rules(key).get("own") else "live"
        return ""

    def share(self, key, whose):
        """whose: "" (its own webhook), "live" or "mods"."""
        plugin = self.plugin
        if key == "schedule":
            plugin.schedule.change_rule("own_hook", not whose)
        elif key == "list":
            plugin.command_list.change_rule("own_hook", not whose)
        elif key == "modlog":
            plugin.mod_log.change(hook="mods" if whose == "mods" else "own")
        elif key in ("screenshots", "action"):
            self._set(key, own=not whose)

    # ------------------------------------------------------------ links
    def own_link(self, key):
        """The link of its own webhook (also while it shares another's), or ""."""
        plugin = self.plugin
        if key == "live":
            return plugin.discord.link
        if key == "patch":
            return plugin.patch_notes.link
        if key == "schedule":
            return plugin.schedule.own_link
        if key == "list":
            return plugin.command_list.own_link
        if key == "mods_list":
            return plugin.command_list.mods_link
        if key == "modlog":
            return plugin.mod_log.own_link
        if key == "clip":
            return (plugin.ours.setting("clip", "webhook") or {}).get("link", "")
        if key not in self._links:
            self._links[key] = secret.load(self._file(key))
        return self._links[key]

    def _file(self, key):
        return os.path.join(self.api.data_dir, f"{key}_webhook.bin")

    def link(self, key):
        """The webhook it posts with now: its own, or the one it shares."""
        whose = self.sharing(key)
        return self.own_link("live" if whose == "live" else "mods_list" if whose == "mods" else key)

    def set_link(self, key, link):
        """Returns why it can't be this one, or ""."""
        plugin, link = self.plugin, (link or "").strip()
        if link and key != "clip" and not webhook.DISCORD.fullmatch(link):
            return webhook.problem(link) or NOT_A_WEBHOOK
        if key == "live":
            return plugin.discord.set_link(link)
        if key == "patch":
            return plugin.patch_notes.set_link(link)
        if key == "schedule":
            return plugin.schedule.set_own_link(link)
        if key in ("list", "mods_list"):
            from .commandlist import LIST, MODS
            return plugin.command_list.set_own_link(link, MODS if key == "mods_list" else LIST)
        if key == "modlog":
            return plugin.mod_log.set_link(link)
        if key == "clip":
            if link and webhook.problem(link):
                return webhook.problem(link)
            kept = dict(plugin.ours.setting("clip", "webhook") or {})
            if kept.get("link", "") != link:
                plugin.ours.change_standard("clip", webhook={**kept, "link": link})
            return ""
        if link != self.own_link(key):
            self._links[key] = link
            secret.save(self._file(key), link, self.api.log)
        return ""

    # ------------------------------------------------------------ names and pictures
    def has_look(self, key):
        """Does the row have a name (and picture)? Not the clip: !clip posts with the name of who made it (in its editor)."""
        return key != "clip"

    def name(self, key):
        """Sharing: the name its messages show ("": the shared webhook's own). Its own: the name put on that webhook."""
        if self.sharing(key) or key not in ("live", "patch"):
            return self._rules(key).get("name", "")
        return self.plugin.discord.rule("name") if key == "live" else self.plugin.patch_notes.saved.get("name", "")

    def picture(self, key):
        """The picture of the webhook it posts with (a PNG file), or ""."""
        whose = self.sharing(key)
        key = "live" if whose == "live" else "mods_list" if whose == "mods" else key
        if key == "live":
            return self.plugin.discord.picture
        if key == "patch":
            return self.plugin.patch_notes.picture
        path = os.path.join(self.api.data_dir, f"webhook_{key}.png")
        return path if os.path.exists(path) else ""

    def bot_look(self, kind):
        """228: (name, PNG bytes) for the Discord bot's own webhook of this kind of message (see outlet.py): as on this page."""
        key = next((k for k, *_x, b, _s in KINDS if b == kind), "")
        if not key:
            return "", b""
        picture = self.picture(key) if self.has_look(key) else ""
        try:
            with open(picture, "rb") as f:
                data = f.read(8_000_000)
        except OSError:
            data = b""
        return self.name(key) if self.has_look(key) else "", data

    def username(self, key):
        """{"username": …} for a message of a kind that shares a webhook and has a name of its own; else {}."""
        name = " ".join(self._rules(key).get("name", "").split())[:webhook.LONGEST_NAME] if self.sharing(key) else ""
        return {"username": name} if name else {}

    def set_look(self, key, name, picture, told):
        """A name and (a file, or "") a picture. Sharing: only the name, for its messages (now). Its own: both on that webhook (Discord)."""
        name = " ".join((name or "").split())[:80]
        if self.sharing(key):
            self._set(key, name=name)
            told("")
            return
        if key == "live":
            self.plugin.discord.set_look(name, picture, told)
            return
        if key == "patch":
            self.plugin.patch_notes.set_look(name, picture, told)
            return
        from .discord import _square_png
        try:
            png = _square_png(picture) if picture else b""
        except OSError:
            told("That picture can't be read.")
            return
        self._look(key, name, png, told)

    def _look(self, key, name, png, told):
        link = self.own_link(key)
        if not link:
            told("Fill in its link first.")
            return
        if not name and not png:
            told("Type a name or choose a picture first.")
            return

        def work():
            webhook.look(link, name, png)
            if png:
                os.makedirs(self.api.data_dir, exist_ok=True)
                with open(os.path.join(self.api.data_dir, f"webhook_{key}.png"), "wb") as f:
                    f.write(png)

        def over(_answer, error):
            if error is None and name:
                self._set(key, name=name)
            told(str(error) if error else "")
        self.api.run_in_background(work, over)

    def same_for_all(self, told):
        """The name and picture of the live message on every webhook of its own, and as the name of every kind that shares. told(problem or
        "", how many changed)."""
        discord = self.plugin.discord
        name, png = discord.rule("name"), b""
        if discord.picture:
            try:
                with open(discord.picture, "rb") as f:
                    png = f.read()
            except OSError:
                pass
        if not name and not png:
            told("Give Live on Discord a name or picture first.", 0)
            return
        for key, *_x in KINDS:
            if self.sharing(key) and self.has_look(key):
                self._set(key, name="")             # (its messages: the shared webhook's own name, which is this one)
        todo, seen = [], {self.own_link("live")}
        for key, *_x in KINDS:
            link = self.own_link(key)
            if key not in ("live", "clip") and not self.sharing(key) and link and link not in seen:
                seen.add(link)
                todo.append((key, link))

        def work():
            problems = []
            for key, link in todo:
                try:
                    webhook.look(link, name, png)
                    if png:
                        with open(os.path.join(self.api.data_dir, f"webhook_{key}.png" if key != "patch" else "patchnotes_picture.png"), "wb") as f:
                            f.write(png)
                except OSError as exc:
                    problems.append(f"{TITLES[key]}: {exc}")
            return problems

        def over(problems, error):
            for key, _link in todo:
                if name:
                    if key == "patch":
                        self.plugin.patch_notes.saved["name"] = name
                    else:
                        self._set(key, name=name)
            self.plugin.changed()
            told(str(error) if error else "; ".join(problems or ()), len(todo))
        self.api.run_in_background(work, over)

    # ------------------------------------------------------------ a test, and what it's for now
    def test(self, key, told):
        link = self.link(key)
        if not link:
            told("Fill in its link first.")
            return
        body = {"content": f"👋 A test of Stream helper: “{TITLES[key]}” is posted here.", "allowed_mentions": {"parse": []},
                **self.username(key)}
        if key == "clip" and not webhook.DISCORD.fullmatch(link):
            self.api.run_in_background(lambda: webhook.send(link, body["content"], {}), lambda _a, error: told(str(error) if error else "Sent!"))
            return
        self.api.run_in_background(lambda: webhook.post(link, body), lambda _a, error: told(str(error) if error else "Sent! Look in that channel."))

    def state(self, key):
        """"used" (its messages go with it), "backup" (the Discord bot sends them; this one when the bot can't) or "none" (no link)."""
        if not self.link(key):
            return "none"
        kind = dict((k, b) for k, *_x, b, _s in KINDS)[key]
        if kind and outlet.via_bot(outlet.target(self.plugin, kind, "x")):
            return "backup"
        return "used"

    def bot_on(self):
        return outlet.bot(self.plugin) is not None
