"""What happens by itself while streaming. A timer is an item (see actions.py) with "name", "every" (minutes), "after" (how
many messages chat needs to have first) and "requests" (only while song requests are open). "when" says when it goes: "every" those
minutes, "start" when the stream starts, "end" when it ends, or "ads" "before" minutes before an ad (see ads.py)."""

import time

from .actions import Run, new_item

STEP = 2000                     # ms
WHEN = {"every": "Every … minutes", "start": "When the stream starts", "end": "When the stream ends", "ads": "Before an ad"}
BEFORE = (1, 2, 3, 5)           # minutes before an ad
BOTS = {"nightbot", "streamelements", "streamlabs", "moobot", "fossabot", "wizebot", "streamerbot", "soundalerts"}


def new_timer(name, *actions, **values):
    return new_item(**{"name": name, "when": "every", "every": 30, "after": 10, "requests": False, "before": 1, "do": list(actions), **values})


def when(timer):
    return timer.get("when", "every")


def how_often(timer):
    """For the list."""
    kind = when(timer)
    return {"start": "At the start", "end": "At the end", "ads": f"{timer.get('before', 1)} min before ads"}.get(kind) or f"{timer['every']} min"


class Timers:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self._began = {}                # id -> when its time started to run (time.monotonic())
        self._heard = {}                # id -> how many messages since
        self._last = -1e9               # when the last one went
        self._step()

    @property
    def list(self):
        return self.plugin.settings["timers"]

    def heard(self, message):
        """Somebody said something. (The streamer and well-known bots don't count: that can be an empty room.)"""
        if "broadcaster" not in message["roles"] and message["user"].casefold() not in BOTS:
            for timer in self.list:
                self._heard[timer["id"]] = self._heard.get(timer["id"], 0) + 1

    def restart(self, *timers):
        for timer in timers or self.list:
            self._began[timer["id"]] = time.monotonic()
            self._heard[timer["id"]] = 0

    # ------------------------------------------------------------ when
    def stream_started(self):
        self._go("start")

    def stream_ended(self):
        self._go("end")

    def ad_soon(self, minutes, values):
        """An ad starts in minutes (see ads.py): those that go that many minutes before it."""
        self._go("ads", lambda timer: timer.get("before", 1) == minutes, values)

    def _go(self, kind, also=lambda timer: True, values=None):
        for timer in self.list:
            if timer["on"] and when(timer) == kind and also(timer):
                Run(self.plugin, timer, values=values).start()

    def why_off(self):
        """Why no time runs now, or ""."""
        settings = self.plugin.settings
        if settings["paused"]:
            return "paused"
        if not self.plugin.connected:
            return "not connected"
        return "when you're live" if settings["live_timers"] and not self.plugin.live else ""

    def _left(self, timer):
        """Seconds until its time."""
        return self._began.setdefault(timer["id"], time.monotonic()) + timer["every"] * 60 - time.monotonic()

    def _apart(self):
        """Seconds until another one can go, after the last one."""
        settings = self.plugin.settings
        return self._last + settings["apart"] * 60 - time.monotonic() if settings["keep_apart"] else 0

    def _why_not(self, timer):
        """Its time has come, but: why it waits, or ""."""
        missing = timer["after"] - self._heard.get(timer["id"], 0)
        if timer["requests"] and not self.plugin.request_word():
            return "requests closed"
        if missing > 0:
            return f"{missing} more message{'s' * (missing != 1)}"
        if self.plugin.settings["not_away"] and (self.api.starting_soon or self.api.on_break):
            return "after the break" if self.api.on_break else "after the start"
        return ""

    def next(self, timer):
        """In words, when it goes."""
        kind = when(timer)
        if kind != "every":
            return "off" if not timer["on"] else self.plugin.ads.next_words() if kind == "ads" else (
                "when you go live" if kind == "start" else "when it ends")
        why = "off" if not timer["on"] else self.why_off()
        if why:
            return why
        left = self._left(timer)
        if left <= 0:
            why = self._why_not(timer)
            if why:
                return why
            left = self._apart()
        return f"in {-int(-left // 60)} min" if left > 60 else "in a minute"

    def _step(self):
        if self.why_off() in ("paused", "when you're live"):
            self.restart()                      # (their time starts when the stream does)
        elif not self.why_off() and self._apart() <= 0:
            ready = [(self._left(timer), n, timer) for n, timer in enumerate(self.list) if timer["on"] and when(timer) == "every"]
            ready = [one for one in sorted(ready, key=lambda one: one[:2]) if one[0] <= 0 and not self._why_not(one[2])]
            for _, _, timer in ready[:1 if self.plugin.settings["keep_apart"] else None]:
                self.restart(timer)
                self._last = time.monotonic()
                Run(self.plugin, timer).start()
        self.plugin.time_passed()
        self.api.after(STEP, self._step)
