"""Live on Discord: a message in a channel of Discord when the stream starts, through a webhook (see webhook.py), and when it ends it's
changed to “was live” (or a new one, or nothing). Also the action "Post to Discord" (see actions.py), with the same webhook. The link of the
webhook is kept in a file that Windows encrypts for this Windows user (secret.py), never in the settings.

The settings are in "discord": what's different from RULES. "message" and "content": the message of the stream that's on (or was the last).
"""

import os
import re
import time

from . import outlet, secret, webhook
from .words import fill

RULES = {"live": True, "mention": "everyone", "text": "{channel} is live! {title}\nPlaying {game}: {link}", "card": True, "end": "change",
         "message": "", "content": "", "title": "", "game": "", "name": "", "channel": "", "stream": ""}
PICTURE = 256                   # pixels of the webhook's picture
MENTIONS = {"": "Nobody", "everyone": "@everyone", "here": "@here"}
ENDS = {"change": "Change it to “was live”", "new": "Post a new message", "leave": "Leave it as it is"}
WORDS = [("channel", "your channel's name"), ("title", "the title of the stream"), ("game", "what you play"), ("link", "the link to your stream"),
         ("schedule.next", "your next stream"), ("schedule.week", "your streams of the coming 7 days")]
DROP = 300                      # seconds that the stream is off before it's over: a short drop doesn't count
PURPLE = 0x9B7FE0
PREVIEW = "https://static-cdn.jtvnw.net/previews-ttv/live_user_{}-1280x720.jpg?t={}"
LIVE = re.compile(r"\bis live\b", re.I)
NOT_YET = "Paste the link of a Discord webhook first."
UPDATE = 300                    # seconds between keeping the live message up to date (through the Discord bot)


def lasted(seconds):
    """“1 h 12 min”"""
    minutes = max(0, int(seconds)) // 60
    return f"{minutes // 60} h {minutes % 60} min" if minutes >= 60 else f"{minutes} min"


def ended(text):
    """“is live” becomes “was live”."""
    changed = LIVE.sub(lambda found: "was live" if found[0][0] == "i" else "Was live", text, count=1)
    return changed if changed != text else text + " (was live)"


class Discord:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self._file = os.path.join(self.api.data_dir, "discord_webhook.bin")
        self._link = None               # (read when it's needed)
        self._end = None                # the stream went off: when it's over (time.monotonic())
        self.problem = ""               # what went wrong the last time, or ""
        self._update = None             # when the live message is kept up to date next (time.monotonic()), through the bot

    # ------------------------------------------------------------ the settings
    def rule(self, name):
        return self.plugin.settings["discord"].get(name, RULES[name])

    def change_rule(self, name, value):
        self.plugin.settings["discord"][name] = value
        self.plugin.changed()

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

    # ------------------------------------------------------------ its name and picture
    @property
    def picture(self):
        """The picture chosen for the webhook (a PNG in our folder), or ""."""
        path = os.path.join(self.api.data_dir, "discord_picture.png")
        return path if os.path.exists(path) else ""

    def set_look(self, name, picture, told):
        """Put a name and (if given, a file) a picture on the webhook itself. told(problem or "")."""
        name = " ".join(name.split())[:80]
        try:
            png = _square_png(picture) if picture else b""
        except OSError:
            told("That picture can't be read.")
            return
        if not name and not png:
            told("Type a name or choose a picture first.")
            return

        def work(link):
            webhook.look(link, name, png)
            if png:
                os.makedirs(self.api.data_dir, exist_ok=True)
                with open(os.path.join(self.api.data_dir, "discord_picture.png"), "wb") as f:
                    f.write(png)

        def done(answer):
            if name:
                self.change_rule("name", name)
        self._send(work, done, told)

    # ------------------------------------------------------------ what it says
    def values(self, title, game):
        twitch, name = self.plugin.twitch, self.plugin.streamer
        login = (getattr(twitch, "login", "") or name).casefold().replace(" ", "")
        return {"channel": webhook.plain(name), "title": webhook.plain(title) or "Live on Twitch", "game": webhook.plain(game) or "something",
                "link": f"https://twitch.tv/{login}",
                **{f"schedule.{key}": (lambda key=key: webhook.plain(self.plugin.schedule.word("schedule." + key))) for key in ("next", "when", "week", "back")}}, login

    def body(self, title, game, live=True, mention=True, bot=None, viewers=0, vod="", buttons=False):
        """The message, as Discord takes it. bot: the Discord bot's outbox, when it goes through the bot: then its role is pinged
        (if chosen), there are buttons, and while live it says how long, how many watch and what plays. vod: the link of the stream's
        video, after the stream (else the channel's videos). buttons: also without the bot (its own webhook, while it's off: 228)."""
        values, login = self.values(title, game)
        text = fill(self.rule("text"), values).strip()
        if not live:
            text = ended(text)
        call = MENTIONS.get(self.rule("mention"), "") if mention and live else ""
        allowed = {"parse": ["everyone"] if call else []}
        options = bot.live_options() if bot is not None else {}
        if call and options.get("role") and options.get("ping_role"):
            call, allowed = f"<@&{options['role']}>", {"parse": [], "roles": [options["role"]]}
        body = {"content": (call + " " + text if call else text)[:webhook.LONGEST], "allowed_mentions": allowed}
        if self.rule("card"):
            card = {"title": values["title"][:256], "url": values["link"] if live or not vod else vod, "description": values["game"][:300],
                    "color": PURPLE}
            if live:
                card["image"] = {"url": PREVIEW.format(login, int(time.time()))}
            if bot is not None and live and options.get("update"):
                began = (getattr(self.plugin.twitch, "stream", None) or {}).get("began") or 0
                lines = [f"🎮 {values['game']}" + (f" · ⏱ live for {lasted(time.time() - began)}" if began else "")
                         + (f" · 👀 {viewers} watching" if viewers and options.get("viewers", True) else "")]
                if options.get("song"):
                    song = self.api.current_song()
                    if song is not None and song.get("playing"):
                        lines.append(f"🎵 Now: **{webhook.plain(song['title'])}**" + (f" – {webhook.plain(song['artist'])}" if song.get("artist") else ""))
                card["description"] = "\n".join(lines)[:600]
                card["footer"] = {"text": "changed every 5 minutes while live"}
            body["embeds"] = [card]
        if bot is not None or buttons:
            buttons = [{"type": 2, "style": 5, "label": "Watch on Twitch" if live else "Watch it on Twitch",
                        "url": values["link"] if live else vod or values["link"] + "/videos"}]
            if live and options.get("role") and options.get("button"):
                buttons.append({"type": 2, "style": 1, "label": "Ping me when live", "emoji": {"name": "🔔"}, "custom_id": "live:role"})
            if not live and self.rule("stream"):
                buttons.append({"type": 2, "style": 2, "label": "Songs of this stream", "custom_id": "songs:" + self.rule("stream")})
            body["components"] = [{"type": 1, "components": buttons}]
        return body

    def where(self, kind="live"):
        """The webhook's link, or the bot's channel (see outlet.py). The screenshots and the action have a webhook of their own, or this one
        (Settings › Webhooks)."""
        link = self.plugin.webhooks.link(kind) if kind in ("screenshots", "action") else self.link
        return outlet.target(self.plugin, kind, link)

    def _send(self, work, done=lambda answer: None, told=lambda problem: None, kind="live", link=None):
        link = self.where(kind) if link is None else link
        if not link:
            told(NOT_YET)
            return

        def over(answer, error):
            self.problem = "" if error is None else str(error) or "It didn't work."
            if error is not None:
                self.api.log(f"Discord: {self.problem}")
            else:
                done(answer)
            told(self.problem)
        self.api.run_in_background(lambda: work(link), over)

    def _now(self, then):
        """then({"viewers", "stream_id", …}) of the stream now ({} when Twitch (1.15.0 or newer) can't say). Keeps the stream's id."""
        channel = getattr(self.plugin.twitch, "channel", None)
        if channel is None or not hasattr(channel, "live_now"):
            then({})
            return

        def done(now, problem):
            now = now if now and not problem else {}
            if now.get("stream_id"):
                self.plugin.settings["discord"]["stream_id"] = now["stream_id"]
            then(now)
        channel.live_now(done)

    def _vod(self, then):
        """then(the link of this stream's video, or "")."""
        channel = getattr(self.plugin.twitch, "channel", None)
        if channel is None or not hasattr(channel, "vod"):
            then("")
            return
        saved = self.plugin.settings["discord"]
        channel.vod(lambda found, problem: then(found["link"] if found and not problem else ""), saved.get("stream_id") or "",
                    float(saved.get("began") or 0))

    def _about(self, then):
        """then(title, game) of the stream now."""
        channel = getattr(self.plugin.twitch, "channel", None)
        game = self.plugin.twitch.stream["game"] if self.plugin.twitch is not None else ""
        if channel is None:
            then("", game)
            return
        channel.about(lambda about, problem: then(about["title"] if about and not problem else "", about["game"] if about and not problem else game))

    # ------------------------------------------------------------ the stream
    def stream_started(self):
        """(A new stream, not one that started again after a short drop.)"""
        self._end = None
        if not self.rule("live") or not self.where():
            return

        def about(title, game):
            where = self.where()
            bot = where.outbox if outlet.via_bot(where) else None
            stream = self.plugin.stream_log.current if hasattr(self.plugin, "stream_log") else None
            self.plugin.settings["discord"]["stream"] = stream["id"] if stream else ""
            self.plugin.settings["discord"]["stream_id"] = ""
            self.plugin.settings["discord"]["began"] = (getattr(self.plugin.twitch, "stream", None) or {}).get("began") or time.time()
            body = self.body(title, game, bot=bot)

            def posted(answer):
                for key, value in (("message", str(answer.get("id") or "")), ("content", body["content"]), ("title", title), ("game", game),
                                   ("channel", str(answer.get("channel_id") or where.channel) if bot is not None else "")):
                    self.plugin.settings["discord"][key] = value
                self.plugin.changed()
                self._update = time.monotonic() + UPDATE if bot is not None and bot.live_options().get("update") else None
            self._send(lambda link: outlet.answer(link, body), posted, link=where)
        self._about(about)

    def stream_ended(self):
        """(It went off: if it stays off a while, it's over.)"""
        self._end = time.monotonic() + DROP

    def _where_posted(self):
        """Where the live message is: through the bot (its channel) or the webhook."""
        channel = self.rule("channel")
        if channel:             # (228: with the bot off, through its own webhook when it posted that way)
            return outlet.posted_at(self.plugin, channel, "")
        return self.link

    def look(self):
        """(Every second.)"""
        if self._update is not None and time.monotonic() >= self._update:
            self._update = None
            self._keep_up()
        if self._end is None:
            return
        if self.plugin.live:
            self._end = None
        elif time.monotonic() >= self._end:
            self._end = None
            self._over()

    def _keep_up(self):
        """(Through the bot, every 5 minutes while live.) The game, the title, how long, and the song now."""
        where, message = self._where_posted(), self.rule("message")
        if not self.plugin.live or not outlet.via_bot(where) or not message:
            return
        options = where.outbox.live_options()
        if not options.get("update"):
            return

        def about(title, game):
            def now(stream):
                body = self.body(title or self.rule("title"), game or self.rule("game"), bot=where.outbox, mention=False,
                                 viewers=stream.get("viewers") or 0)
                body["content"] = self.rule("content")
                body.pop("allowed_mentions", None)
                self._send(lambda link: outlet.edit(link, message, body), link=where)
            self._update = time.monotonic() + UPDATE
            self._now(now)
        self._about(about)

    def _over(self):
        self._update = None
        end, message = self.rule("end"), self.rule("message")
        if end == "leave" or not self.rule("live"):
            return
        title, game = self.rule("title"), self.rule("game")
        where = self._where_posted() if end == "change" else self.where()
        bot = where.outbox if outlet.via_bot(where) else None

        def found(vod):
            body = self.body(title, game, live=False, bot=bot, vod=vod, buttons=isinstance(where, outlet.Kept))
            if end == "change" and message:
                self._send(lambda link: outlet.edit(link, message, body), link=where)
            elif end == "new":
                self._send(lambda link: outlet.post(link, body), link=where)
        self._vod(found)

    # ------------------------------------------------------------ by hand
    def test(self, told):
        """A message as it would be, without calling anybody."""
        def about(title, game):
            where = self.where()
            body = self.body(title, game, mention=False, bot=where.outbox if outlet.via_bot(where) else None)
            body["content"] = "(A test of Stream helper) " + body["content"]
            self._send(lambda link: outlet.post(link, body), told=lambda problem: told(problem or "Sent! Look in your channel on Discord."), link=where)
        self._about(about)

    def act(self, action, run):
        """The action "Post to Discord"."""
        where = self.where("action")
        if not where:
            run.told("Not posted: give “Post to Discord” a webhook first, in Settings › Webhooks.")
            return
        values = {**run.values, **{key: (lambda v=value: webhook.plain(v() if callable(v) else v)) for key, value in run.values.items()
                                   if key in ("user", "target", "text") or key.isdigit()}}
        text = fill(action["text"], values).strip()[:webhook.LONGEST]
        if not text:
            return
        body = {"content": text, "allowed_mentions": {"parse": []}, **self.plugin.webhooks.username("action")}
        self._send(lambda link: outlet.post(link, body), link=where)
        run.told(f"Posted on Discord: {text}")


def _square_png(path):
    """The middle of a picture, square, PICTURE pixels, as PNG bytes."""
    import io
    from PIL import Image, ImageOps
    try:
        with Image.open(path) as image:
            image = ImageOps.exif_transpose(image).convert("RGBA")
    except Exception:
        raise OSError("can't read it") from None
    image = ImageOps.fit(image, (PICTURE, PICTURE), Image.LANCZOS)
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()
