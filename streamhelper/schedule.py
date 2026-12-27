"""Your stream schedule on Twitch: Settings › Schedule (schedulepage.py) shows it and changes it, !schedule says it in chat, the
{schedule.…} words put it in any text, and once a week it can be posted on Discord (with the webhook of the live message, or one of
its own). Twitch keeps it: every change goes there, and it's read from there again.

Twitch allows weekly streams for everybody, but one that isn't weekly, and moving a stream to another time, only for partners and
affiliates: a weekly one that moves is taken off and put back at its new time.
"""

import os
import time
import winreg
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

from . import outlet, secret, webhook

SCHEDULE = "channel:manage:schedule"
AGAIN = 15 * 60                 # seconds between reading it from Twitch
STEP = 60                       # seconds between two looks (a post on Discord, reading it again)
FRESH = 120                     # seconds: !schedule reads it again if it's older
WEEK = 7 * 86400
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
LENGTHS = (30, 60, 90, 120, 150, 180, 240, 300, 360, 480, 600, 720)     # minutes (Twitch: 30 to 1380)
RULES = {"post": False, "post_day": 0, "post_time": "12:00", "own_hook": False, "used": False, "posted": ""}
WORDS = [("schedule.next", "your next stream, such as “Wednesday 20:00 – League of Legends”"),
         ("schedule.when", "when that is, such as “in 2 days”"),
         ("schedule.week", "your streams of the coming 7 days"),
         ("schedule.back", "when your vacation ends, such as “6 January”, or nothing")]
PURPLE = 0x9146FF
MAPPING = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Globalization", "Time Zone", "timezoneMapping.xml")
_zone = None


def time_zone():
    """The name of this PC's time zone as Twitch wants it, such as "Europe/Berlin": Windows has a list from its own names to those."""
    global _zone
    if _zone is None:
        _zone = "UTC"
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\TimeZoneInformation") as key:
                windows = winreg.QueryValueEx(key, "TimeZoneKeyName")[0]
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International\Geo") as key:
                    region = str(winreg.QueryValueEx(key, "Name")[0]).upper()
            except OSError:
                region = ""
            found = {}
            for one in ET.parse(MAPPING).getroot().iter("MapTZ"):
                if one.get("WinID") == windows:
                    found.setdefault(one.get("Region"), one.get("TZID"))
            _zone = found.get(region) or found.get("001") or "UTC"
        except (OSError, ET.ParseError):
            pass
    return _zone


def local(moment):
    return datetime.fromtimestamp(moment)


def day_time(moment, short=False):
    """"Wednesday 20:00", and with the date when it's more than 6 days away. short: "Wed 20:00"."""
    then = local(moment)
    day = DAYS[then.weekday()][:3] if short else DAYS[then.weekday()]
    if moment - time.time() > 6 * 86400:
        day += f" {then.day} {MONTHS[then.month - 1][:3] if short else MONTHS[then.month - 1]}"
    return f"{day} {then:%H:%M}"


def date(moment):
    then = local(moment)
    return f"{then.day} {MONTHS[then.month - 1]}"


def in_words(moment):
    """"now", "in 2 hours", "tomorrow at 20:00", "in 3 days"."""
    now = datetime.now()
    then = local(moment)
    seconds = moment - time.time()
    if seconds <= 0:
        return "now"
    if seconds < 3600:
        return f"in {max(1, round(seconds / 60))} minutes"
    days = (then.date() - now.date()).days
    if days == 0:
        hours = round(seconds / 3600)
        return f"in {hours} hour{'s' * (hours != 1)}"
    if days == 1:
        return f"tomorrow at {then:%H:%M}"
    return f"in {days} days"


def next_day(weekday, hour, minute):
    """time.time() of the next such day and time from now (this week, or the next one)."""
    now = datetime.now()
    then = now.replace(hour=hour, minute=minute, second=0, microsecond=0) + timedelta(days=(weekday - now.weekday()) % 7)
    if then <= now + timedelta(minutes=1):
        then += timedelta(days=7)
    return then.timestamp()


def length_words(minutes):
    hours, minutes = divmod(int(minutes), 60)
    return " ".join(part for part in (f"{hours} h" if hours else "", f"{minutes} min" if minutes else "")) or "0 min"


def why(problem):
    """What Twitch said, for the user."""
    text = (problem or "").casefold()
    if problem == "permission":
        return "Twitch has to allow changing your schedule first (Allow…)."
    if "overlap" in text:
        return "Twitch says it overlaps another stream in your schedule."
    if "partner" in text or "affiliate" in text:
        return "Twitch allows that only for partners and affiliates: a stream that isn't weekly, or a new time for one."
    if "automod" in text or "title" in text:
        return "Twitch doesn't accept that title."
    if "maximum" in text:
        return "Your schedule is full (365 streams)."
    if "past" in text:
        return "That time has gone already."
    if problem == "offline" or problem == "failed":
        return "Twitch didn't answer. Try it again in a moment."
    return f"Twitch said no: {problem}." if problem not in ("", "refused") else "Twitch said no."


class Schedule:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self.segments = []              # from Twitch, see schedule() of its channel.py: every week of a weekly stream is one
        self.vacation = None            # (start, end) or None
        self.read_at = 0.0              # time.time() when it was read, 0: not yet
        self.problem = ""               # why it couldn't be read the last time
        self.shows = []                 # pages that show it: their schedule_changed()
        self._file = os.path.join(self.api.data_dir, "schedule_webhook.bin")
        self._link = None
        self._waiting = []              # done() of those who wait for it to be read
        self._asking = False
        self.api.after(8000, self._step)

    # ------------------------------------------------------------ the settings
    def rule(self, name):
        return self.plugin.settings["schedule"].get(name, RULES[name])

    def change_rule(self, name, value):
        self.plugin.settings["schedule"][name] = value
        self.plugin.changed()

    def used(self):
        """The page was opened: from now on Twitch is asked for the permission to change it (see needs())."""
        if not self.rule("used"):
            self.change_rule("used", True)
            self.plugin.needs_changed()

    def needs(self):
        return {SCHEDULE} if self.rule("used") else set()

    @property
    def channel(self):
        channel = getattr(self.plugin.twitch, "channel", None)
        return channel if hasattr(channel, "schedule") else None

    def can_change(self):
        twitch = self.plugin.twitch
        return twitch is not None and self.channel is not None and twitch.can(SCHEDULE)

    @property
    def own_link(self):
        if self._link is None:
            self._link = secret.load(self._file)
        return self._link

    def set_own_link(self, link):
        """Returns why it can't be this one, or ""."""
        link = link.strip()
        if link and not webhook.DISCORD.fullmatch(link):
            return webhook.problem(link) or "That's not the link of a Discord webhook. Copy it there with “Copy Webhook URL”."
        if link != self.own_link:
            self._link = link
            secret.save(self._file, link, self.api.log)
        return ""

    def link(self):
        """The webhook that the week is posted with."""
        return self.own_link if self.rule("own_hook") else self.plugin.discord.link

    # ------------------------------------------------------------ reading it
    def read(self, done=None):
        """Ask Twitch for it again. done(): once it's there (or didn't come)."""
        if done is not None:
            self._waiting.append(done)
        if self._asking:
            return
        channel = self.channel
        if channel is None:
            self.problem = "Twitch" if self.plugin.twitch is None else "old"
            self._over()
            return
        self._asking = True

        def got(answer, problem):
            self._asking = False
            if answer is None:
                self.problem = problem or "failed"
            else:
                self.segments = sorted(answer["segments"], key=lambda one: one["start"])
                self.vacation, self.read_at, self.problem = answer["vacation"], time.time(), ""
            self._over()
        channel.schedule(got)

    def _over(self):
        waiting, self._waiting = self._waiting, []
        for done in waiting:
            done()
        self.changed()

    def changed(self):
        self.shows = [page for page in self.shows if page.alive()]
        for page in self.shows:
            page.schedule_changed()

    def _step(self):
        self.api.after(STEP * 1000, self._step)
        if self.plugin.connected and time.time() - self.read_at > AGAIN:
            self.read()
        self._post_if_due()

    # ------------------------------------------------------------ what's in it
    def away(self, moment=None):
        """Is that time (now) in the vacation?"""
        moment = time.time() if moment is None else moment
        return self.vacation is not None and self.vacation[0] <= moment < self.vacation[1]

    def coming(self, within=None):
        """The streams that will be, first first (not those that are canceled, or in the vacation)."""
        now = time.time()
        return [one for one in self.segments if not one["canceled"] and not self.away(one["start"]) and (one["end"] or one["start"]) > now
                and (within is None or one["start"] - now < within)]

    def rows(self):
        """For the table: one row per stream (a weekly one once, with its next week): {**segment, "next": the next week that isn't
        canceled, or None}, in order of when they come."""
        found = {}
        for one in self.segments:
            row = found.setdefault(one["series"], {**one, "next": None})
            if row["next"] is None and not one["canceled"]:
                row["next"] = one
        return sorted(found.values(), key=lambda row: (row["next"] or row)["start"])

    def skipped(self, within=14 * 86400):
        """Weeks that are canceled, coming soon."""
        now = time.time()
        return [one for one in self.segments if one["canceled"] and one["start"] - now < within]

    @staticmethod
    def about(one, short=False):
        """"Wednesday 20:00 – League of Legends"."""
        what = one["game"] or one["title"] or "a stream"
        return f"{day_time(one['start'], short)} {what}" if short else f"{day_time(one['start'])} – {what}"

    def word(self, name):
        """{schedule.next}, {schedule.when}, {schedule.week}, {schedule.back}."""
        key = name.casefold().partition(".")[2]
        coming = self.coming()
        if key == "back":
            return date(self.vacation[1]) if self.vacation is not None and self.vacation[1] > time.time() else ""
        if not coming:
            return "not planned yet" if key != "week" else "nothing planned"
        if key == "when":
            return in_words(coming[0]["start"])
        if key == "week":
            week = self.coming(WEEK)
            return " · ".join(self.about(one, True) for one in week) if week else "nothing this week"
        return self.about(coming[0])

    def later(self):
        """For !schedule: "Then Sunday 15:00 – Music. Friday is off this week." (or "")."""
        coming, said = self.coming(), []
        if len(coming) > 1 and coming[1]["start"] - time.time() < WEEK:
            said.append(f"Then {self.about(coming[1])}.")
        off = [one for one in self.skipped(WEEK)]
        if off:
            days = sorted({DAYS[local(one["start"]).weekday()] for one in off})
            said.append(f"{' and '.join(days)} {'is' if len(days) == 1 else 'are'} off this week.")
        return " ".join(said)

    def week_post(self):
        """The message on Discord: the coming 7 days."""
        now, lines = time.time(), []
        for one in self.segments:
            if one["start"] - now >= WEEK or (one["end"] or one["start"]) <= now:
                continue
            what = " · ".join(part for part in (day_time(one["start"], True), one["game"], one["title"]) if part)
            lines.append(f"~~{webhook.plain(what)}~~ off this week" if one["canceled"] or self.away(one["start"]) else webhook.plain(what))
        if self.away():
            lines.insert(0, f"On vacation until {date(self.vacation[1])}.")
        login = (getattr(self.plugin.twitch, "login", "") or self.plugin.streamer).casefold().replace(" ", "")
        card = {"title": "This week on stream", "description": "\n".join(lines) or "No streams planned this week.", "color": PURPLE,
                "url": f"https://twitch.tv/{login}"}
        return {"content": "", "embeds": [card], "allowed_mentions": {"parse": []}}

    # ------------------------------------------------------------ the week on Discord
    def _post_if_due(self):
        if not self.rule("post") or not outlet.target(self.plugin, "schedule", self.link()):
            return
        now = datetime.now()
        week = f"{now.isocalendar()[0]}-{now.isocalendar()[1]}"
        try:
            hour, minute = (int(part) for part in self.rule("post_time").split(":"))
        except ValueError:
            hour, minute = 12, 0
        if self.rule("posted") == week or now.weekday() != self.rule("post_day") or (now.hour, now.minute) < (hour, minute):
            return
        self.change_rule("posted", week)
        self.read(lambda: self.post(lambda problem: self.api.log(f"the week on Discord: {problem or 'posted'}")))

    def post(self, told):
        """Post the week now (through the Discord bot when it has a channel for it). told(problem or "")."""
        link = outlet.target(self.plugin, "schedule", self.link())
        if not link:
            told("There's no webhook yet.")
            return
        body = {**self.week_post(), **self.plugin.webhooks.username("schedule")}
        if outlet.via_bot(link) and outlet.is_forum(link):
            body = {**body, "thread_name": "📅 The week"}
        self.api.run_in_background(lambda: outlet.post(link, body), lambda answer, error: told(str(error) if error else ""))

    def same_look(self, told):
        """Put the name and picture of the live message (Settings › Discord) on the own webhook too."""
        discord, link = self.plugin.discord, self.own_link
        if not link:
            told("Fill in its link first.")
            return
        name, picture = discord.rule("name"), discord.picture
        png = b""
        if picture:
            try:
                with open(picture, "rb") as f:
                    png = f.read()
            except OSError:
                pass
        if not name and not png:
            told("The live message has no name or picture of its own yet (Settings › Discord).")
            return
        self.api.run_in_background(lambda: webhook.look(link, name, png), lambda answer, error: told(str(error) if error else ""))

    # ------------------------------------------------------------ changing it on Twitch
    def _then(self, done):
        """done(problem or ""), after reading it again."""
        def over(answer, problem):
            if problem:
                self.api.log(f"the schedule didn't change: {problem}")
                done(why(problem))
            else:
                self.read(lambda: done(""))
        return over

    def add(self, start, minutes, weekly, title, game_id, done):
        self.channel.add_to_schedule(start, time_zone(), minutes, weekly, title, game_id, self._then(done))

    def change(self, row, start, minutes, weekly, title, game_id, done):
        """Another time is: take it off and put it back (Twitch can't move a weekly one); otherwise change it there."""
        channel, now = self.channel, row["next"] or row
        if abs(start - now["start"]) >= 60 or weekly != row["weekly"]:
            def removed(answer, problem):
                if problem:
                    done(why(problem))
                    return

                def added(answer, problem):
                    if problem:                 # (put the old one back)
                        channel.add_to_schedule(now["start"], time_zone(), self._minutes(row), row["weekly"], row["title"], row["game_id"],
                                                lambda *ignored: self.read())
                        done(why(problem))
                    else:
                        self.read(lambda: done(""))
                channel.add_to_schedule(start, time_zone(), minutes, weekly, title, game_id, added)
            channel.remove_from_schedule(row["id"], removed)
            return
        values = {"duration": max(30, min(1380, int(minutes))), "title": title[:140], "category_id": game_id or "", "timezone": time_zone()}
        channel.change_in_schedule(row["id"], self._then(done), **values)

    @staticmethod
    def _minutes(one):
        return max(30, round(((one["end"] or one["start"] + 7200) - one["start"]) / 60))

    def skip_next(self, row, done):
        """Not this week: Twitch cancels the next week of a weekly one."""
        one = row["next"] or row
        self.channel.change_in_schedule(one["id"], self._then(done), is_canceled=True)

    def undo_skip(self, one, done):
        self.channel.change_in_schedule(one["id"], self._then(done), is_canceled=False)

    def remove(self, row, done):
        self.channel.remove_from_schedule(row["id"], self._then(done))

    def set_vacation(self, start, end, done):
        """start and end: time.time(), or None: no vacation."""
        self.channel.vacation(start, end, time_zone(), self._then(done))

    def find_games(self, name, done):
        """done([{"id", "name"}])."""
        channel = self.channel
        if channel is None or not hasattr(channel, "find_games"):
            done([])
            return
        channel.find_games(name, lambda found, problem: done(found or []))
