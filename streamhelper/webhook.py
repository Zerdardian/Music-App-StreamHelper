"""Sending a clip to a webhook: a channel on Discord, or another program that takes one."""

import json
import re
import urllib.error
import urllib.request

TEXT, NAME = "{user} made a clip: {link}", "{user}"
WORDS = [("user", "who made it"), ("link", "the link of the clip"), ("title", "the title of the clip")]
DISCORD = re.compile(r"https://(?:\w+\.)?discord(?:app)?\.com/api/(?:v\d+/)?webhooks/\d+/[\w-]+(?:\?.*)?")
LONGEST, LONGEST_NAME = 1900, 80       # (Discord takes 2000 characters)
NOT_A_NAME = re.compile(r"discord|clyde", re.I)      # (Discord refuses these)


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
