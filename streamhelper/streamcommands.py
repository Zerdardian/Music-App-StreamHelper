"""What our own standard commands do (see ours.py for their names and texts). Each gets what was typed after it, the message, and
reply(which of its texts, done=False, **what's filled in)."""

import random
import re
import time
from datetime import datetime

from . import outlet, webhook
from .actions import ALERT_SECONDS
from .ours import MOST_VOLUME
from .words import uptime

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
OFF = {"off", "stop", "end", "back", "over"}
MOST_MINUTES, MOST_SIDES, MOST_DICE = 180, 1000, 10
STEP = 10                       # what !volume + and − do
LOUD = re.compile(r"([+-]?)(\d{0,3})")
DICE = re.compile(r"(?:(\d{1,2})\s*)?d\s*(\d{1,4})|(\d{1,4})", re.I)


def plural(number, word):
    return f"{number} {word}{'s' * (number != 1)}"


def since(then, now=None):
    """Such as "2 years and 3 months", for a time.time()."""
    a, b = datetime.fromtimestamp(then), datetime.fromtimestamp(now or time.time())
    months = max(0, (b.year - a.year) * 12 + b.month - a.month - ((b.day, b.time()) < (a.day, a.time())))
    if months:
        parts = [plural(n, word) for n, word in ((months // 12, "year"), (months % 12, "month")) if n]
    else:
        seconds = max(0, b.timestamp() - a.timestamp())
        days, hours, minutes = int(seconds // 86400), int(seconds // 3600), int(seconds // 60)
        parts = [plural(days, "day") if days else plural(hours, "hour") if hours else plural(minutes, "minute")]
    return " and ".join(parts)


def day(then):
    date = datetime.fromtimestamp(then)
    return f"{date.day} {MONTHS[date.month - 1]} {date.year}"


class StreamCommands:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self._clipping = False
        self.last_clip = None           # {"link", "title", "at": time.monotonic()}, for during the wait
        self.does = {"add": self._change("add"), "edit": self._change("edit"), "delete": self._change("delete"), "break": self._break,
                     "clip": self._clip, "title": self._title, "game": self._game, "uptime": self._uptime, "followage": self._followage,
                     "accountage": self._accountage, "permit": self._permit, "skiptts": self._skiptts, "nowplaying": self._nowplaying, "dice": self._dice, "ball": self._ball,
                     "so": self._so, "pause": self._pause, "play": self._play, "volume": self._volume,
                     "quote": lambda *asked: plugin.quotes.typed(*asked), "ask": lambda *asked: plugin.questions.typed(*asked),
                     "poll": lambda *asked: plugin.polls.typed_poll(*asked), "endpoll": lambda *asked: plugin.polls.typed_end(*asked),
                     "predict": lambda *asked: plugin.polls.typed_predict(*asked),
                     "credits": lambda rest, message, reply: reply("off") if plugin.credits.roll() else reply("", True), "schedule": self._schedule,
                     "commands": self._commands}

    @property
    def channel(self):
        """What the Twitch plugin can do with the channel."""
        return self.plugin.twitch.channel

    def _change(self, what):
        def change(rest, message, reply):
            said, values = self.plugin.chat.from_chat(what, rest)
            if said == "done":
                self.plugin.mod_log.by_chat(what, values.get("command", ""), message.get("user") or message.get("login") or "")
            reply(said, said == "done", **values)
        return change

    @staticmethod
    def _problem(problem, reply):
        reply({"permission": "allow"}.get(problem, "failed"))

    # ------------------------------------------------------------ the break
    def _break(self, rest, message, reply):
        on, word = self.api.on_break, rest.casefold()
        if word in OFF:
            if on:
                self.api.end_break()
            reply("over" if on else "none", bool(on))
            return
        if on:
            reply("already", minutes=self._minutes(on["left"]))
            return
        found = re.match(r"\d{1,4}", word)
        started = self.api.start_break(max(1, min(int(found[0]), MOST_MINUTES)) if found else None)
        now = self.api.on_break
        if started and now:
            reply("done", True, minutes=self._minutes(now["left"]))
        else:
            reply("cant")

    @staticmethod
    def _minutes(seconds):
        return plural(max(1, round(seconds / 60)), "minute")

    def _permit(self, rest, message, reply):
        name = rest.split()[0].lstrip("@") if rest else ""
        if not name:
            reply("how")
            return
        self.plugin.moderation.permit(name)
        reply("done", True, target=name)

    def _skiptts(self, rest, message, reply):
        reader = self.plugin.read_aloud
        if reader.now is None:
            reply("none")
            return
        reader.skip()
        reply("", True)                         # (no answer: the chat stays quiet)

    def _nowplaying(self, rest, message, reply):
        """!nowplaying, !nowplaying on or !nowplaying off: does chat hear about each new song (the plugin Twitch's setting)?"""
        twitch = self.plugin.twitch
        if not hasattr(twitch, "change_announce"):
            return                              # (the plugin Twitch is older than 1.9.0)
        now = twitch.announce
        word = rest.split()[0].casefold() if rest else ""
        on = True if word == "on" else False if word == "off" else now == "off"
        if on and now == "off":
            twitch.change_announce(self.plugin.settings.get("announce_was") or "live")
        elif not on and now != "off":
            self.plugin.settings["announce_was"] = now
            self.plugin.save_soon()
            twitch.change_announce("off")
        reply("on" if on else "off", True)

    # ------------------------------------------------------------ about the stream
    def _clip(self, rest, message, reply):
        if self._clipping:
            return                              # (somebody else just did: it would be the same clip)
        self._clipping = True
        song = self.song_now()                  # (when it was typed: the clip is of the seconds before)

        def made(clip, problem):
            self._clipping = False
            if clip is None:
                reply("offline") if problem == "offline" else self._problem(problem, reply)
                return
            clip = {**clip, "song": song}
            self.last_clip = {**clip, "at": time.monotonic()}
            reply("done", True, **clip)
            self.to_webhook({"user": message["user"], **clip}, message["user_id"])
            self._clip_alert(message["user"], rest)
        # (Twitch needs a few seconds. Only say so if there's something to wait for.)
        if self.plugin.live and self.plugin.twitch.can("clips:edit"):
            reply("start")
        seconds = self.plugin.ours.setting("clip", "length") or 30
        try:
            self.channel.clip(rest, made, seconds=seconds)
        except TypeError:                       # (the Twitch plugin before 1.8.1: always 30 seconds)
            self.channel.clip(rest, made)

    def song_now(self):
        """The song that's playing as "Title by Artist", "" when nothing is (VODs leave the music out, so the clip can say it)."""
        song = self.api.current_song()
        if not song or not song.get("playing"):
            return ""
        return f"{song['title']} by {song['artist']}" if song.get("artist") else song["title"]

    def _clip_alert(self, user, title):
        alerts = self.plugin.obs_alerts
        if self.plugin.ours.setting("clip", "alert") and alerts is not None:
            alerts.show("Clip!", "{user} made a clip" + (f": {title}" if title else ""), user, "!", seconds=ALERT_SECONDS, kind="clip")

    def to_webhook(self, values, user_id="", kept=None, told=lambda problem: None):
        """user_id: of values["user"]. kept: {"link", "text", "name", "picture"}, None: as it was saved."""
        kept = kept or self.plugin.ours.setting("clip", "webhook") or {}
        where = outlet.target(self.plugin, "clips", kept.get("link"))
        if not where:
            return
        fill = self.plugin.ours._fill
        values = {"song": "", **values}
        text = fill(kept.get("text") or webhook.TEXT, {word: webhook.plain(value) for word, value in values.items()})
        if values["song"] and kept.get("song", True) and "{song}" not in (kept.get("text") or ""):
            text += "\n♪ " + webhook.plain(values["song"])
        name = fill(kept.get("name", webhook.NAME), values)

        def done(_, error):
            if error is not None:
                self.api.log(f"the webhook didn't work: {type(error).__name__}")
            told("" if error is None else str(error) or "It didn't work.")

        def send(viewer, problem):              # (without a picture if Twitch doesn't answer)
            picture = viewer["picture"] if viewer else ""
            self.api.run_in_background(lambda: outlet.send(where, text, values, name, picture), done)
        if kept.get("picture", True) and self.plugin.twitch is not None:
            self.channel.viewer(values["user"], send, user_id=user_id)
        else:
            send(None, "")

    def _may_change(self, key, message):
        return "broadcaster" in message["roles"] or message["mod"] and self.plugin.ours.setting(key, "mods")

    def _was(self, key, then):
        """then(what the title or game was, or ""): only asked when the moderator log keeps it (see modlog.py)."""
        if not self.plugin.mod_log.keeps("stream"):
            then("")
            return
        self.channel.about(lambda now, problem: then("" if problem or not now else now.get(key) or ""))

    def _title(self, rest, message, reply):
        if rest and self._may_change("title", message):
            def changed(title, problem, was):
                if problem == "refused":
                    reply("refused")
                elif problem:
                    self._problem(problem, reply)
                else:
                    reply("new", True, title=title)
                    self.plugin.mod_log.stream_changed("title", was, title, message.get("user") or "")
            self._was("title", lambda was: self.channel.change_title(rest, lambda title, problem: changed(title, problem, was)))
            return
        self.channel.about(lambda now, problem: self._problem("", reply) if problem else reply("done", title=now["title"]))

    def _game(self, rest, message, reply):
        if rest and self._may_change("game", message):
            def changed(game, problem, was):
                if problem:
                    self._problem(problem, reply)
                elif not game:
                    reply("none", text=rest)
                else:
                    reply("new", True, game=game)
                    self.plugin.mod_log.stream_changed("game", was, game, message.get("user") or "")
            self._was("game", lambda was: self.channel.change_game(rest, lambda game, problem: changed(game, problem, was)))
            return
        self.channel.about(lambda now, problem: self._problem("", reply) if problem else reply("done", game=now["game"] or "nothing yet"))

    def _uptime(self, rest, message, reply):
        stream = self.plugin.twitch.stream
        if self.plugin.live:
            reply("done", True, uptime=uptime(stream["began"]), game=stream["game"] or "something")
        else:
            reply("offline")

    def _commands(self, rest, message, reply):
        words = self.plugin.command_list.words()
        if words["message"]:
            reply("done", True, **words)
        else:
            reply("none", True)

    def _schedule(self, rest, message, reply):
        schedule = self.plugin.schedule

        def answer():
            if not schedule.read_at:
                reply("failed")
            elif schedule.away():
                reply("vacation", True, back=schedule.word("schedule.back"), next=schedule.word("schedule.next"))
            elif not schedule.coming():
                reply("none", True)
            else:
                reply("done", True, next=schedule.word("schedule.next"), when=schedule.word("schedule.when"), later=schedule.later(),
                      week=schedule.word("schedule.week"))
        if time.time() - schedule.read_at > 120:
            schedule.read(answer)
        else:
            answer()

    # ------------------------------------------------------------ about viewers
    def _about(self, rest, message, reply, follows):
        """Ask Twitch about who they named, or about themselves."""
        name = rest.split()[0].lstrip("@") if rest else ""

        def found(viewer, problem):
            if problem:
                self._problem(problem, reply)
            elif viewer is None:
                reply("nobody", target=name or message["user"])
            elif follows and viewer["own"]:
                reply("own", target=viewer["name"])
            elif follows and viewer["followed"] is None:
                reply("none", target=viewer["name"])
            else:
                then = viewer["followed" if follows else "made"]
                reply("done", True, target=viewer["name"], time=since(then), date=day(then))
        self.channel.viewer(name or message["user"], found, follows, "" if name else message["user_id"])

    def _followage(self, rest, message, reply):
        self._about(rest, message, reply, True)

    def _accountage(self, rest, message, reply):
        self._about(rest, message, reply, False)

    # ------------------------------------------------------------ another streamer
    def _so(self, rest, message, reply):
        name = rest.split()[0].lstrip("@") if rest else ""
        if not name:
            reply("how")
            return

        def found(viewer, problem):
            if problem:
                self._problem("", reply)
            elif viewer is None:
                reply("nobody", target=name)
            else:
                self.plugin.twitch.about(viewer["name"], lambda about: told(viewer, about or {}))

        def told(viewer, about):
            values = {"target": viewer["name"], "link": (about.get("link") or f"twitch.tv/{name.casefold()}").removeprefix("https://").removeprefix("www.")}
            if about.get("game"):
                reply("done", True, game=about["game"], **values)
            else:
                reply("nogame", True, **values)
            if self.plugin.ours.setting("so", "twitch") and self.plugin.live and not viewer["own"]:
                self.channel.shoutout(viewer["id"], lambda ok, problem: problem and self.api.log(f"no shoutout of Twitch for {viewer['name']}: {problem}"))
            if not viewer["own"]:
                self.plugin.shout_clips.shout(viewer, about, "so")
        self.channel.viewer(name, found)

    # ------------------------------------------------------------ the music
    def _pause(self, rest, message, reply):
        reply("done", True) if self.api.pause() else reply("already")

    def _play(self, rest, message, reply):
        song = self.api.current_song()
        name = f"{song['title']} by {song['artist']}" if song and song.get("artist") else song["title"] if song else ""
        if song is None:
            reply("nothing")
        elif song["playing"]:
            reply("already", song=name)
        else:
            self.api.resume()
            reply("done", True, song=name)

    def _volume(self, rest, message, reply):
        now, typed = self.api.volume, rest.replace("%", "").replace("−", "-").replace(" ", "")
        most = 100 if "broadcaster" in message["roles"] else self.plugin.ours.setting("volume", "most") or MOST_VOLUME
        if not typed:
            reply("done", volume=now)
            return
        found = LOUD.fullmatch(typed)
        if found is None:
            reply("how", most=most)
            return
        by, number = found[1], int(found[2] or STEP)
        if by == "-":
            new = max(0, now - number)
        elif by:                                # (never softer because it's above the most already)
            new = max(now, min(most, now + number))
        else:
            new = min(most, number)
        self.api.set_volume(new)
        reply("new", True, volume=new)

    # ------------------------------------------------------------ for fun
    def _dice(self, rest, message, reply):
        found = DICE.fullmatch(rest) if rest else None
        dice, sides = (1, 6) if not rest else (int(found[1] or 1), int(found[2] or found[3])) if found else (0, 0)
        if not 1 <= dice <= MOST_DICE or not 2 <= sides <= MOST_SIDES:
            reply("how")
            return
        thrown = [random.randint(1, sides) for _ in range(dice)]
        reply("done", True, dice=f"{dice}d{sides}", number=f"{sum(thrown)} ({' + '.join(map(str, thrown))})" if dice > 1 else thrown[0])

    def _ball(self, rest, message, reply):
        reply("done", True, text=rest) if rest else reply("how")
