"""Sending a clip to a webhook: a channel on Discord, or another program that takes one."""

import json
import re
import urllib.error
import urllib.request

TEXT, NAME = "{user} made a clip: {link}", "{user}"
WORDS = [("user", "who made it"), ("link", "the link of the clip"), ("title", "the title of the clip"), ("song", "the song that was playing")]
DISCORD = re.compile(r"https://(?:\w+\.)?discord(?:app)?\.com/api/(?:v\d+/)?webhooks/\d+/[\w-]+(?:\?.*)?")
LONGEST, LONGEST_NAME = 1900, 80       # (Discord takes 2000 characters)
NOT_A_NAME = re.compile(r"discord|clyde", re.I)      # (Discord refuses these)


class Forum(OSError):
    """The webhook is in a forum (or media) channel: a message there has to start a thread, or go in one."""


def problem(link):
    """Why this can't be the link of a webhook, or ""."""
    if not link or DISCORD.fullmatch(link):
        return ""
    if "discord" in link.casefold():
        return "That's not the link of a Discord webhook. Copy it there with “Copy Webhook URL”."
    return "" if re.fullmatch(r"https?://[^\s/]+\S*", link) else "The link of a webhook starts with https://"


def plain(value):
    """What a viewer typed can't call everybody on Discord."""
    return str(value).replace("@", "@\u200b")


def send(link, text, values, name="", picture=""):
    """(In the background.) name and picture: of who says it on Discord, "": those of the webhook. OSError with what's wrong."""
    name = " ".join(NOT_A_NAME.sub("", name).split())[:LONGEST_NAME]
    body = {"content": text[:LONGEST], **({"username": name} if name else {}), **({"avatar_url": picture} if picture else {})}
    if not DISCORD.fullmatch(link):
        body.update(text=text[:LONGEST], **values)
    asked = urllib.request.Request(link, json.dumps(body).encode(), {"Content-Type": "application/json", "User-Agent": "MusicPlayer/1"}, method="POST")
    try:
        with urllib.request.urlopen(asked, timeout=15):
            pass
    except urllib.error.HTTPError as exc:
        raise OSError("That webhook isn't there any more: make a new one." if exc.code in (401, 403, 404) else
                      f"It didn't work (error {exc.code}).") from None
    except ValueError:
        raise OSError("That link doesn't work.") from None
    except OSError:
        raise OSError("It can't be reached.") from None


def _with(link, path="", **query):
    """The link with more at the end of its path, and in its query (a thread_id stays)."""
    base, _, asked = link.partition("?")
    more = "&".join(f"{key}={value}" for key, value in query.items())
    asked = "&".join(part for part in (asked, more) if part)
    return base.rstrip("/") + path + ("?" + asked if asked else "")


def _ask(link, body, method, kind="application/json"):
    data = None if body is None or body == b"" else body if isinstance(body, bytes) else json.dumps(body).encode()
    asked = urllib.request.Request(link, data, {"Content-Type": kind, "User-Agent": "MusicPlayer/1"} if data is not None else
                                   {"User-Agent": "MusicPlayer/1"}, method=method)
    try:
        with urllib.request.urlopen(asked, timeout=15) as answer:
            data = answer.read(1_000_000)
    except urllib.error.HTTPError as exc:
        said = {}
        if exc.code == 400:
            try:
                said = json.loads(exc.read(10_000) or b"{}")
            except (OSError, ValueError):
                said = {}
            if method == "POST" and (said.get("code") == 220001 or "thread_name" in str(said.get("message", ""))):
                raise Forum("That webhook is in a forum channel: a post there starts a thread.") from None
        why = f": {said.get('message')}" + (f" ({said.get('code')})" if said.get("code") else "") if isinstance(said, dict) and said.get("message") else ""
        more = json.dumps(said.get("errors"))[:300] if isinstance(said, dict) and said.get("errors") else ""
        raise OSError("That webhook isn't there any more: make a new one." if exc.code in (401, 403) else
                      "That message isn't there any more." if exc.code == 404 and method == "PATCH" else
                      "That webhook isn't there any more: make a new one." if exc.code == 404 else
                      f"It didn't work (error {exc.code}{why})" + (f" {more}" if more else "") + ".") from None
    except ValueError:
        raise OSError("That link doesn't work.") from None
    except OSError:
        raise OSError("It can't be reached.") from None
    try:
        return json.loads(data) if data else {}
    except ValueError:
        return {}


def look(link, name="", picture=b""):
    """(In the background.) The webhook's own name and picture in Discord (picture: PNG bytes). Every message of it shows them."""
    import base64
    body = {**({"name": name} if name else {}),
            **({"avatar": "data:image/png;base64," + base64.b64encode(picture).decode()} if picture else {})}
    try:
        _ask(link.partition("?")[0], body, "PATCH")
    except OSError as exc:
        if "error 400" in str(exc):
            raise OSError("Discord didn't take that name or picture (a name can't have “discord” or “clyde” in it).") from None
        raise


def _multipart(body, files):
    """(data, content type) of a message with files: [(name, bytes)]."""
    import uuid
    edge = uuid.uuid4().hex
    data = (f"--{edge}\r\nContent-Disposition: form-data; name=\"payload_json\"\r\nContent-Type: application/json\r\n\r\n".encode()
            + json.dumps({**body, "attachments": [{"id": n, "filename": name} for n, (name, _) in enumerate(files)]}).encode())
    for n, (name, content) in enumerate(files):
        data += (f"\r\n--{edge}\r\nContent-Disposition: form-data; name=\"files[{n}]\"; filename=\"{name}\"\r\n"
                 f"Content-Type: {'image/png' if name.endswith('.png') else 'application/octet-stream'}\r\n\r\n".encode() + content)
    return data + f"\r\n--{edge}--\r\n".encode(), f"multipart/form-data; boundary={edge}"


def answer(link, body, files=()):
    """(In the background.) A message on Discord: body as Discord takes it ("content", "embeds", "allowed_mentions", "thread_name"),
    with files ([(name, bytes)], shown with "attachment://name"). Returns the message as Discord gives it back. Forum if it has to
    start a thread (body without "thread_name")."""
    if files:
        data, kind = _multipart(body, list(files))
        return _ask(_with(link, wait="true"), data, "POST", kind)
    return _ask(_with(link, wait="true"), body, "POST")


def post(link, body, files=()):
    """(In the background.) Like answer(), but returns only its id."""
    return str(answer(link, body, files).get("id") or "")


def post_file(link, body, name, data):
    """(In the background.) A message with a file (such as a PNG) on Discord. Returns its id; Forum as answer()."""
    return post(link, body, [(name, data)])


def in_thread(link, thread):
    """The link that posts in that thread (of a forum channel)."""
    return _with(link, thread_id=thread)


def edit(link, message, body, files=()):
    """(In the background.) Change a message that this webhook sent. With files, they take the place of the ones it had."""
    if files:
        data, kind = _multipart(body, list(files))
        _ask(_with(link, f"/messages/{message}"), data, "PATCH", kind)
        return
    _ask(_with(link, f"/messages/{message}"), body, "PATCH")


def remove(link, message):
    """(In the background.) Take away a message that this webhook sent."""
    _ask(_with(link, f"/messages/{message}"), b"", "DELETE")


def about(link):
    """(In the background.) The webhook as Discord has it: {"guild_id", "channel_id", "name", …}."""
    return _ask(link.partition("?")[0], None, "GET")
