"""Clips during the break: while "Break…" or "Starting soon" runs, clips of the channel play one after the other in the Clips source of OBS
overlay (1.12.0 or newer, /clips). The clips come from Twitch (the plugin Twitch 1.12.0 or newer: Get Clips, no permission needed),
fetched when a break starts and each hour; or the ones the user picked themselves. Settings: "clips", see RULES. The page is clipspage.py.
The player can't hear a clip end: the next one starts after its length (and a moment to load)."""

import random
import time

RULES = {"on": False, "when": "both", "which": "views30", "order": "shuffle", "longest": 60, "look": "big", "corner": "bottom-right",
         "not_mine": True, "once": True, "music": "softer", "picked": [], "label": True}
WHEN = {"both": "Break and Starting soon", "break": "Only a break", "soon": "Only Starting soon"}
WHICH = {"featured": "Featured clips", "views7": "Most viewed, last 7 days", "views30": "Most viewed, last 30 days",
         "viewsall": "Most viewed, all time", "newest": "Newest", "game": "Of the game I'm playing now"}
ORDER = {"shuffle": "Shuffled", "views": "Most viewed first", "newest": "Newest first"}
LONGEST = {30: "30 seconds", 45: "45 seconds", 60: "60 seconds", 90: "90 seconds", 0: "No limit"}
LOOKS = {"big": "Big", "corner": "In the corner", "wall": "Clip wall"}
CORNERS = {"bottom-right": "Bottom right", "bottom-left": "Bottom left", "top-right": "Top right", "top-left": "Top left"}
MUSIC = {"softer": "Softer (20%)", "pause": "Paused, carries on after the clip", "keep": "Keeps playing", "silent": "Clips without their sound"}
DAYS = {"featured": 0, "views7": 7, "views30": 30, "viewsall": 0, "newest": 60, "game": 0}
SOFTER = 0.2
LOAD = 2.5                      # seconds for Twitch's player to start a clip
GAP = 1.0                       # seconds between two clips
FRESH = 3600                    # seconds: the list from Twitch is fetched again after this
OWNER = "clips"                 # (what makes the music softer, see plugin.soften)
LABELS = {"break": "Be right back", "soon": "Starting soon"}


class BreakClips:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        plugin.settings["clips"] = {**RULES, **(plugin.settings.get("clips") or {})}
        self.found = []                 # what Twitch gave the last time
        self._fetched = (None, 0.0)     # (which, when)
        self._fetching = False
        self.problem = ""
        self.now = None                 # the clip that plays: {..., "number", "until"}
        self._played = set()            # ids, in this stream
        self._paused = False            # did we pause the music?
        self._was_live = False
        self._trying = False            # Try it: one clip, also without a break

    # ------------------------------------------------------------ the settings
    @property
    def rules(self):
        return self.plugin.settings["clips"]

    def rule(self, name):
        return self.rules[name]

    def change(self, **values):
        if "which" in values and values["which"] != self.rule("which"):
            self._fetched = (None, 0.0)
        self.rules.update(values)
        self.plugin.changed()

    # ------------------------------------------------------------ the other plugins
    @property
    def obs(self):
        found = self.api.shared("obs", "clips")
        return found if hasattr(found, "play") else None

    @property
    def channel(self):
        channel = getattr(self.plugin.twitch, "channel", None)
        return channel if hasattr(channel, "clips") else None

    def missing(self):
        """Why clips can't play, or ""."""
        if self.obs is None:
            return "Turn on OBS overlay 1.12.0 or newer: it has the Clips source."
        if self.channel is None:
            return "Turn on the plugin Twitch 1.12.0 or newer (and log in): it gets the clips."
        return ""

    # ------------------------------------------------------------ which clips
    def fetch(self, done=None, which=None):
        """Ask Twitch for the clips of the channel. done(problem) after."""
        channel, which = self.channel, which or self.rule("which")
        if channel is None or self._fetching:
            if done is not None:
                done(self.missing() or "busy")
            return
        self._fetching = True

        def got(found, problem, game_id=""):
            self._fetching = False
            if problem:
                self.problem = "Twitch didn't give the clips: " + problem
            else:
                self.problem = ""
                if which == "game":
                    found = [one for one in found if one["game_id"] == game_id]
                self.found = found
                self._fetched = (which, time.monotonic())
            if done is not None:
                done(self.problem)
            page = self.plugin.page
            if page is not None and hasattr(page, "clips"):
                page.clips.refresh()

        def ask(game_id=""):
            channel.clips(lambda found, problem: got(found or [], problem, game_id), days=DAYS[which], featured=which == "featured")
        if which == "game":
            channel.about(lambda about, problem: ask((about or {}).get("game_id", "")))
        else:
            ask()

    def pool(self):
        """The clips that can play now, in the order they play."""
        rules = self.rules
        clips = [dict(one) for one in rules["picked"]] or list(self.found)
        streamer = self.plugin.streamer.casefold()
        clips = [one for one in clips if (not rules["longest"] or one["seconds"] <= rules["longest"] + .5)
                 and not (rules["not_mine"] and one["by"].casefold() == streamer)]
        if rules["order"] == "shuffle":
            random.shuffle(clips)
        elif rules["order"] == "newest":
            clips.sort(key=lambda one: -one.get("made", 0))
        else:
            clips.sort(key=lambda one: -one.get("views", 0))
        if rules["once"]:
            fresh = [one for one in clips if one["id"] not in self._played]
            if not fresh and clips:
                self._played.clear()            # (all of them were on: again from the start)
                fresh = clips
            clips = fresh
        return clips

    # ------------------------------------------------------------ every second (from the plugin's look)
    def wanted(self):
        """"break" or "soon" while clips should play, else ""."""
        if not self.rule("on"):
            return ""
        when = self.rule("when")
        if self.api.on_break is not None and when in ("both", "break"):
            return "break"
        if self.api.starting_soon is not None and when in ("both", "soon"):
            return "soon"
        return ""

    def look(self):
        live = bool(self.plugin.live)
        if self._was_live and not live:
            self._played.clear()                # (a new stream: they can all play again)
        self._was_live = live
        moment = self.wanted()
        if not moment and not self._trying:
            if self.now is not None:
                self.stop()
            return
        if moment and self._trying:
            self._trying = False
        if self.plugin.shout_clips.busy:    # (a shoutout with a clip shows now; see shoutclips.py)
            return
        which, at = self._fetched
        if not self.rule("picked") and (which != self.rule("which") or time.monotonic() - at > FRESH) and not self._fetching:
            self.fetch()
        if self.now is None or time.monotonic() >= self.now["until"]:
            if self._trying and self.now is not None:
                self.stop()
                return
            self.next(moment)

    def _label(self, moment):
        """(the line on top, seconds left)"""
        if not self.rule("label") or not moment:
            return "", 0
        about = self.api.on_break if moment == "break" else self.api.starting_soon
        text = (about or {}).get("text") if moment == "break" else ""
        return (text or LABELS[moment]), int((about or {}).get("left") or 0)

    def next(self, moment=None):
        """The next clip (also: the Stream Deck's Next clip)."""
        moment = moment if moment is not None else self.wanted()
        obs, clips = self.obs, self.pool()
        if obs is None or not clips:
            if self.now is not None:
                self.stop()
            return False
        clip = clips[0]
        self._played.add(clip["id"])
        label, left = self._label(moment)
        coming = [{"title": one["title"], "picture": one.get("picture", "")} for one in clips[1:5]]
        rules = self.rules
        number = obs.play(clip, rules["look"], rules["corner"], sound=rules["music"] != "silent", label=label, left=left, coming=coming)
        self.now = {**clip, "number": number, "until": time.monotonic() + clip["seconds"] + LOAD + GAP}
        self._music(True)
        return True

    def stop(self):
        obs = self.obs
        if obs is not None and self.now is not None:
            obs.stop(self.now["number"])
        self.now = None
        self._trying = False
        self._music(False)

    def _music(self, on):
        how = self.rule("music")
        if on and how == "softer":
            self.plugin.soften(OWNER, SOFTER)
        elif on and how == "pause" and not self._paused:
            self._paused = bool(self.api.pause())
        elif not on:
            self.plugin.soften(OWNER, 1)
            if self._paused:
                self._paused = False
                self.api.resume()

    def try_it(self, told=lambda text: None):
        """One clip now, in OBS, also without a break."""
        problem = self.missing()
        if problem:
            told(problem)
            return

        def go(problem=""):
            if problem and not self.found:
                told(problem)
                return
            self._trying = True
            if self.next(self.wanted()):
                told(f"Plays “{self.now['title']}” in the Clips source" + ("" if self.obs.watched else
                     " (it isn't in a scene that's open in OBS now)") + ".")
            else:
                self._trying = False
                told("No clip fits what's chosen (Which clips, Longest clip, Leave out mine).")
        if not self.rule("picked") and not self.found:
            self.fetch(go)
        else:
            go()

    def close(self):
        if self.now is not None:
            self.stop()
