"""Where a message to Discord goes: through the Discord bot (the plugin “Discord bot” 1.0.0 or newer, when it's on, connected, and has
a channel for that kind of message), or through its webhook as always. Without that plugin nothing changes.

target(plugin, kind, link) gives what to send to: the webhook's link, or a Target (a str too, so `if not target` still works). The
other functions are the same as those of webhook.py, and take either. kind: "live", "patchnotes", "schedule", "commandlist",
"modlog", "clips", "screenshots" or "action".
"""

from . import webhook


class Target(str):
    """A channel of the bot. fallback: the webhook's link, for when the bot can't send (if the user wants that)."""

    def __new__(cls, outbox, channel, fallback=""):
        made = super().__new__(cls, "discord-bot:" + channel)
        made.outbox, made.channel, made.fallback = outbox, channel, fallback
        return made

    def __repr__(self):
        return f"Target(#{self.channel})"


def bot(plugin):
    """The Discord bot's outbox, when it's there and connected; else None."""
    outbox = plugin.api.shared("discordbot", "bot")
    try:
        return outbox if outbox is not None and outbox.ready() else None
    except Exception:
        return None


def target(plugin, kind, link):
    outbox = bot(plugin)
    if outbox is not None:
        try:
            channel = outbox.target(kind)
        except Exception:
            channel = ""
        if channel:
            return Target(outbox, channel, link or "")
    return link or ""


def via_bot(where):
    return isinstance(where, Target)


def _fallback(where, exc):
    """The webhook to try when the bot couldn't send, or raise."""
    try:
        wanted = where.outbox.fallback()
    except Exception:
        wanted = False
    if where.fallback and wanted and not isinstance(exc, webhook.Forum):
        return where.fallback
    raise OSError(str(exc) or "The Discord bot couldn't send it.") from None


def _thread_name(body):
    """(The body without what only a webhook takes, and the name of a new post in a forum.)"""
    body = {key: value for key, value in body.items() if key not in ("username", "avatar_url")}
    return body, body.pop("thread_name", "")


# ------------------------------------------------------------ the same as webhook.py (in the background)
def answer(where, body, files=()):
    if not via_bot(where):
        return webhook.answer(where, body, files)
    body, name = _thread_name(body)
    try:
        return where.outbox.post(where.channel, body, files, name)
    except Exception as exc:
        if getattr(exc, "code", 0) == 220001:
            raise webhook.Forum("That channel is a forum channel: a post there starts a thread.") from None
        link = _fallback(where, exc)
        return webhook.answer(link, {**body, **({"thread_name": name} if name else {})}, files)


def post(where, body, files=()):
    return str(answer(where, body, files).get("id") or "")


def post_file(where, body, name, data):
    return post(where, body, [(name, data)])


def in_thread(where, thread):
    if not via_bot(where):
        return webhook.in_thread(where, thread)
    return Target(where.outbox, thread, webhook.in_thread(where.fallback, thread) if where.fallback else "")


def edit(where, message, body, files=()):
    if not via_bot(where):
        return webhook.edit(where, message, body, files)
    try:
        where.outbox.edit(where.channel, message, body, files)
    except Exception as exc:
        raise OSError("That message isn't there any more." if getattr(exc, "status", 0) == 404 else str(exc)) from None


def remove(where, message):
    if not via_bot(where):
        return webhook.remove(where, message)
    where.outbox.remove(where.channel, message)


def send(where, text, values, name="", picture=""):
    """A clip and such: with the bot, its own name and picture show (a bot can't take another's)."""
    if not via_bot(where):
        return webhook.send(where, text, values, name, picture)
    try:
        where.outbox.post(where.channel, {"content": text[:webhook.LONGEST], "allowed_mentions": {"parse": []}})
    except Exception as exc:
        webhook.send(_fallback(where, exc), text, values, name, picture)


def is_forum(where):
    """Is the bot's channel a forum channel? (A webhook finds out when it posts: webhook.Forum.)"""
    try:
        return via_bot(where) and bool(where.outbox.is_forum(where.channel))
    except Exception:
        return False


def about(where):
    """{"guild_id": …} of the webhook, or of the bot's server."""
    if not via_bot(where):
        return webhook.about(where)
    try:
        return {"guild_id": where.outbox.guild(), "channel_id": where.channel}
    except Exception:
        return {}
