"""Live on Discord: a message in a channel of Discord when the stream starts, through a webhook (see webhook.py), and when it ends it's
changed to “was live” (or a new one, or nothing). Also the action "Post to Discord" (see actions.py), with the same webhook. The link of the
webhook is kept in a file that Windows encrypts for this Windows user (secret.py), never in the settings.

The settings are in "discord": what's different from RULES. "message" and "content": the message of the stream that's on (or was the last).
"""

import os
import re
import time

from . import secret, webhook
from .words import fill

RULES = {"live": True, "mention": "everyone", "text": "{channel} is live! {title}\nPlaying {game}: {link}", "card": True, "end": "change",
         "message": "", "content": "", "title": "", "game": "", "name": ""}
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

    def body(self, title, game, live=True, mention=True):
        """The message, as Discord takes it."""
        values, login = self.values(title, game)
        text = fill(self.rule("text"), values).strip()
        if not live:
            text = ended(text)
        call = MENTIONS.get(self.rule("mention"), "") if mention and live else ""
        body = {"content": (call + " " + text if call else text)[:webhook.LONGEST], "allowed_mentions": {"parse": ["everyone"] if call else []}}
        if self.rule("card"):
            card = {"title": values["title"][:256], "url": values["link"], "description": values["game"][:300], "color": PURPLE}
            if live:
                card["image"] = {"url": PREVIEW.format(login, int(time.time()))}
            body["embeds"] = [card]
        return body

    def _send(self, work, done=lambda answer: None, told=lambda problem: None):
        link = self.link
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
        if not self.rule("live") or not self.link:
            return

        def about(title, game):
            body = self.body(title, game)

            def posted(message):
                for key, value in (("message", message), ("content", body["content"]), ("title", title), ("game", game)):
                    self.plugin.settings["discord"][key] = value
                self.plugin.changed()
            self._send(lambda link: webhook.post(link, body), posted)
        self._about(about)

    def stream_ended(self):
        """(It went off: if it stays off a while, it's over.)"""
        self._end = time.monotonic() + DROP

    def look(self):
        """(Every second.)"""
        if self._end is None:
            return
        if self.plugin.live:
            self._end = None
        elif time.monotonic() >= self._end:
            self._end = None
            self._over()

    def _over(self):
        end, message = self.rule("end"), self.rule("message")
        if end == "leave" or not self.rule("live"):
            return
        title, game = self.rule("title"), self.rule("game")
        body = self.body(title, game, live=False)
        if end == "change" and message:
            self._send(lambda link: webhook.edit(link, message, body))
        elif end == "new":
            self._send(lambda link: webhook.post(link, body))

    # ------------------------------------------------------------ by hand
    def test(self, told):
        """A message as it would be, without calling anybody."""
        def about(title, game):
            body = self.body(title, game, mention=False)
            body["content"] = "(A test of Stream helper) " + body["content"]
            self._send(lambda link: webhook.post(link, body), told=lambda problem: told(problem or "Sent! Look in your channel on Discord."))
        self._about(about)

    def act(self, action, run):
        """The action "Post to Discord"."""
        if not self.link:
            run.told("Not posted: paste the link of a Discord webhook first, in Settings › Discord.")
            return
        values = {**run.values, **{key: (lambda v=value: webhook.plain(v() if callable(v) else v)) for key, value in run.values.items()
                                   if key in ("user", "target", "text") or key.isdigit()}}
        text = fill(action["text"], values).strip()[:webhook.LONGEST]
        if not text:
            return
        self._send(lambda link: webhook.post(link, {"content": text, "allowed_mentions": {"parse": []}}))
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
