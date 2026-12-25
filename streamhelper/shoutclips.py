"""A shoutout with a clip: !so name (and if the user likes, a raid's shoutout and the Shoutout button in Events) also shows the other
streamer on stream, with one of their clips, in OBS overlay's Clips source (the same one as clips during the break, breakclips.py).
It waits for its turn with the alerts (Alerts._next), so there are never two at once. Settings: "shout_clips", see RULES; on the tab
Alerts › Clips (clipspage.py)."""

import random
import time

RULES = {"on": True, "look": "card", "which": "top10", "longest": 30, "music": "softer", "sound": True, "wait": True, "raid": True,
         "events": True}
LOOKS = {"card": "Card with their clip", "only": "Only the clip"}
WHICH = {"top": "Their most viewed", "top10": "One of their 10 most viewed", "newest": "Newest", "featured": "Featured",
         "game": "Of the game they played last"}
LONGEST = {15: "15 seconds (cut off after)", 30: "30 seconds (cut off after)", 45: "45 seconds (cut off after)", 60: "60 seconds (cut off after)",
           0: "The whole clip"}
MUSIC = {"softer": "Softer (20%)", "keep": "Keeps playing"}
CARD = 7                        # seconds that the card shows without a clip
LOAD = 2.5                      # seconds for Twitch's player to start a clip
SOFTER = 0.2
OWNER = "shoutclip"             # (see plugin.soften)


class ShoutClips:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        plugin.settings["shout_clips"] = {**RULES, **(plugin.settings.get("shout_clips") or {})}
        self.now = None                 # {"number", "until"} while one shows
        self._told = None

    @property
    def rules(self):
        return self.plugin.settings["shout_clips"]

    def rule(self, name):
        return self.rules[name]

    def change(self, **values):
        self.rules.update(values)
        self.plugin.changed()

    @property
    def busy(self):
        return self.now is not None

    # ------------------------------------------------------------ who
    def shout(self, viewer, about, why="so", told=None):
        """viewer: {"id", "name", "picture", "own"} (see Channel.viewer of the plugin Twitch); about: {"game", "link"} of their channel.
        why: "so" (the command), "raid" or "events"."""
        rules, clips = self.rules, self.plugin.break_clips
        if not rules["on"] or why == "raid" and not rules["raid"] or why == "events" and not rules["events"]:
            if told is not None:
                told("It's turned off (the tick above).")
            return
        if viewer.get("own") or clips.obs is None or clips.channel is None:
            if told is not None:
                told(clips.missing() or "That's your own channel.")
            return
        link = (about.get("link") or f"twitch.tv/{viewer['name'].casefold()}").removeprefix("https://").removeprefix("www.")
        which = rules["which"]

        def got(found, problem):
            found = [one for one in found or [] if which != "game" or not about.get("game_id") or one["game_id"] == about["game_id"]]
            if which == "newest":
                found.sort(key=lambda one: -one.get("made", 0))
            elif which in ("top", "featured"):
                found = found[:1]
            elif which in ("top10", "game"):
                found = found[:10]
            clip = random.choice(found) if found else None
            item = {"kind": "shoutclip", "user": viewer["name"], "clip": clip, "link": link, "game": about.get("game", ""),
                    "picture": viewer.get("picture", ""), "test": told is not None}
            if told is not None:
                told(f"Shows {viewer['name']}" + (f" with “{clip['title']}”" if clip else ", without a clip (none found)") + ".")
            if rules["wait"]:
                self.plugin.alert_list.queue_own(item)
            else:
                self.show(item)
        clips.channel.clips(got, user_id=viewer["id"], days=0, featured=which == "featured", most=20)

    def shout_id(self, user_id, name, why, told=None):
        """The same, when only who it is is known (a raid, the button in Events)."""
        twitch = self.plugin.twitch
        channel = getattr(twitch, "channel", None)
        if channel is None or not self.rule("on"):
            if told is not None:
                told("Twitch isn't connected." if channel is None else "It's turned off (the tick above).")
            return

        def found(viewer, problem):
            if viewer is None:
                if told is not None:
                    told(problem or f"There's nobody called {name} on Twitch.")
                return
            twitch.about(viewer["name"], lambda about: self.shout(viewer, about or {}, why, told))
        channel.viewer(name, found, False, user_id)

    # ------------------------------------------------------------ on stream (from the alerts' turn, see Alerts._next)
    def show(self, item):
        """Returns how many seconds it shows."""
        obs, rules, clip = self.plugin.break_clips.obs, self.rules, item.get("clip")
        if obs is None:
            return 0
        seconds = CARD
        if clip is not None:
            seconds = (min(clip["seconds"], rules["longest"]) if rules["longest"] else clip["seconds"]) + LOAD
        card = {"name": f"Go see {item['user']}!", "text": item["link"], "game": f"Last played: {item['game']}" if item["game"] else "",
                "picture": item["picture"]}
        if clip is not None and rules["look"] == "only":
            number = obs.play({**clip, "title": f"Go see {item['user']}! {item['link']}", "by": ""}, "big", sound=rules["sound"])
        else:
            number = obs.play(clip, "big", sound=rules["sound"], shout=card)
        self.now = {"number": number, "until": time.monotonic() + seconds}
        if rules["music"] == "softer":
            self.plugin.soften(OWNER, SOFTER)
        self.api.after(int(seconds * 1000), lambda: self._over(number))
        return seconds

    def _over(self, number):
        if self.now is None or self.now["number"] != number:
            return
        obs = self.plugin.break_clips.obs
        if obs is not None:
            obs.stop(number)
        self.now = None
        self.plugin.soften(OWNER, 1)
        clips = self.plugin.break_clips
        if clips.now is not None:           # (during a break: its clips go on)
            clips.now["until"] = 0
            clips.look()

    def try_it(self, name, told):
        if not name.strip():
            told("Type a channel's name first.")
            return
        self.shout_id("", name.strip().lstrip("@"), "so", told)

    def close(self):
        if self.now is not None:
            self._over(self.now["number"])
