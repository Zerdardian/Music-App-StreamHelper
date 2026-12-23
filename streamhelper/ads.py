"""Ads: while live, Stream helper asks Twitch when the next ad comes (only if a timer goes “Before an ad”, which asks for that
permission). Those timers go that many minutes before it; the tool Chat shows it coming, with Snooze (5 minutes later)."""

import time

from .timers import when

ADS, SNOOZE = "channel:read:ads", "channel:manage:ads"
SLOW, FAST = 60, 10             # seconds between two looks; FAST when one is near
NEAR = 6 * 60                   # seconds
SHOW = 5 * 60                   # the tool shows it from this many seconds before


def words(seconds):
    seconds = max(0, int(seconds))
    if seconds < 120:
        return f"{seconds} seconds"
    minutes = round(seconds / 60)
    return f"{minutes} minute{'s' * (minutes != 1)}"


class Ads:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self.next, self.seconds, self.snoozes, self.snooze_back = 0.0, 0, 0, 0.0
        self.problem = ""
        self.shows = []                 # Chat tools: ads_changed()
        self._gone, self._asking, self._next_look = set(), False, 0.0
        self.api.after(5000, self._step)

    def wanted(self):
        deck = getattr(self.plugin, "deck", None)            # (a key Ads on the Stream Deck)
        return any(timer["on"] and when(timer) == "ads" for timer in self.plugin.settings["timers"]) or deck is not None and (
            deck.wants("ads") or deck.wants("ads:run"))

    def needs(self):
        return {ADS, SNOOZE} if self.wanted() else set()

    @property
    def channel(self):
        return getattr(self.plugin.twitch, "channel", None)

    def _step(self):
        self.api.after(1000, self._step)
        now = time.time()
        if not (self.plugin.live and self.wanted() and self.channel is not None and hasattr(self.channel, "ads")):
            if self.next:
                self.next = 0.0
                self._changed()
            return
        if self.next:
            self._fire(now)
            self._changed()
        if not self._asking and now >= self._next_look:
            self._asking = True
            self.channel.ads(self._got)

    def _got(self, about, problem):
        self._asking = False
        near = about is not None and about["next"] and about["next"] - time.time() < NEAR
        self._next_look = time.time() + (FAST if near else SLOW)
        self.problem = "" if about is not None else "Twitch doesn't allow it yet: log in again." if problem == "permission" else ""
        if about is not None:
            self.next, self.seconds, self.snoozes, self.snooze_back = about["next"], about["seconds"] or self.seconds, about["snoozes"], about["snooze_back"]
            self._fire(time.time())
        self._changed()

    def _fire(self, now):
        left = self.next - now
        if not self.next or left <= 0:
            return
        for timer in self.plugin.settings["timers"]:
            minutes = timer.get("before", 1)
            key = (round(self.next), minutes)
            if timer["on"] and when(timer) == "ads" and left <= minutes * 60 and key not in self._gone:
                self._gone.add(key)
                self.plugin.timers.ad_soon(minutes, {"minutes": words(left), "length": words(self.seconds) if self.seconds else "a short while"})
        if len(self._gone) > 200:
            self._gone.clear()

    def left(self):
        """Seconds until the next ad, or None if none is known."""
        return self.next - time.time() if self.next and self.next > time.time() else None

    def next_words(self):
        left = self.left()
        if self.problem:
            return self.problem
        if not self.plugin.live:
            return "while you're live"
        return f"next ad in {words(left)}" if left is not None else "no ad planned"

    def snooze(self, told=lambda text: None):
        if self.channel is None or not hasattr(self.channel, "snooze"):
            told("Not connected with Twitch.")
            return

        def done(about, problem):
            if about is None:
                told("Twitch doesn't allow it yet: log in again." if problem == "permission" else "It can't be snoozed now.")
                return
            self.next, self.snoozes, self.snooze_back = about["next"], about["snoozes"], about["snooze_back"]
            told(f"The ad comes {words(self.left() or 0)} from now.")
            self._changed()
        self.channel.snooze(done)

    def _changed(self):
        for one in list(self.shows):
            one.ads_changed()
