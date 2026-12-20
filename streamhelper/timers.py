"""What happens by itself while streaming. A timer is an item (see actions.py) with "name", "every" (minutes), "after" (how
many messages chat needs to have first) and "requests" (only while song requests are open)."""

import time

from .actions import Run, new_item

STEP = 2000                     # ms
BOTS = {"nightbot", "streamelements", "streamlabs", "moobot", "fossabot", "wizebot", "streamerbot", "soundalerts"}


def new_timer(name, *actions, **values):
    return new_item(**{"name": name, "every": 30, "after": 10, "requests": False, "do": list(actions), **values})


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
            ready = [(self._left(timer), n, timer) for n, timer in enumerate(self.list) if timer["on"]]
            ready = [one for one in sorted(ready, key=lambda one: one[:2]) if one[0] <= 0 and not self._why_not(one[2])]
            for _, _, timer in ready[:1 if self.plugin.settings["keep_apart"] else None]:
                self.restart(timer)
                self._last = time.monotonic()
                Run(self.plugin, timer).start()
        self.plugin.time_passed()
        self.api.after(STEP, self._step)
