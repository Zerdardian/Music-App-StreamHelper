"""Where a message to Discord goes: through the Discord bot (the plugin “Discord bot” 1.0.0 or newer, when it's on, connected, and has
a channel for that kind of message), or through its webhook as always. Without that plugin nothing changes.

target(plugin, kind, link) gives what to send to: the webhook's link, or a Target (a str too, so `if not target` still works). The
other functions are the same as those of webhook.py, and take either. kind: "live", "patchnotes", "schedule", "commandlist",
"modlog", "clips", "screenshots" or "action".

228: the bot (Discord bot 1.0.0) can post through webhooks it made itself, one for each kind in each channel, so its messages
can be changed later by anyone with their links. Stream helper keeps those links too (KEPT, a file Windows encrypts: never in the
settings, a backup or the log), so posted_at() can still change or take away such a message when the bot is off or offline.
"""

import json
import os
import threading

from . import secret, webhook

KEPT = "bot_webhooks.bin"
_kept = {"path": "", "log": print, "data": None}
_lock = threading.Lock()


def setup(plugin):
    """(Once, at the start.)"""
    _kept.update(path=os.path.join(plugin.api.data_dir, KEPT), log=plugin.api.log, data=None)


def _all():
    if _kept["data"] is None:
        try:
            _kept["data"] = json.loads(secret.load(_kept["path"]) or "{}") if _kept["path"] else {}
        except ValueError:
            _kept["data"] = {}
        _kept["data"].setdefault("channels", {})
        _kept["data"].setdefault("threads", {})
    return _kept["data"]


def _keep(where, answer):
    """(In the background, after the bot posted.) The links of its webhooks there, and the thread a forum post made."""
    try:
        links = dict(where.outbox.hooks_of(where.channel)) if hasattr(where.outbox, "hooks_of") else {}
    except Exception:
        links = {}
    with _lock:
        data, changed = _all(), False
        channel = data["threads"].get(where.channel, where.channel)
        if links and data["channels"].get(channel) != links:
            data["channels"][channel], changed = links, True
        made = str((answer or {}).get("channel_id") or "")
        if made and made != where.channel and data["threads"].get(made) != where.channel:
            data["threads"][made], changed = where.channel, True
            for old in list(data["threads"])[:-500]:
                del data["threads"][old]
        if changed and _kept["path"]:
            secret.save(_kept["path"], json.dumps(data), _kept["log"])


def kept_links(channel):
    """(The links of the bot's webhooks where this channel or thread is, the thread or "")."""
    with _lock:
        data = _all()
        above = data["threads"].get(channel, "")
        return list(data["channels"].get(above or channel, {}).values()), channel if above else ""


class Kept(str):
    """Messages the bot posted through its webhooks, while the bot is off: changed through those links."""

    def __new__(cls, links, thread=""):
        made = super().__new__(cls, "discord-bot-webhook")
        made.links, made.thread = links, thread
        return made

    def __repr__(self):
        return "Kept(its webhooks)"


def posted_at(plugin, channel, link=""):
    """Where a message is that was posted through the bot in channel (a thread too): the bot when it's there, else its webhooks
    (when it posted through those), else link ("" when it can't be changed now)."""
    outbox = bot(plugin)
    if outbox is not None:
        return Target(outbox, channel, link)
    links, thread = kept_links(channel)
    return Kept(links, thread) if links else link


def _through_kept(where, message, body=None, files=()):
    last = None
    for link in where.links:
        there = webhook.in_thread(link, where.thread) if where.thread else link
        try:
            if body is None:
                webhook.remove(there, message)
            else:
                webhook.edit(there, message, body, files)
            return
        except OSError as exc:
            last = exc
    raise OSError(str(last) if last else "That message can't be changed now.")


class Target(str):
    """A channel of the bot. fallback: the webhook's link, for when the bot can't send (if the user wants that). kind and look (a
    function giving (name, PNG bytes)): for the bot's own webhook of that kind (228)."""

    def __new__(cls, outbox, channel, fallback="", kind="", look=None):
        made = super().__new__(cls, "discord-bot:" + channel)
        made.outbox, made.channel, made.fallback, made.kind, made.look = outbox, channel, fallback, kind, look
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
            looks = getattr(plugin, "webhooks", None)
            return Target(outbox, channel, link or "", kind, (lambda: looks.bot_look(kind)) if looks is not None else None)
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
    if isinstance(where, Kept):         # (the bot is off: through its webhook there)
        if not where.links:
            raise OSError("The Discord bot isn't there.")
        link = where.links[0]
        return webhook.answer(webhook.in_thread(link, where.thread) if where.thread else link, body, files)
    if not via_bot(where):
        return webhook.answer(where, body, files)
    if hasattr(where.outbox, "post_as") and where.kind:
        body, name = dict(body), body.get("thread_name", "")
        body.pop("thread_name", None)
        try:
            look = where.look() if where.look is not None else None
        except Exception:
            look = None
    else:
        body, name = _thread_name(body)
    try:
        if hasattr(where.outbox, "post_as") and where.kind:
            answered = where.outbox.post_as(where.kind, where.channel, body, files, name, look)
        else:
            answered = where.outbox.post(where.channel, body, files, name)
        _keep(where, answered)
        return answered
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
    if isinstance(where, Kept):
        return Kept(where.links, thread)
    if not via_bot(where):
        return webhook.in_thread(where, thread)
    return Target(where.outbox, thread, webhook.in_thread(where.fallback, thread) if where.fallback else "", where.kind, where.look)


def edit(where, message, body, files=()):
    if isinstance(where, Kept):
        return _through_kept(where, message, body, files)
    if not via_bot(where):
        return webhook.edit(where, message, body, files)
    try:
        where.outbox.edit(where.channel, message, body, files)
    except Exception as exc:
        raise OSError("That message isn't there any more." if getattr(exc, "status", 0) == 404 else str(exc)) from None


def remove(where, message):
    if isinstance(where, Kept):
        return _through_kept(where, message)
    if not via_bot(where):
        return webhook.remove(where, message)
    where.outbox.remove(where.channel, message)


def send(where, text, values, name="", picture=""):
    """A clip and such: as the bot, its own name and picture show (a bot can't take another's); through its own webhook, name."""
    if not via_bot(where):
        return webhook.send(where, text, values, name, picture)
    body = {"content": text[:webhook.LONGEST], "allowed_mentions": {"parse": []}}
    if name and hasattr(where.outbox, "post_as"):       # (through its own webhook the name shows; as the bot it's left out)
        body["username"] = " ".join(webhook.NOT_A_NAME.sub("", name).split())[:webhook.LONGEST_NAME]
    try:
        answer(where, body) if hasattr(where.outbox, "post_as") else where.outbox.post(where.channel, body)
    except webhook.Forum:
        raise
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
