"""The chat: what's in the tool Chat and its block (chattool.py), and what's shown of it in OBS (the OBS overlay's /chat and /chat/one).

A row is a dict: "n" (its number here), "id" (Twitch's, of the message), "at" (time.time()), "user", "login", "user_id", "color", "badges",
"pieces" and "text" (see the Twitch plugin's chat.py), "roles", "from" (another channel, in a shared chat), "ours" (the player said it), "first" (the first
message ever of this viewer), "allowed" (the user said yes to it), "gone" (why it was taken away, or ""), "mark" (the colour of a highlight, or "") with
"until", "label" (what's above it when it's large, or not there), "question" (the id of one of questions.py, or not there), "place" (when it came to the end of the list in OBS), "event" (a kind of events.py: a sub, a raid and so on), "held" (it only shows in OBS when
it's highlighted) and "ask" (somebody wants to highlight it, and the user has to say yes: what to call then).

Nothing of what's said is kept when the player closes: only who said something before, by number, and when (to the minute), to know a first
message, and somebody who comes back after a while (the alert "first", see alerts.py).
"""

import json
import os
import re
import time
import zlib
from collections import deque
from functools import lru_cache

from .actions import every
from .alerts import AUTOMOD
from .emotes import SITES, SIZES, Emotes
from .events import about_alert
from .moderation import links as links_in
from .sounds import sound_file

GOLD = "#ffbf3f"
MARKS = {GOLD: "Gold", "#b07cff": "Purple", "#5bc8ff": "Blue", "#57c98a": "Green", "#ff6ba9": "Pink", "#ff6b6b": "Red"}
FADES = {0: "Stay", 10: "Fade after 10 seconds", 20: "Fade after 20 seconds", 30: "Fade after 30 seconds", 60: "Fade after 1 minute", 120: "Fade after 2 minutes",
         300: "Fade after 5 minutes"}
QUIET = {0: "Never", 30: "30 seconds", 60: "1 minute", 120: "2 minutes", 300: "5 minutes", 600: "10 minutes"}
MOST_AT_ONCE = (1, 3, 5, 8, 10, 15, 20, 30)
SIDES = {"bottom": "At the bottom", "top": "At the top"}
RULES = {"look": "clean", "size": "normal", "new": "bottom", "fade": 30, "most": 10, "badges": True,
         "mark_subs": True, "mark_vips": True, "mark_mods": False, "mark_first": True, "mark_twitch": True,
         "quiet": 120, "scenes_on": False, "scenes": [], "away": True, "hidden": False,
         "no_commands": True, "no_bot": True, "no_links": True, "no_first": False, "no_others": True, "names": ["nightbot", "streamelements"],
         **dict.fromkeys(SITES, False), "pictures": True, "replies": True, "move": True, "large": True, "emote_size": "normal", "never": [],
         "me_at": True, "me_name": True, "my_words": True, "my_list": [], "ping": False, "ping_sound": "ding", "ping_file": "", "ping_loud": 30, "ping_apart": 10,
         "ping_first": True, "ping_questions": True, "ping_quiet": False,
         "events": True, "time": True, "tool_badges": True, "bot": True, "gone": True, "tool_size": "normal"}
KINDS = ("follow", "sub", "gift", "raid", "bits")       # what's between the messages
COLORS = ("#ff4a4a", "#5b9bff", "#38b54a", "#e0605a", "#ff7f50", "#9acd32", "#ff6a2a", "#3cb371", "#daa520", "#d2691e", "#5f9ea0", "#1e90ff", "#ff69b4",
          "#a970ff", "#00e67a")         # for those who didn't choose one
QUIET_FOR, LOOK_AFTER = 300, 200         # seconds that the chat is quiet, and ms until we look if a message is for the user
KEEP = 400                      # rows
MOST_KNOWN = 60_000
LEARN = 12 * 3600               # seconds after the first message that we ever saw: until then nobody's message is called a first one
NEXT = 300                      # seconds that a viewer has for their next message
ANSWER = 600                    # and that the user has to allow something
BADGES = 3600                   # seconds between asking for the badges
SAMPLE = "is this the final boss??"
COMMAND = re.compile(r"^![^\W\d_]")
NOT_NOW, NO_TEXT, NOT_ALLOWED = "That can't be done right now.", "Type a message with it.", "That message isn't allowed."


def readable(color, dark=True):
    """The colour of a name, light enough on something dark (or dark enough on something light)."""
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        return "#ffffff" if dark else "#333333"
    rgb = [int(color[n:n + 2], 16) for n in (1, 3, 5)]
    for _ in range(12):
        light = (.299 * rgb[0] + .587 * rgb[1] + .114 * rgb[2]) / 255
        if light >= .45 if dark else light <= .5:
            break
        rgb = [round(c + ((255 if dark else 0) - c) * .15) for c in rgb]
    return "#%02x%02x%02x" % tuple(rgb)


links = lru_cache(1000)(links_in)


def same(a, b):
    return " ".join(a.casefold().split()) == " ".join(b.casefold().split())


class ChatLog:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self.rows = deque(maxlen=KEEP)          # the oldest first
        self.shows = []                 # what shows this: with added(row), changed(row) and refresh()
        self.one = None                 # the row that's large on stream
        self._one_until = 0.0
        self.waiting = {}               # viewer's name -> (until when, what to call with their next message)
        self.pictures, self._asked, self._asking = {}, -1e9, False      # of the badges
        self._people = {}               # name in small letters -> the last row of that viewer
        self._number = int(time.time() * 10) % 10 ** 9        # (so a page in OBS that stays open never sees the same one twice)
        self._last = 0.0                # when something came by for the stream
        self._shown = None              # what "Show or hide the chat" turned back later: (when, to what)
        self.unseen = 0                 # how many for the user came while the tool wasn't seen
        self._rang, self._said_at, self._mine = -1e9, time.time(), (None, None)
        self.emotes = Emotes(plugin, self)
        self._file = os.path.join(self.api.data_dir, "chat_known.json")
        self.known, self.since, self._new = self._load()

    # ------------------------------------------------------------ the settings
    def rule(self, name):
        value = self.plugin.settings["chat"].get(name, RULES[name])
        return value

    def change_rule(self, name, value):
        self.plugin.settings["chat"][name] = value
        self.plugin.changed()
        if name in SITES:
            self.emotes.changed()
        if name == "events":
            self.plugin.needs_changed()
        self.refresh()

    def refresh(self):
        """Something about all of them is different."""
        for one in list(self.shows):
            one.refresh()
        self.to_obs()

    def show_page(self):
        page = getattr(self.plugin.page, "chat", None)
        if page is not None:
            page.refresh()

    # ------------------------------------------------------------ who said something before
    def _load(self):
        try:
            with open(self._file, encoding="utf-8") as f:
                kept = json.load(f)
            if "seen" in kept:
                return {str(uid): int(at) for uid, at in kept["seen"].items()}, float(kept["since"]), False
            return dict.fromkeys(map(str, kept["ids"]), 0), float(kept["since"]), False     # (before 1.4.0: without when)
        except (OSError, ValueError, KeyError, TypeError):
            return {}, 0.0, False

    def save(self):
        if not self._new:
            return
        self._new = False
        try:
            os.makedirs(self.api.data_dir, exist_ok=True)
            with open(self._file + ".new", "w", encoding="utf-8") as f:
                json.dump({"since": self.since, "seen": self.known}, f)
            os.replace(self._file + ".new", self._file)
        except OSError as exc:
            self.api.log(f"can't keep who was in the chat: {exc!r}")

    def _is_first(self, message):
        """(Is it the first message of this viewer, seconds since their last one before this, 0: not known.) As far as we know: since the
        player keeps track of it."""
        uid, now = message["user_id"], int(time.time())
        if not uid:
            return False, 0
        if uid in self.known:
            last = self.known.pop(uid)
            self.known[uid] = now               # (the newest last: those who haven't been here longest go first)
            self._new = self._new or now - last >= 60
            return False, now - last if last else 0
        if not self.since:
            self.since = time.time()
        while len(self.known) >= MOST_KNOWN:
            del self.known[next(iter(self.known))]
        self.known[uid], self._new = now, True
        return time.time() - self.since > LEARN and not message["roles"] & {"broadcaster", "moderator", "vip", "subscriber"}, 0

    # ------------------------------------------------------------ what comes in
    def _row(self, message, **more):
        self._number += 1
        login = message.get("login") or message["user"].casefold()
        color = message.get("color") or COLORS[zlib.crc32(login.encode()) % len(COLORS)]
        now = time.time()
        return {"n": self._number, "id": message.get("id") or "", "at": now, "user": message["user"], "login": login, "user_id": message.get("user_id") or "",
                "color": color, "badges": list(message.get("badges") or ()), "pieces": list(message.get("pieces") or [{"type": "text", "text": message["text"]}]),
                "text": message["text"], "roles": set(message.get("roles") or ()), "kind": message.get("kind") or "text", "from": message.get("from") or "", "months": message.get("months", 0),
                "ours": False, "first": False, "allowed": False, "gone": "", "mark": "", "until": 0.0, "place": now, "event": "", "held": False, "ask": None,
                "reply": message.get("reply") if (message.get("reply") or {}).get("text") else None, **more}

    def _add(self, row):
        self.rows.append(row)
        for one in list(self.shows):
            one.added(row)
        self.to_obs()
        return row

    def seen(self, message, ours):
        """A message in chat, for the Twitch plugin."""
        if not message["text"]:
            return
        row = self._row(message, ours=ours)
        key = self.plugin.twitch.reward_key(self.api.id, message.get("reward")) if hasattr(self.plugin.twitch, "reward_key") else ""
        item = self.plugin.item(key) if key else None
        row["held"] = item is not None and any(action["do"] in ("chat_mark", "chat_one") and action["message"] == "text" for action in every(item["do"]))
        if not ours:
            quiet, self._said_at = row["at"] - self._said_at > QUIET_FOR, row["at"]
            self.api.after(LOOK_AFTER, lambda: self._for_me(row, quiet))
        away = 0
        if not row["from"] and not ours:
            row["first"], away = self._is_first(message)
            self._people.pop(row["user"].casefold(), None)
            self._people[row["user"].casefold()] = row
            while len(self._people) > 2000:
                del self._people[next(iter(self._people))]
        if row["held"]:                         # (it was highlighted already: Twitch can tell that first)
            made = next((one for one in reversed(self.rows) if not one["id"] and one["user"] == row["user"] and not one["event"] and
                         same(one["text"], row["text"]) and row["at"] - one["at"] < 30), None)
            if made is not None:
                made.update({key: row[key] for key in ("id", "user_id", "login", "color", "badges", "pieces", "roles")})
                self._changed(made)
                return
        self._add(row)
        self.plugin.wall.seen(row)
        if row["first"] or away:
            self.plugin.alert_list.chatter(row, away)

    def heard(self, message):
        """(After the rules looked at it, see plugin.heard.)"""
        name = message["user"].casefold()
        until, then = self.waiting.get(name, (0, None))
        if then is None or message["text"].startswith("!"):
            return
        row = self.find(message["id"])
        if row is not None and not row["gone"] and not message["blocked"]:
            del self.waiting[name]
            if time.time() < until:
                then(row)

    # ------------------------------------------------------------ what's for the user
    @property
    def mine(self):
        """What to look for in a message (a compiled pattern), or None."""
        key = (self.plugin.streamer, self.rule("me_at"), self.rule("me_name"), self.rule("my_words"), tuple(self.rule("my_list")))
        if self._mine[0] != key:
            me, at, name, words, them = key
            found = [r"@" + re.escape(me)] * at + [r"(?<![\w@])" + re.escape(me)] * name
            if words:
                found += [r"(?<!\w)" + r"\s+".join(map(re.escape, one.split())) for one in sorted(them, key=len, reverse=True) if one.strip()]
            self._mine = key, re.compile("(?:" + "|".join(found) + r")(?!\w)", re.I) if found else None
        return self._mine[1]

    def is_mine(self, row):
        """Does it light up in the tool?"""
        return not row["event"] and not row["ours"] and not row["gone"] and row["login"] != self.plugin.streamer.casefold() and \
            self.mine is not None and self.mine.search(row["text"]) is not None

    def _for_me(self, row, quiet):
        """(A moment later: then the rules have looked at it.)"""
        if row["gone"] or row["login"] == self.plugin.streamer.casefold() or not (
                self.is_mine(row) or self.rule("ping_first") and row["first"] or self.rule("ping_quiet") and quiet):
            return
        host = self.api.tool("chat")
        if host is not None and not host.shown:
            self.unseen += 1
            host.set_count(self.unseen)
        self.ring()

    def looked(self):
        """The tool is seen."""
        self.unseen = 0
        host = self.api.tool("chat")
        if host is not None:
            host.set_count(0)

    def asked(self, question):
        if self.rule("ping_questions"):
            self.ring()

    def ring(self, test=False):
        """The sound, if the user wants that. Returns False if it can't be played."""
        now = time.monotonic()
        if not test and (not self.rule("ping") or now - self._rang < self.rule("ping_apart")):
            return True
        self._rang = now
        path = self.rule("ping_file") if self.rule("ping_sound") == "file" else sound_file(self.api.data_dir, self.rule("ping_sound"))
        return bool(path) and self.api.play_sound(path, self.rule("ping_loud"))

    def find(self, mid):
        return next((row for row in reversed(self.rows) if row["id"] == mid), None) if mid else None

    def alert(self, about):
        """A sub, a raid and so on."""
        if about["kind"] in KINDS and self.rule("events") and not (about["kind"] == "sub" and about.get("gift")):
            text = about_alert(about)[0]
            if about["kind"] == "sub" and about.get("message"):
                text += f": “{about['message'][:300]}”"
            self._add(self._row({"user": about["user"] or "Someone", "text": text, "user_id": about.get("user_id", "")}, event=about["kind"]))

    def wanted(self):
        """The alerts to hear about, if Twitch allowed them already."""
        return [kind for kind in KINDS if not self.plugin.alert_list.missing(kind)] if self.rule("events") else []

    # ------------------------------------------------------------ what's taken away
    def _changed(self, row):
        for one in list(self.shows):
            one.changed(row)
        self.to_obs()

    def take_away(self, why, mid="", user_id="", everything=False):
        """Messages aren't in the chat any more: this one, all of a viewer, or all."""
        self.plugin.questions.gone(mid, user_id)
        self.plugin.read_aloud.take_away(mid, user_id, everything)
        for row in self.rows:
            if not row["event"] and not row["gone"] and (everything or mid and row["id"] == mid or user_id and row["user_id"] == user_id):
                row["gone"] = why
                if self.one is row:
                    self.show_one(None)
                self._answer(row, False)
                self._changed(row)

    def gone(self, what):
        """From the Twitch plugin."""
        if what.get("id"):
            self.take_away("deleted", mid=what["id"])
        elif what.get("user_id"):
            self.take_away("timeout", user_id=what["user_id"])
        else:
            self.take_away("chat cleared", everything=True)

    def back(self, mid):
        """It couldn't be deleted after all."""
        row = self.find(mid)
        if row is not None and row["gone"]:
            row["gone"] = ""
            self._changed(row)

    # ------------------------------------------------------------ on stream
    @property
    def obs(self):
        found = self.api.shared("obs", "chat")
        return found if hasattr(found, "one_link") else None

    @property
    def scenes(self):
        """The names of the scenes in OBS, and the one that's on ("": not known)."""
        effects = self.plugin.effects
        scenes = getattr(getattr(effects, "plugin", None), "scenes", None)
        return (list(scenes.names), scenes.now or "") if scenes is not None and effects.connected else ([], "")

    def _is_marked(self, row):
        return bool(row["mark"]) and (not row["until"] or time.time() < row["until"])

    def mark_of(self, row):
        """The colour of its highlight in OBS, or ""."""
        if self._is_marked(row):
            return row["mark"]
        roles = row["roles"]
        by_itself = self.rule("mark_subs") and "subscriber" in roles or self.rule("mark_vips") and "vip" in roles or \
            self.rule("mark_mods") and "moderator" in roles or self.rule("mark_first") and row["first"] or \
            self.rule("mark_twitch") and row["kind"] == "channel_points_highlighted"
        return GOLD if by_itself and not row["ours"] and not row["from"] else ""

    def why_not(self, row):
        """Why it isn't on stream, or ""."""
        if row["event"] or row["ask"]:
            return "that's only here"
        if row["gone"]:
            return "it was taken away"
        if self._is_marked(row):
            return ""
        if row["held"]:
            return "it's for a reward"
        names = {name.strip().lstrip("@").casefold() for name in self.rule("names")}
        if row["login"].casefold() in names or row["user"].casefold() in names:
            return "never this name"
        if row["ours"]:
            return "what the bot says" if self.rule("no_bot") else ""
        if self.rule("no_commands") and COMMAND.match(row["text"]):
            return "a command"
        if self.rule("no_others") and row["from"]:
            return "from another channel"
        if self.rule("no_links") and links(row["text"]):
            return "a link"
        if self.rule("no_first") and row["first"] and not row["allowed"]:
            return "a first message: allow it"
        return ""

    def for_obs(self, row, mark):
        parts, only = self.emotes.parts(row["pieces"], large=True)
        badges = [self.badge(row, one) for one in row["badges"]] if self.rule("badges") else []
        return {"id": row["n"], "place": row["place"], "user": row["user"], "color": readable(row["color"]), "badges": [link for link in badges if link],
                "parts": [{key: value for key, value in part.items() if key != "m"} for part in parts], "mark": mark, "big": only and self.rule("large"),
                **({"label": row["label"]} if row.get("label") else {}),
                **({"reply": {"user": row["reply"]["user"], "text": row["reply"]["text"][:200]}} if row.get("reply") and self.rule("replies") else {})}

    def badge(self, row, name):
        """The link to the picture of a badge, or "". (Those of another channel aren't known, but Twitch's own are.)"""
        if row["from"] and name.partition("/")[0] in ("subscriber", "bits", "founder"):
            return ""
        return self.pictures.get(name, "")

    def why_hidden(self):
        """Why the chat isn't on stream now, or ""."""
        if self.rule("hidden"):
            return "you hid it"
        if self.rule("away") and (self.api.starting_soon is not None or self.api.on_break is not None):
            return "“Starting soon…” or “Break…” is on"
        now = self.scenes[1]
        if self.rule("scenes_on") and self.rule("scenes") and now and now not in self.rule("scenes"):
            return f"not in the scene {now}"
        if self.rule("quiet") and time.time() - self._last > self.rule("quiet"):
            return "nobody said anything for a while"
        return ""

    def to_obs(self):
        obs = self.obs
        if obs is None:
            return
        now, fade, shown = time.time(), self.rule("fade"), []
        for row in self.rows:
            if not self.why_not(row):
                self._last = max(self._last, now if self._is_marked(row) and row["until"] else row["place"])
                if not fade or now - row["place"] < fade or self._is_marked(row) and row["until"]:
                    shown.append(row)
        shown = sorted(shown, key=lambda row: row["place"])[-self.rule("most"):]
        cut = [row["n"] for row in self.rows if row["gone"]][-50:]
        one = self.one
        obs.set([self.for_obs(row, self.mark_of(row)) for row in shown], cut, not self.why_hidden(),
                self.for_obs(one, "") if one is not None else None,
                {"look": self.rule("look"), "new": self.rule("new"), "zoom": SIZES[self.rule("size")][1], "emotes": SIZES[self.rule("emote_size")][1]})

    def show_one(self, row, seconds=0):
        """Large, on its own. seconds 0: until it's taken off. row None: nothing."""
        self.one, self._one_until = row, time.time() + seconds if row is not None and seconds else 0.0
        self.to_obs()
        for one in list(self.shows):
            one.one_changed()
        self.plugin.questions.changed()

    def mark(self, row, color, seconds):
        row.update(mark=color, until=time.time() + seconds if seconds else 0.0, place=time.time(), allowed=True)
        self._changed(row)

    def allow(self, row):
        """A first message, on stream."""
        row.update(allowed=True, place=time.time())
        self._changed(row)

    def show(self, on, seconds=0):
        """Show or hide the whole chat. on can be "toggle". seconds: then it goes back."""
        before = not self.rule("hidden")
        on = not before if on == "toggle" else bool(on)
        if seconds and on != before:
            self._shown = time.time() + seconds, before
        elif not seconds:
            self._shown = None
        if on != before:
            self.change_rule("hidden", not on)

    def test(self):
        """Send a test: three messages, only on stream."""
        user = self.plugin.streamer
        for n, (name, text, color, mark) in enumerate((("PixelFox", "that jump was so close", "#ff7f50", ""), ("Zed", "again!", "#5b9bff", ""), (user, SAMPLE, "#ff69b4", GOLD))):
            self.api.after(n * 700, lambda name=name, text=text, color=color, mark=mark: self._add(self._row(
                {"user": name, "text": text, "color": color}, mark=mark, until=time.time() + max(10, self.rule("fade")) if mark else 0.0, allowed=True)))

    # ------------------------------------------------------------ every second
    def look(self):
        now = time.time()
        if self._shown is not None and now >= self._shown[0]:
            before, self._shown = self._shown[1], None
            self.change_rule("hidden", not before)
        if self.one is not None and self._one_until and now >= self._one_until:
            self.show_one(None)
        for name, (until, then) in list(self.waiting.items()):
            if now >= until:
                del self.waiting[name]
                then(None)
        for row in list(self.rows):
            if row["ask"] and now - row["at"] > ANSWER:
                self.answer(row, False)
            elif row["mark"] and row["until"] and now >= row["until"]:
                row["mark"] = ""
                self._changed(row)
        self.emotes.look_again()
        self._look_badges()
        self.to_obs()
        self.plugin.wall.to_obs()
        if self._new and int(now) % 60 == 0:
            self.save()

    def _look_badges(self):
        channel = getattr(self.plugin.twitch, "channel", None)
        if self._asking or not self.plugin.connected or not hasattr(channel, "badge_pictures") or time.monotonic() - self._asked < (BADGES if self.pictures else 60):
            return
        self._asked, self._asking = time.monotonic(), True

        def found(answer, problem):
            self._asking = False
            if answer and not problem:
                before, self.pictures = self.pictures, {name: link for name, link in answer.items() if str(link).startswith("https://")}
                if self.pictures != before:
                    self.refresh()
        channel.badge_pictures(found)

    # ------------------------------------------------------------ in a command or reward (see actions.py)
    def needs(self):
        """(AutoMod is asked about what they typed.)"""
        return {AUTOMOD} if any(action["do"] in ("chat_ask", "read") or action["do"] in ("chat_mark", "chat_one") and action["message"] == "text" for item in self.plugin.doers
                                for action in every(item.get("do", ()))) else set()

    def missing(self, action):
        """What it needs that isn't there, or ""."""
        if self.obs is None and action["do"] != "chat_ask":
            return "the plugin OBS overlay is off"
        if action["do"] != "chat_show" and action.get("message", "text") == "text" and not (self.plugin.twitch is not None and self.plugin.twitch.can(AUTOMOD)):
            return "Twitch has to allow asking AutoMod first"
        return ""

    def act(self, action, run, done):
        """One action of a Run. done(why it can't, or "")."""
        if action["do"] == "chat_ask":
            self.plugin.questions.act(run, done)
        elif self.obs is None:
            run.told("Nothing in OBS: the plugin OBS overlay isn't on, or it's older than 1.6.0.")
            done(NOT_NOW)
        elif action["do"] == "chat_show":
            self.show(action["show"], action["seconds"])
            run.told("The chat is " + ("hidden." if self.rule("hidden") else "shown."))
            done("")
        elif not run.who:
            run.told("Nobody said something: this is for a command or a reward.")
            done("")
        elif run.test:
            self._put(action, self._made(run.who, SAMPLE))
            run.told("It's on your stream now, with an example." if self.obs.watched or self.obs.one_watched else "The chat isn't seen: its source isn't in the scene that's open in OBS.")
            done("")
        elif action["message"] == "reply":
            reply = getattr(run, "reply", None)
            if not reply:
                done("Reply to a message with this.")
                return
            row = next((one for one in reversed(self.rows) if reply["id"] and one["id"] == reply["id"]), None)
            if row is not None and row["gone"]:
                done("That message was deleted.")
                return
            # (It was in chat already, so Twitch let it through.)
            self._ask(action, run, row or self._made(reply["user"], reply["text"]), done)
        elif action["message"] == "next":
            name = run.who.casefold()
            if name in self.waiting:            # (they used it twice: one message for each)
                done("Say something first.")
                return

            def said(row):
                if row is None:
                    done("You didn't say anything.")
                else:
                    self._ask(action, run, row, done)
            self.waiting[name] = time.time() + NEXT, said
        else:
            self._check(action, run, done)

    def _made(self, user, text):
        """A row for what they typed: as they are in chat, if we know that."""
        return self._row({"user": user, "text": text, **self.look_of(user)})

    def look_of(self, user):
        """What we know about how this viewer is shown."""
        known = self._people.get(user.casefold())
        return {key: known[key] for key in ("user_id", "login", "color", "badges", "roles")} if known else {}

    def allowed(self, text, who, roles, done):
        """Can this be on stream? The user's rules and AutoMod look at it. done("no", "allow" (Twitch has to), "failed" or "")."""
        twitch = self.plugin.twitch
        channel = getattr(twitch, "channel", None)
        why = self.plugin.moderation.rule_against(text, who, roles)
        if why or self.rule("no_links") and links(text):
            self.api.log(f"a message of {who} isn't shown: {why or 'a link'}")
            done("no")
        elif channel is None or not self.plugin.connected:
            done("failed")
        elif not twitch.can(AUTOMOD):
            done("allow")
        else:
            channel.automod_allows([text], lambda answer, problem: done("failed" if problem or not answer else "" if answer[0] else "no"))

    def _check(self, action, run, done):
        """What they typed isn't in the chat yet: the user's rules and AutoMod look at it first."""
        text = " ".join(run.values["text"].split())[:500]
        if not text:
            done(NO_TEXT)
            return
        known = self._people.get(run.who.casefold())
        roles = set(run.roles or ()) | (known["roles"] if known else set())

        def checked(why):
            if why:
                done(NOT_ALLOWED if why == "no" else NOT_NOW)
                return
            row = next((one for one in reversed(self.rows) if one["user"].casefold() == run.who.casefold() and not one["event"] and not one["gone"] and not one["ask"]
                        and same(one["text"], text) and time.time() - one["at"] < 60), None)
            self._ask(action, run, row or self._made(run.who, text), done)
        self.allowed(text, run.who, roles, checked)

    def _ask(self, action, run, row, done):
        """Does the user have to say yes?"""
        def allowed(yes=True):
            if yes and not row["gone"]:
                self._put(action, row)
                if action.get("say") and action["message"] == "text" and self.plugin.twitch is not None:
                    self.plugin.twitch.say(f"★ {row['user']}: {row['text']}".replace("{", "("), "", "message")
            done("" if yes and not row["gone"] else NOT_ALLOWED)
        if not action.get("allow"):
            allowed()
            return
        question = {**row, "n": 0, "at": time.time(), "ask": allowed, "mark": "", "held": True, "id": "", "large": action["do"] == "chat_one"}
        self._number += 1
        question["n"] = self._number
        self.api.flash(f"{row['user']} wants a message on stream: see the tool Chat")
        self._add(question)

    def answer(self, row, yes):
        """The user said yes or no to one that waits."""
        ask, row["ask"] = row["ask"], None
        if ask is not None:
            row["gone"] = "allowed" if yes else "not allowed"
            self._changed(row)
            ask(yes)

    def _answer(self, row, yes):
        if row["ask"]:
            self.answer(row, yes)

    def _put(self, action, row):
        if not any(one is row for one in self.rows):
            row["held"] = True                  # (only while it's highlighted, or large)
            self._add(row)
        if action["do"] == "chat_one":
            self.show_one(row, action["seconds"])
        else:
            self.mark(row, action["color"], action["seconds"])

    def close(self):
        self.save()
        if self.obs is not None:
            self.obs.set([], on=False)
