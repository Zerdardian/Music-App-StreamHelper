"""Moderation: the user's own rules for chat, the messages that AutoMod holds, what a command or reward can do to somebody, and the list
of what happened. The Twitch plugin does it on Twitch (see its moderation.py); this decides.

settings["moderation"] has "mode" (off, practice or on), the ticks of TICKS, and "rules": {key: what's different from RULES}. In practice
nobody is touched by a rule, a command or a reward: the list says what would have happened. What the user does themselves in the tool
(modtool.py) is always real.

Never for the streamer, the mods and the account that the player talks with. Never by itself: a ban, except for spam bots if that's chosen.
In a shared chat, messages from the other channels don't come by here at all.
"""

import re
import time
import unicodedata
import uuid
from collections import deque

from .actions import Run, every, new_item
from .keywords import is_said, meaning
from .words import fill

try:
    from winsound import MessageBeep as beep
except ImportError:
    def beep():
        pass

OFF, PRACTICE, ON = "off", "practice", "on"
MODES = {OFF: "Off", PRACTICE: "Practice", ON: "On"}
TICKS = {"shown": True, "sound": True, "deny": False, "vips": True, "subs": True}      # their values at first
SECONDS = {10: "10 seconds", 30: "30 seconds", 60: "1 minute", 120: "2 minutes", 300: "5 minutes", 600: "10 minutes", 1800: "30 minutes",
           3600: "1 hour", 21600: "6 hours", 86400: "1 day", 604800: "1 week"}
DOES = {"delete": "Delete", "warn": "Delete and warn", "timeout": "Timeout"}
SITES = ("youtube.com", "clips.twitch.tv", "twitch.tv", "open.spotify.com")
SAME_SITE = {"youtu.be": "youtube.com"}
BOTS = ("buy viewers", "buy followers", "cheap viewers", "cheap followers", "best viewers", "viewers and followers", "become famous",
        "promotion of your channel", "streamboo")
AGAIN = "{user} can't chat for {minutes}: "


def rule(name, first, again, texts, reason, on=True, way="message", again_for=60, **own):
    return {"name": name, "on": on, "first": first, "first_for": 60, "again": again, "again_for": again_for, "texts": texts, "way": way,
            "texts2": [AGAIN + reason + "."], "way2": "none", "do": [], "reason": reason, **own}


# What a rule is when it's new. first and again: of DOES, or "ban" for spam bots; first_for and again_for: seconds of a timeout.
# texts and way: what it says the first time (texts2 and way2: again). The rest is of that rule only.
RULES = {
    "links": rule("Links", "warn", "timeout", ["{user}, ask before you post a link, please.", "No links please, {user}.",
                                               "{user}: that link is gone. A mod can say {permit}."], "links", again_for=300, sites=list(SITES)),
    "words": rule("Words and sentences", "delete", "timeout", ["{user}, not in this chat, please."], "a word that's not for this chat",
                  way="none", again_for=600, words=[]),
    "repeat": rule("The same message again and again", "warn", "timeout", ["{user}, once is enough."], "the same message again and again",
                   times=3, within=30),
    "bots": rule("Spam bots", "ban", "ban", ["Bye, {user}."], "a spam bot", way="none", words=list(BOTS)),
    "caps": rule("CAPITALS", "warn", "timeout", ["{user}, a bit softer please."], "capitals", on=False, percent=80, letters=15),
    "emotes": rule("Too many emotes", "delete", "delete", ["{user}, that's a lot of emotes."], "too many emotes", on=False, way="none", most=12)}
ORDER = ("bots", "words", "links", "repeat", "caps", "emotes")         # the first one that fits, does it
WORDS = [("user", "who it's about"), ("rule", "the name of the rule"), ("minutes", "how long, such as “5 minutes”"),
         ("times", "how often it was, in this stream"), ("permit", "how a mod allows one link, such as “!permit Ann”")]

BANS, MESSAGES, WARNINGS = "moderator:manage:banned_users", "moderator:manage:chat_messages", "moderator:manage:warnings"
HELD, LEVEL = "moderator:manage:automod", "moderator:manage:automod_settings"
CHAT, SHIELD = "moderator:manage:chat_settings", "moderator:manage:shield_mode"
ALL = {BANS, MESSAGES, WARNINGS, HELD, LEVEL, CHAT, SHIELD, "moderator:read:followers", "moderator:manage:shoutouts"}
SCOPES = {"mod_timeout": BANS, "mod_end": BANS, "mod_delete": MESSAGES, "mod_warn": WARNINGS, "mod_slow": CHAT, "mod_followers": CHAT,
          "mod_subs": CHAT, "mod_emotes": CHAT, "mod_shield": SHIELD}
PEOPLE = ("mod_timeout", "mod_end", "mod_delete", "mod_warn")          # those about somebody

PERMIT = 60                     # seconds that !permit is for
HELD_FOR, DENY_AFTER = 300, 240         # seconds: Twitch lets go of a held message then, and when it's denied by itself
MOST_LOG, MOST_PEOPLE, MOST_SAID = 200, 3000, 30
SAY_APART = 5                   # seconds between two texts of the same rule: a raid would fill the chat with them
CARRY_ON = 5                    # times that putting a setting of the chat back is tried
SUBJECTS = {"sexuality_sex_or_gender": "sexuality or gender", "race_ethnicity_or_religion": "origin or religion", "sex_based_terms": "sexual",
            "swearing": "swearing", "bullying": "bullying", "aggression": "aggression", "misogyny": "misogyny", "disability": "disability"}
NOT_NOW = "That can't be done right now."
MODS = {"broadcaster", "moderator", "lead_moderator"}

# A link without http:// in front. Those that are a word too ("oh.no") only count with something after a /.
SURE = ("com|net|org|info|biz|tv|gg|io|nl|de|fr|uk|eu|es|pl|se|dk|fi|ch|pt|ru|ua|cz|ca|au|br|jp|kr|cn|cc|ws|ly|xyz|app|dev|online|site|website|"
        "vip|social|tk|ml|ga|cf|gq|gl|su|ai|blog|studio|tech|casino|porn|xxx")
MAYBE = ("me|be|it|no|at|in|us|co|to|link|live|shop|store|club|top|win|pro|fun|games|game|chat|stream|space|click|art|news|page|media|video|"
         "world|zone|bet|sex")
LINK = re.compile(r"(?:https?://|\bwww\.)([\w-]+(?:\.[\w-]+)+)|"
                  r"(?<![\w@.-])((?:[a-z0-9][a-z0-9-]*\.)+(?:(?:%s)(?![\w-]|\.\w)|(?:%s)(?=/\S)))" % (SURE, MAYBE), re.I)
SITE = re.compile(r"^\s*(?:https?://)?(?:www\.)?([^/\s?#]+)", re.I)
LOOKS = str.maketrans("аеорсухіѕо", "aeopcyxiso")          # Cyrillic letters that spam bots use


def long(seconds):
    if seconds in SECONDS:
        return SECONDS[seconds]
    for size, name in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if seconds >= size:
            n = round(seconds / size)
            return f"{n} {name}{'s' * (n != 1)}"
    return f"{seconds} second{'s' * (seconds != 1)}"


def links(text):
    """The sites of the links in a text."""
    return [(a or b).casefold().removeprefix("www.") for a, b in LINK.findall(text)]


def site(text):
    """A site as the user means it: "https://www.youtube.com/watch…" is youtube.com."""
    found = SITE.match(text)
    return found[1].casefold() if found and "." in found[1] else ""


def plainly(text):
    """Without accents, and with ordinary letters."""
    text = unicodedata.normalize("NFKD", text).casefold().translate(LOOKS)
    return "".join(c for c in text if not unicodedata.combining(c))


class Moderation:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self.people = {}                # id -> what's known about who said something in this stream, see _person()
        self._names = {}                # name in small letters -> id
        self.permits = {}               # name in small letters -> until when (time.monotonic())
        self.held = []                  # what AutoMod holds: as the Twitch plugin tells it, the oldest first
        self._held_at = {}              # id of a viewer -> when AutoMod held a message of theirs (time.time())
        self.now = None                 # how the chat is: "followers", "subs", "emotes" and "slow"; None: not known
        self.shield = None              # is Shield Mode on? None: not known
        self._said = {}                 # rule -> when it said something
        self.tool = self.page = None    # what shows this, while it's there

    # ------------------------------------------------------------ the settings
    @property
    def settings(self):
        return self.plugin.settings["moderation"]

    @property
    def mode(self):
        return self.settings.get("mode", PRACTICE)

    def tick(self, name):
        return self.settings.get(name, TICKS[name])

    def change(self, **values):
        self.settings.update(values)
        if not self.wanted():
            self.held.clear()
        self.plugin.needs_changed()
        self.plugin.changed()
        self.changed()

    def rule(self, key):
        return {**RULES[key], **self.settings.get("rules", {}).get(key, {})}

    def change_rule(self, key, **values):
        rules = self.settings.setdefault("rules", {})
        now = {**self.rule(key), **values}
        rules[key] = {name: value for name, value in now.items() if value != RULES[key].get(name)}
        self.plugin.changed()
        self.changed()

    def item(self, key):
        """What else the rule does, with its counter, as an item for Run and the window (see actions.py)."""
        now = self.rule(key)
        if not now["do"]:
            return new_item(id=f"rule:{key}", name=now["name"], **{k: v for k, v in now.get("item", {}).items() if k not in ("id", "name", "do")})
        kept = self.settings["rules"][key].setdefault("item", new_item(id=f"rule:{key}", name=now["name"]))
        kept["do"] = now["do"]
        return kept

    @property
    def items(self):
        return [self.item(key) for key in RULES if self.rule(key)["do"]]

    @property
    def back(self):
        """What goes back by itself: {"slow" and so on, or "shield": {"at" (time.time()), "to", "set", "tries"}}."""
        return self.plugin.settings["mod_back"]

    @property
    def log(self):
        """What happened, the newest first: see add()."""
        return self.plugin.settings["mod_log"]

    def changed(self):
        for shows in (self.tool, self.page):
            if shows is not None:
                shows.refresh()

    # ------------------------------------------------------------ Twitch
    @property
    def channel(self):
        return getattr(self.plugin.twitch, "channel", None)

    def can(self, scope):
        return self.plugin.twitch is not None and self.plugin.twitch.can(scope)

    def used(self, *kinds):
        """Does something of the user's do one of these actions?"""
        return any(action["do"] in kinds for item in self.plugin.doers for action in every(item.get("do", ())))

    def needs(self):
        """(All at once, so Twitch asks only once.)"""
        if self.mode != OFF:
            return set(ALL)
        return {scope for kind, scope in SCOPES.items() if self.used(kind)}

    def wanted(self):
        return ["held"] if self.mode != OFF and self.tick("shown") else []

    # ------------------------------------------------------------ who's in the chat
    def _person(self, message):
        uid = message["user_id"]
        person = self.people.get(uid)
        if person is None:
            while len(self.people) >= MOST_PEOPLE:
                self._forget(next(iter(self.people)))
            person = self.people[uid] = {"id": uid, "said": deque(maxlen=MOST_SAID), "count": 0, "timeouts": 0, "broke": {}, "until": 0.0}
        person.update(name=message["user"], login=message.get("login") or message["user"].casefold(), roles=set(message["roles"]))
        for name in (person["name"].casefold(), person["login"]):
            self._names[name] = uid
        return person

    def _forget(self, uid):
        gone = self.people.pop(uid)
        for name in (gone["name"].casefold(), gone["login"]):
            if self._names.get(name) == uid:
                del self._names[name]

    def named(self, name):
        """Somebody who said something in this stream, or None."""
        return self.people.get(self._names.get(name.strip().lstrip("@").casefold()))

    def new_stream(self):
        """(Who is in the chat already, stays.)"""
        self.permits.clear()
        for uid, person in list(self.people.items()):
            person.update(broke={}, timeouts=0)
            if time.time() - person["said"][-1]["at"] > 12 * 3600:
                self._forget(uid)

    def never(self, person):
        """Is this the streamer, a mod, or the player itself?"""
        account = getattr(getattr(self.plugin.twitch, "plugin", None), "account", None)
        return bool(person["roles"] & MODS) or person["name"].casefold() == self.plugin.streamer.casefold() or \
            account is not None and person["id"] == account.user_id

    # ------------------------------------------------------------ the rules
    def heard(self, message):
        """Somebody said something."""
        person, text = self._person(message), message["text"]
        person["count"] += 1
        person["said"].append({"id": message.get("id") or "", "at": time.time(), "text": text, "gone": False})
        roles = person["roles"]
        free = message["mod"] or self.never(person) or self.tick("vips") and "vip" in roles or self.tick("subs") and "subscriber" in roles
        if self.mode != OFF and not free and time.monotonic() >= person["until"]:
            for key in ORDER:
                now = self.rule(key)
                if now["on"] and getattr(self, "_is_" + key)(now, message, person):
                    self._broke(key, now, message, person)
                    break
        if self.tool is not None:
            self.tool.chatted(person)

    def rule_against(self, text, name, roles):
        """The rule that's against this text, that somebody wants to show on stream, or "". (Also in practice: it isn't in the chat yet.)"""
        if self.mode == OFF or roles & MODS or self.tick("vips") and "vip" in roles or self.tick("subs") and "subscriber" in roles:
            return ""
        person = {"name": name, "login": name.casefold(), "count": 1, "roles": roles, "said": ()}
        message = {"text": text, "plain": text, "emotes": 0}
        return next((self.rule(key)["name"] for key in ("bots", "words", "links", "caps")
                     if self.rule(key)["on"] and getattr(self, "_is_" + key)(self.rule(key), message, person)), "")

    @staticmethod
    def _is_bots(now, message, person):
        """(Only the first thing they say: a viewer can make a joke about it.)"""
        if person["count"] > 1 or person["roles"] & {"subscriber", "vip"}:
            return False
        said = meaning(plainly(message["text"]))
        return any(is_said(meaning(plainly(one)), said, False) for one in now["words"] if meaning(one))

    @staticmethod
    def _is_words(now, message, person):
        said = meaning(message["text"])
        return any(is_said(meaning(one), said, False) for one in now["words"] if meaning(one))

    def _is_links(self, now, message, person):
        sites = [SAME_SITE.get(one, one) for one in links(message["text"])]
        allowed = [SAME_SITE.get(one, one) for one in map(site, now["sites"]) if one]
        if all(any(one == ok or one.endswith("." + ok) for ok in allowed) for one in sites):
            return False
        first, request = message["text"].split(None, 1)[0].casefold(), self.plugin.standard.get("twitch:sr")
        if request is not None and request["on"] and first in (request["name"].casefold(), *request["also"]):
            return False                        # (a request for a song can be a link: those have rules of their own)
        until = [self.permits.pop(name, 0) for name in {person["name"].casefold(), person["login"]}]
        return max(until) < time.monotonic()

    @staticmethod
    def _is_repeat(now, message, person):
        text = " ".join(message["text"].casefold().split())
        if text.startswith("!"):
            return False
        after = time.time() - now["within"]
        return sum(one["at"] > after and " ".join(one["text"].casefold().split()) == text for one in person["said"]) >= now["times"]

    @staticmethod
    def _is_caps(now, message, person):
        letters = [c for c in message.get("plain", message["text"]) if c.isalpha() and c.upper() != c.lower()]
        return len(letters) >= now["letters"] and sum(c.isupper() for c in letters) * 100 > now["percent"] * len(letters)

    @staticmethod
    def _is_emotes(now, message, person):
        return message.get("emotes", 0) > now["most"]

    def _broke(self, key, now, message, person):
        times = person["broke"][key] = person["broke"].get(key, 0) + 1
        again = times > 1
        does, seconds = (now["again"], now["again_for"]) if again else (now["first"], now["first_for"])
        if does == "ban" and key != "bots":
            does = "timeout"
        seconds = seconds if does == "timeout" else 0
        why = now["name"] + {1: "", 2: ", second time", 3: ", third time"}.get(times, f", {times} times")
        values = self.values(now["name"], person["name"], seconds, times)
        texts, way = (now["texts2"], now["way2"]) if again else (now["texts"], now["way"])
        text = fill(self.plugin.pick(f"rule:{key}:{again}", texts), values) if texts else ""
        if self.mode == PRACTICE:
            self.add({"delete": "deleted", "warn": "warned", "timeout": "timeout", "ban": "banned"}[does], person, why, seconds, practice=True)
            return
        self.plugin.chat_log.take_away(now["name"], mid=message["id"])      # (right away: it could be on stream)
        if does in ("timeout", "ban"):
            person["until"] = time.monotonic() + (seconds or 1e9)       # (what they said meanwhile is gone too)

        def over(problem):
            if problem:
                person["until"] = 0.0
                if not any(said["gone"] for said in person["said"] if said["id"] == message["id"]):
                    self.plugin.chat_log.back(message["id"])
                return
            if text and way != "none" and time.monotonic() - self._said.get(key, -1e9) >= SAY_APART and self.plugin.twitch is not None:
                self._said[key] = time.monotonic()
                self.plugin.twitch.say(text, person["name"], way)
            if now["do"]:
                Run(self.plugin, self.item(key), person["name"], message["text"], values=values, roles=person["roles"]).start()
        reason = text if does == "warn" and text else now["reason"][0].upper() + now["reason"][1:] + "."
        if does == "delete":
            self.delete(person, message["id"], why, over)
        elif does == "warn":
            self.warn(person, reason, why, over, message["id"])
        elif does == "timeout":
            self.timeout(person, seconds, reason, why, over)
        else:
            self.ban(person, reason, why, over)

    def values(self, name, user, seconds, times):
        """The {words} of a rule."""
        return {"user": user, "rule": name, "minutes": long(seconds) if seconds else "a while", "times": str(times),
                "permit": f"{self.plugin.ours.name('permit')} {user}"}

    def permit(self, name):
        """One link, in the next minute."""
        self.permits[name.strip().lstrip("@").casefold()] = time.monotonic() + PERMIT

    # ------------------------------------------------------------ the list
    def add(self, what, person, why, seconds=0, practice=False, text=""):
        """person: with "name" and "id", or None. what: deleted, warned (and deleted), warning, timeout, banned, ended, allowed, denied or
        chat (with a text)."""
        one = {"id": uuid.uuid4().hex[:12], "at": time.time(), "what": what, "seconds": seconds, "user": person["name"] if person else "",
               "user_id": person["id"] if person else "", "why": why, "practice": practice, "undone": False, "failed": "", "text": text}
        self.log.insert(0, one)
        del self.log[MOST_LOG:]
        self.plugin.save_soon()
        self.changed()
        return one

    def _do(self, one, done, call, after=None):
        """call(channel, what it has to call when it's done). A problem is in the list too. done(why it didn't work, or "")."""
        def over(answer, problem):
            why = {"": "", None: "", "permission": "Twitch has to allow it first", "refused": "Twitch didn't allow it"}.get(
                problem, "Twitch didn't answer")
            one["failed"] = why
            if not why and after is not None:
                after(answer)
            self.plugin.save_soon()
            self.changed()
            done(why)
        if self.channel is None:
            over(None, "failed")
        else:
            call(self.channel, over)

    # ------------------------------------------------------------ to somebody. person: with "name" and "id"; done(why not, or "")
    def _gone(self, person, message_id=""):
        """Their messages (or this one) aren't in the chat any more."""
        self.plugin.chat_log.take_away("deleted" if message_id else "timeout", message_id, "" if message_id else person["id"])
        for said in person.get("said", ()):
            if not message_id or said["id"] == message_id:
                said["gone"] = True

    def delete(self, person, message_id, why, done=lambda why: None):
        self._do(self.add("deleted", person, why), done, lambda channel, over: channel.delete(message_id, over),
                 lambda answer: self._gone(person, message_id))

    def warn(self, person, reason, why, done=lambda why: None, message_id=""):
        """Twitch's own warning. message_id: of what's deleted as well."""
        one = self.add("warned" if message_id else "warning", person, why)

        def warn_them(problem=""):
            if problem:
                done(problem)
            else:
                self._do(one, done, lambda channel, over: channel.warn(person["id"], reason, over),
                         lambda answer: self.plugin.viewers.add(person["id"], person["name"], "warnings"))
        if not message_id:
            warn_them()
        else:
            self._do(one, warn_them, lambda channel, over: channel.delete(message_id, over), lambda answer: self._gone(person, message_id))

    def timeout(self, person, seconds, reason, why, done=lambda why: None):
        def after(answer):
            person["timeouts"] = person.get("timeouts", 0) + 1
            person["until"] = time.monotonic() + seconds
            self.plugin.viewers.add(person["id"], person["name"], "timeouts")
            self._gone(person)
        self._do(self.add("timeout", person, why, seconds), done, lambda channel, over: channel.timeout(person["id"], seconds, reason, over), after)

    def ban(self, person, reason, why, done=lambda why: None):
        self._do(self.add("banned", person, why), done, lambda channel, over: channel.ban(person["id"], reason, over), lambda answer: self._gone(person))

    def end(self, person, why, done=lambda why: None):
        """A timeout or a ban."""
        def after(answer):
            if person["id"] in self.people:
                self.people[person["id"]]["until"] = 0.0
            for one in self.log:
                if one["user_id"] == person["id"] and one["what"] in ("timeout", "banned") and not one["practice"]:
                    one["undone"] = True
        self._do(self.add("ended", person, why), done, lambda channel, over: channel.unban(person["id"], over), after)

    @staticmethod
    def can_undo(one):
        """Is it a timeout or ban that's still there?"""
        return not (one["practice"] or one["undone"] or one["failed"]) and (
            one["what"] == "banned" or one["what"] == "timeout" and time.time() < one["at"] + one["seconds"])

    def undo(self, one, done=lambda why: None):
        self.end({"name": one["user"], "id": one["user_id"]}, "you, in the tool", done)

    # ------------------------------------------------------------ what AutoMod holds
    def held_event(self, about):
        if about.get("user_id") and not about["answered"]:
            if len(self._held_at) > 500:
                self._held_at.clear()
            self._held_at[about["user_id"]] = time.time()
        known = next((one for one in self.held if one["id"] == about["id"]), None)
        if about["answered"]:
            if known is not None:               # (somebody did it on Twitch itself)
                self.held.remove(known)
                self.add("allowed" if about["answered"] == "approved" else "denied", self._who(known), f"by {about['by']}. {self.why_held(known)}")
            return
        if known is None and self.wanted():
            self.held.append(about)
            if self.tick("sound"):
                beep()
            if self.tool is None or not self.tool.seen:
                self.api.flash(f"AutoMod holds a message of {about['user']}: see the tool Moderator")
            self.changed()

    def was_held(self, user_id):
        """Did AutoMod hold a message of theirs lately? (Then the one that comes now may be that one, let through.)"""
        return time.time() - self._held_at.get(user_id, -1e9) < HELD_FOR + 60

    @staticmethod
    def _who(held):
        return {"name": held["user"], "id": held["user_id"]}

    @staticmethod
    def why_held(one):
        if one["reason"] == "automod":
            level = f", level {one['level']}" if one["level"] else ""
            return f"AutoMod: {SUBJECTS.get(one['about'], one['about'].replace('_', ' ') or 'not sure')}{level}"
        return {"blocked_term": "A word that you blocked on Twitch", "blocked_link": "A link that you blocked on Twitch"}.get(one["reason"], "AutoMod")

    def answer_held(self, one, allow, by="you, in the tool", done=lambda why: None):
        if one not in self.held:
            return
        self.held.remove(one)

        def answered(why):
            if why and time.time() - one["at"] < HELD_FOR:
                one["tries"] = one.get("tries", 0) + 1
                self.held.append(one)
                self.held.sort(key=lambda other: other["at"])
                self.changed()
            done(why)
        self._do(self.add("allowed" if allow else "denied", self._who(one), f"by {by}. {self.why_held(one)}"), answered,
                 lambda channel, over: channel.answer_held(one["id"], allow, over))

    # ------------------------------------------------------------ the whole chat
    def look_modes(self):
        """Ask Twitch how the chat is now."""
        if self.channel is None or not self.plugin.connected:
            return

        def known(name):
            def over(answer, problem):
                if not problem and getattr(self, name) != answer:
                    setattr(self, name, answer)
                    self.changed()
            return over
        if self.can(CHAT):
            self.channel.modes(known("now"))
        if self.can(SHIELD):
            self.channel.shield(known("shield"))

    @staticmethod
    def mode_text(name, value):
        if name == "shield":
            return "Shield on" if value else "Shield off"
        if name == "slow":
            return f"Slow: {long(value)}" if value else "Slow mode off"
        if name == "followers":
            return "Only followers off" if value is None else "Only followers" + (f" ({long(value * 60)})" if value else "")
        return {"subs": "Only subs", "emotes": "Only emotes"}[name] + ("" if value else " off")

    def set_mode(self, name, value, why, seconds=0, done=lambda why: None):
        """name: slow, followers, subs, emotes or shield. seconds: after that it goes back to what it was (0: it stays)."""
        kept = self.back.pop(name, None)

        def after(answer):
            if name == "shield":
                before, now, self.shield = answer["before"], answer["now"], answer["now"]
            else:
                before, now, self.now = answer["before"][name], answer["now"][name], answer["now"]
            if seconds and (kept or before != now):
                self.back[name] = {"at": max(time.time() + seconds, kept["at"] if kept else 0), "to": kept["to"] if kept else before, "set": now, "tries": 0}

        def over(problem):
            if problem and kept:
                self.back[name] = kept
            done(problem)
        one = self.add("chat", None, why + (f", for {long(seconds)}" if seconds else ""), text=self.mode_text(name, value))
        self._do(one, over, lambda channel, told: channel.change_shield(bool(value), told) if name == "shield" else
                 channel.change_modes({name: value}, told), after)

    def clear_chat(self, done=lambda why: None):
        def after(answer):
            self.plugin.chat_log.take_away("chat cleared", everything=True)
            for person in self.people.values():
                self._gone(person)
        self._do(self.add("chat", None, "you, in the tool", text="Chat cleared"), done, lambda channel, over: channel.clear_chat(over), after)

    def toggle_shield(self, why, done=lambda why: None):
        """Close the chat, or open it again."""
        if self.shield is None and self.channel is not None and self.can(SHIELD):       # (ask first: it can be on already)
            def known(answer, problem):
                self.shield = bool(answer)
                self.set_mode("shield", not self.shield, why, done=done)
            self.channel.shield(known)
            return
        self.set_mode("shield", not self.shield, why, done=done)

    def look(self):
        """Every second: what goes back by itself, and messages that are held for too long."""
        now = time.time()
        for one in list(self.held):
            if now - one["at"] >= HELD_FOR:
                self.held.remove(one)
                self.add("denied", self._who(one), f"nobody looked. {self.why_held(one)}")
            elif self.tick("deny") and self.mode == ON and now - one["at"] >= DENY_AFTER and one.get("tries", 0) < 2:
                self.answer_held(one, False, "itself, as nobody looked")
        if self.plugin.connected:
            for name, one in list(self.back.items()):
                if one["at"] <= now:
                    self._put_back(name, one)

    def _put_back(self, name, one):
        """Only if it's still as we left it: the user can have changed it on Twitch."""
        channel = self.channel
        del self.back[name]
        self.plugin.save_soon()

        def tell(why):
            if why and one["tries"] < CARRY_ON and name not in self.back:
                self.back[name] = {**one, "at": time.time() + 30, "tries": one["tries"] + 1}

        def known(answer, problem):
            if problem:
                tell(problem)
            elif (answer if name == "shield" else answer[name]) == one["set"] and name not in self.back:
                self.set_mode(name, one["to"], "its time is over", done=tell)
        (channel.shield if name == "shield" else channel.modes)(known)

    # ------------------------------------------------------------ in a command or reward (see actions.py)
    def why_not(self, action, name):
        """Can this action be done to who has this name? (the person, "") or (None, why not, as it's said in chat)."""
        if not name:
            return None, "Type a name with it."
        if name.casefold() == self.plugin.streamer.casefold():
            return None, f"{name} is the streamer."
        person = self.named(name)
        if person is None:
            return None, f"{name} isn't in the chat."
        name, roles = person["name"], person["roles"]
        if self.never(person):
            return None, f"{name} is a mod." if roles & MODS else f"{name} can't be chosen."
        if not action.get("all", True) and roles & {"vip", "subscriber"}:
            return None, f"{name} is a VIP." if "vip" in roles else f"{name} is a sub."
        if not self.plugin.connected or not self.can(SCOPES[action["do"]]):
            return None, NOT_NOW
        if action["do"] == "mod_delete" and not any(said["id"] and not said["gone"] for said in person["said"]):
            return None, f"There's no message of {name}."
        return person, ""

    def refuses(self, actions, values):
        """Before a reward does anything: (why it can't, does it say so?), or ("", False). (Not for what's in an If.)"""
        for action in actions:
            if action["do"] in PEOPLE:
                why = self.why_not(action, self._name(action, values))[1]
                if why:
                    return why, action.get("tell", True)
        return "", False

    @staticmethod
    def _name(action, values):
        return fill(action["who"], values).strip().lstrip("@")

    def act(self, action, run, done):
        """One action of a Run. done(why it can't, or "")."""
        (self._act_person if action["do"] in PEOPLE else self._act_chat)(action, run, done, action["do"], self.source(run))

    def _act_person(self, action, run, done, kind, why):
        name, seconds = self._name(action, run.values), action.get("seconds", 0)
        person, cannot = self.why_not(action, name)
        if run.test:
            would = {"mod_timeout": f"get a timeout of {long(seconds)}", "mod_end": "be able to chat again", "mod_delete": "lose their last message",
                     "mod_warn": "get a warning"}[kind]
            run.told(f"It can't: {cannot}" if cannot else f"{name} would {would}. Nothing happens while you try it.")
            done(cannot)
        elif cannot:
            done(cannot)
        elif self.mode == PRACTICE:
            self.add({"mod_timeout": "timeout", "mod_end": "ended", "mod_delete": "deleted", "mod_warn": "warning"}[kind], person, why, seconds, practice=True)
            done("")
        else:
            def over(problem):
                done(problem and NOT_NOW)
            reason = fill(action.get("reason", ""), run.values).strip() or why
            if kind == "mod_timeout":
                self.timeout(person, seconds, reason, why, over)
            elif kind == "mod_end":
                self.end(person, why, over)
            elif kind == "mod_warn":
                self.warn(person, reason, why, over)
            else:
                self.delete(person, next(said["id"] for said in reversed(person["said"]) if said["id"] and not said["gone"]), why, over)

    def _act_chat(self, action, run, done, kind, why):
        name = kind.removeprefix("mod_")
        value, seconds = {"slow": action.get("wait"), "followers": action.get("minutes")}.get(name, True), action["seconds"]
        if run.test:
            run.told(f"{self.mode_text(name, value)}, for {long(seconds)}. Nothing happens while you try it.")
            done("")
        elif not self.plugin.connected or not self.can(SCOPES[kind]):
            done(NOT_NOW)
        elif self.mode == PRACTICE:
            self.add("chat", None, f"{why}, for {long(seconds)}", practice=True, text=self.mode_text(name, value))
            done("")
        else:
            self.set_mode(name, value, why, seconds, lambda problem: done(problem and NOT_NOW))

    def source(self, run):
        """What did it, such as: reward “Shh!”, by Zed."""
        item, reward, by = run.item, run.values.get("reward"), f", by {run.who}" if run.who else ""
        iid = item.get("id", "")
        if reward:
            return f"reward “{reward}”{by}"
        if iid.startswith("rule:"):
            return f"after the rule {item['name']}"
        if "every" in item:
            return f"timer “{item['name']}”"
        if "kind" in item:
            return f"an alert{by}"
        return (item.get("name") or (self.plugin.standard.get(iid) or {}).get("name") or "a command") + by
