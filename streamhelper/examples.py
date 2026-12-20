"""Commands and timers to start from, and reading a list of commands from another bot."""

import csv
import re

from .actions import new_action, say
from .commands import new_command, word
from .timers import new_timer
from .words import LONGEST


def _deaths():
    death = new_command("!death", new_action("count"), say("Again… {count}!", "Number {count}. We don't talk about it."),
                        also=["!died"], who="mods", wait=0, zero=True)
    return [death, new_command("!deaths", say("{count} deaths so far"), counter=death["id"], wait=15)]


# What it's called in the menu -> a function that makes them
COMMANDS = {
    "!discord: a link": lambda: [new_command("!discord", say("Join us: (your link)"), wait=30)],
    "!socials: where to find you": lambda: [new_command("!socials", say("Find me on (your links)"), also=["!links"], wait=30)],
    "!lurk: somebody watches quietly": lambda: [new_command("!lurk", say(
        "Enjoy the music, {user}!", "{user} is here, but very quiet.", "See you in a bit, {user}."), wait=30)],
    "!hug: for somebody else": lambda: [new_command("!hug", say("{user} gives {target} a hug! That's number {count}."))],
    "!dice: a random number": lambda: [new_command("!dice", say("{user} throws {random:1-6}"), wait=20)],
    "!so: for another streamer": lambda: [new_command("!so", say("Go see {target}! They played {their_game}: {their_link}"),
                                                     who="mods", wait=0)],
    "!uptime: how long you've been live": lambda: [new_command("!uptime", say("Live for {uptime}, playing {game}."), wait=30)],
    "!death and !deaths: a counter": _deaths}
TIMERS = {
    "Discord": lambda: new_timer("Discord", say("Join us: (your link)"), every=20),
    "Song requests": lambda: new_timer("Song requests", say("Want to hear a song? Type {request}"), after=15, requests=True),
    "Drink water": lambda: new_timer("Drink water", say("Time for a sip!", "When did you drink something?"), every=45, after=0),
    "Socials": lambda: new_timer("Socials", say("Find me on (your links)"), every=40, after=20)}

# The words of Nightbot, StreamElements and Streamer.bot
THEIRS = [(re.compile(pattern, re.I), ours) for pattern, ours in (
    (r"\$\((?:user|sender|username)\)|\$\{(?:user|sender)(?:\.name)?\}|%user(?:Name)?%", "{user}"),
    (r"\$\((?:touser|1)\)|\$\{(?:touser|1)\}|%targetUser(?:Name)?%|%input0%", "{target}"),
    (r"\$\(query\)|\$\{1:\}|%rawInput%", "{text}"),
    (r"\$\(count\)|\$\{count\}|%counter%", "{count}"),
    (r"\$\(uptime\)|\$\{uptime\}", "{uptime}"),
    (r"\$\{(?:game|channel\.game)\}|%game%", "{game}"))]


def read_list(text):
    """Commands from a text: on each line a command and what it says, with a space, comma, semicolon or tab between them.
    Returns [(name, text)]."""
    found = {}
    for line in text.lstrip("\ufeff").splitlines():
        match = re.match(r"""\s*["']?(![^\s,;"']+)["']?\s*(?:[,;\t]|\s)\s*(.+)""", line)
        if match is None:
            continue
        says = match[2].strip()
        if says.startswith('"'):
            says = next(csv.reader([says]), [""])[0]
        for theirs, ours in THEIRS:
            says = theirs.sub(ours, says)
        says = " ".join(says.split())[:LONGEST]
        if word(match[1]) and says:
            found.setdefault(word(match[1]), says)
    return list(found.items())
