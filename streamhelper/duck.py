"""Auto-duck: the music softer while the user talks, and if they like while sounds play (such as the SFX channel of Wave Link, as a
source in OBS: "sounds", with a line of its own, "sound_line"). OBS overlay tells how loud the microphone is as OBS hears it (its effects.py,
listen() and level()): the player itself never opens a microphone. A muted microphone is never talking.

The settings are in "duck": what's different from RULES. "line" is where talking starts, on the meter of the page (0 to 1, see
shown()): it's in decibels, from -60 to 0. The page is micpage.py.
"""

import math
import time

RULES = {"on": False, "mic": "", "to": 30, "after": 1.0, "line": 0.55, "live_only": False,
         "sounds_on": False, "sounds": [], "sound_line": 0.35}
TO = {n: f"{n}%" for n in (10, 20, 30, 40, 50, 60, 70)}
AFTER = {0.5: "Half a second", 1.0: "1 second", 1.5: "1.5 seconds", 2.0: "2 seconds", 3.0: "3 seconds", 5.0: "5 seconds"}
DOWN, UP = 0.2, 1.0             # seconds to go softer, and back
EVERY = 100                     # ms between two looks
QUIET_DB = -60.0


def shown(level):
    """A level of OBS (0 to 1) as a place on the meter (0 to 1)."""
    if not level or level <= 0:
        return 0.0
    return max(0.0, min(1.0, (20 * math.log10(level) - QUIET_DB) / -QUIET_DB))


class Duck:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self.ducked = False
        self.now = None                 # where the microphone is on the meter now, or None: not known
        self.sound_now = None           # the same for the loudest of the sounds
        self.heard = ""                 # what made it softer: "talk", "sound" or ""
        self.why = ""                   # why it doesn't work now, or ""
        self._talked = -1e9
        self._listening = False
        self._running = False

    # ------------------------------------------------------------ the settings
    def rule(self, name):
        return self.plugin.settings["duck"].get(name, RULES[name])

    def change_rule(self, name, value):
        self.plugin.settings["duck"][name] = value
        self.plugin.changed()
        self.look()

    @property
    def effects(self):
        return self.plugin.effects

    @property
    def wanted(self):
        """Does it need OBS? (Also while its page is open, for the meter.)"""
        return bool(self.rule("on") and self.rule("mic")) or bool(self.rule("sounds_on") and self.rule("sounds")) or self._page_open()

    def _page_open(self):
        page = getattr(getattr(self.plugin.page, "all", None), "real", None)
        mic = getattr(page, "micpage", None)
        return mic is not None and mic.seen()

    # ------------------------------------------------------------ every so often
    def look(self):
        """(Every second, and when something changed.) Start or stop listening."""
        effects, wanted = self.effects, self.wanted
        if effects is not None and hasattr(effects, "listen") and wanted != self._listening:
            self._listening = wanted
            effects.listen(self.api.id, wanted)
        if not wanted:
            self.now = self.sound_now = None
            self._release()
        elif not self._running:
            self._running = True
            self.api.after(EVERY, self._step)

    def _step(self):
        if not self.wanted:
            self._running = False
            self.look()
            return
        self.api.after(EVERY, self._step)
        effects, mic = self.effects, self.rule("mic")
        if effects is None or not hasattr(effects, "level"):
            self.now, self.why = None, "Turn on the plugin OBS overlay (1.7.0 or newer)."
        elif not effects.connected:
            self.now, self.why = None, "OBS isn't connected: open OBS (OBS overlay connects as for Scenes)."
        elif not mic:
            self.now, self.why = None, "Choose your microphone."
        else:
            level, muted = effects.level(mic)
            self.now = 0.0 if muted else shown(level) if level is not None else None
            self.why = "It's muted in OBS." if muted else "OBS doesn't tell how loud it is yet." if level is None else ""
        self.sound_now = self._sounds(effects)
        live = not (self.rule("live_only") and not self.plugin.live)
        talks = self.rule("on") and live and self.now is not None and self.now >= self.rule("line")
        sounds = self.rule("sounds_on") and live and self.sound_now is not None and self.sound_now >= self.rule("sound_line")
        on = (self.rule("on") or self.rule("sounds_on")) and live
        if talks or sounds:
            self._talked = time.monotonic()
            self.heard = "talk" if talks else "sound"
            if not self.ducked:
                self.ducked = True
                self.plugin.soften("duck", self.rule("to") / 100, DOWN)
        elif self.ducked and (not on or time.monotonic() - self._talked >= self.rule("after")):
            self._release()

    def _sounds(self, effects):
        """Where the loudest of the chosen sounds is on the meter (a muted one is quiet), or None: not known."""
        if effects is None or not hasattr(effects, "level") or not effects.connected:
            return None
        found = None
        for name in self.rule("sounds"):
            if name == self.rule("mic"):
                continue
            level, muted = effects.level(name)
            if level is not None:
                found = max(found or 0.0, 0.0 if muted else shown(level))
        return found

    def _release(self):
        if self.ducked:
            self.ducked, self.heard = False, ""
            self.plugin.soften("duck", 1, UP)

    def close(self):
        self._release()
        effects = self.effects
        if effects is not None and hasattr(effects, "listen"):
            effects.listen(self.api.id, False)
