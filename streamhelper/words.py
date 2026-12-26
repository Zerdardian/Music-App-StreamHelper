"""The {words} in what's said and shown, and what they become."""

import random
import re
import time

LONGEST = 450                   # of one text: Twitch takes 500 characters
MOST = 50                       # texts of which one is picked
ALWAYS = [("count", "the counter"), ("random", "1 to 100, or {random:1-6}, {random:yes|no}"), ("song", "what's playing"),
          ("game", "the game of your stream"), ("uptime", "how long you've been live"), ("request", "how to request a song, such as !sr"),
          ("quote", "one of your quotes"), ("schedule.next", "your next stream, such as “Wednesday 20:00 – League of Legends”"),
          ("schedule.when", "when your next stream is, such as “in 2 days”"), ("schedule.week", "your streams of the coming 7 days"),
          ("schedule.back", "when your vacation ends, or nothing")]
VIEWER = [("user", "who typed it"), ("target", "the name after it, or who typed it"), ("text", "all they typed after it"),
          ("1", "the 1st word after it; {2} the 2nd, and so on"), ("their_game", "what {target} streamed last"),
          ("their_link", "the channel of {target}")]
OBS = [("obs.scene", "the scene that's on now in OBS"), ("obs.live", "yes or no: are you streaming"), ("obs.recording", "yes or no: is OBS recording"),
       ("obs.muted.Mic", "yes or no: is the source Mic muted (any source, by its name)"),
       ("shot.number", "which screenshot of the stream it is (see OBS: a screenshot)"), ("shot.who", "who took the last screenshot")]
REWARD = [("reward", "the name of the reward"), ("price", "what it cost, such as “100 Bits”")]
SOUND = [("sound", "the sound that played")]
ALERT = [("months", "how many months"), ("plan", "Prime, Tier 1, Tier 2 or Tier 3"), ("tier", "1, 2 or 3"), ("number", "how many"), ("bits", "how many Bits"), ("message", "what they wrote"),
         ("goal", "what the goal was"), ("recipient", "who got the gifted sub"), ("recipients", "who got the gifted subs"),
         ("total", "how many subs they gifted in all")]
POLL = [("poll", "the question"), ("winner", "the answer that won, or is ahead"), ("percent", "how much of the votes that has"), ("votes", "how many votes"),
        ("points", "how many channel points"), ("viewers", "such as “24 viewers”: how many chose it")]
MODERATION = [("did", "yes or no: did the last moderation work"), ("rule", "the rule it was about"), ("minutes", "how long"),
              ("times", "how often"), ("permit", "how a mod allows one link")]       # (all but the first: only of the rules, see moderation.py)
ADS = [("minutes", "how long until the ad"), ("length", "how long the ad takes")]      # (a timer before an ad, see ads.py)
LIVE = [("channel", "your channel's name"), ("title", "the title of the stream"), ("link", "the link to your stream")]     # (Discord, see discord.py)
FIRST = [("days", "how many days they were away")]     # (a first-time chatter, see alerts.py)
LOL = ("player", "rank", "lp", "champion", "kda", "mastery", "time", "wins", "losses", "match", "kills", "deaths", "assists", "victim", "killer",
       "streak", "objective", "result")        # {lol.…}: see league.py
LAST = ("follower", "sub", "gift", "raid", "bits_amount", "bits")      # {last.…}: see alerts.py
GOAL = [("goal.1.now", "how far goal 1 is (of the page Goals; goal.2 is the 2nd, and so on)"), ("goal.1.target", "what goal 1 is at"),
        ("goal.1.left", "how many goal 1 still needs"), ("goal.1.text", "the text of goal 1")]
GIVEAWAY = ("prize", "word", "count", "who", "chances", "why", "seconds")       # {giveaway.…}: see giveaway.py
HYPE = ("level", "percent", "time", "top", "people", "bits", "subs", "record_date", "record", "is_record")     # {hype.…}: see hype.py
FIELD = re.compile(r"\{random(?::([^{}\n]*))?\}|\{(%s|[1-9]|var\.\w{1,30}|last\.(?:%s)|lol\.(?:%s)|hype\.(?:%s)|giveaway\.(?:%s)|goal\.(?:\d{1,3}\.)?(?:now|target|left|text))\}" % ("|".join(
    re.escape(name) for name, _ in ALWAYS + VIEWER + REWARD + SOUND + OBS + ALERT + MODERATION + POLL + ADS[1:] + LIVE + FIRST), "|".join(LAST), "|".join(LOL), "|".join(HYPE), "|".join(GIVEAWAY)), re.I)
ABOUT_THEM = ("{their_game}", "{their_link}")       # Twitch has to be asked for these


def var_name(text):
    """The name of a variable as the user means it, such as "deaths" for {var.Deaths}, or ""."""
    text = text.strip().removeprefix("{").removesuffix("}").strip()
    text = text[4:] if text.casefold().startswith("var.") else text
    return "".join(c for c in text.casefold().replace(" ", "_") if c.isalnum() or c == "_")[:30]


def var_words(names):
    """For the list of {words}."""
    return [(f"var.{name}", "a variable") for name in sorted(names)]


def lines(text):
    """The texts in what the user typed, one on each line."""
    return [line for line in (" ".join(line.split())[:LONGEST] for line in text.splitlines()) if line][:MOST]


def roll(choice):
    """What {random}, {random:1-6} or {random:one|two} becomes."""
    if choice is None or not choice.strip():
        return str(random.randint(1, 100))
    numbers = re.fullmatch(r"\s*(-?\d{1,9})\s*-\s*(-?\d{1,9})\s*", choice)
    if numbers:
        return str(random.randint(*sorted(int(n) for n in numbers.groups())))
    return random.choice([part.strip() for part in choice.split("|")])


def fill(text, values):
    """values: {word: what it is, or a function that gives it}; a word that isn't in it stays."""
    def put(match):
        if match[2] is None:
            return roll(match[1])
        name = match[2]
        if name.casefold().startswith("var."):
            get = values.get("var.*")
            value = get(var_name(name)) if get is not None else match[0]
        elif name.casefold().startswith("last."):
            get = values.get("last.*")
            value = get(name) if get is not None else match[0]
        elif name.casefold().startswith("obs.muted."):
            get = values.get("obs.muted.*")
            value = get(name) if get is not None else match[0]
        elif re.match(r"goal\.\d", name, re.I):
            get = values.get("goal.*")
            value = get(name) if get is not None else match[0]
        elif name.casefold().startswith("lol."):
            get = values.get("lol.*")
            value = get(name) if get is not None else match[0]
        else:
            value = values.get(name.casefold() if name.casefold() in values else name, match[0])
        return " ".join(str(value() if callable(value) else value).split())
    return FIELD.sub(put, text)


def parts(text):
    """[(a piece of the text, is it a {word}?)]"""
    found, at = [], 0
    for match in FIELD.finditer(text):
        found += [(text[at:match.start()], False), (match[0], True)]
        at = match.end()
    return [part for part in (*found, (text[at:], False)) if part[0]]


def uptime(began):
    """began: time.time(), 0: not live."""
    minutes = int(max(0, time.time() - began) // 60) if began else 0
    hours, minutes = divmod(minutes, 60)
    said = [f"{n} {name}{'s' * (n != 1)}" for n, name in ((hours, "hour"), (minutes, "minute")) if n]
    return " and ".join(said) or "0 minutes"
