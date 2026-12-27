"""What a command, timer or reward does: a list of actions, one after the other. Alerts can use the same list later.

An action is a dict with "do" and:
    say         texts, pick: random (one of them) or all (one after the other), way: message, reply (to who typed it) or announce
    sound       what: all (a random one), group:(name) or sound:(id), of Sound effects; name: what it was called
    alert       look: a variation of the OBS overlay, or any; title, text (under it)
    count       by: how much the counter goes up (or down)
    set         to: what the counter becomes; it can have {text} in it
    wait        seconds
    next        (the next song)
    play_song   a song, one of a list, or the song of who it is: see songplay.py
    discord     text (posted with the webhook of Settings › Discord, see discord.py; nobody is called with @)
In OBS, done by OBS overlay (see its effects.py; scene "" is the scene that's on; seconds: how long, before it goes back):
    effect      look (shake, zoom, flip, gray, spin or small), scene, source, seconds
    source      scene, source, show (True, False or "toggle": the other way round), seconds (0: it stays)
    filter      source, filter, on, seconds (0: it stays)
    scene       scene, seconds (0: it stays)
    media       scene, source (a video: it plays, and is hidden at the end)
    text        source, text, seconds (0: it stays)
    mute        source, seconds
    replay      (save the replay buffer)
    marker      text (a chapter in the recording)
    picture     source (an image source), to: file, folder (one at random), just (the screenshot taken before it), last (the
                newest screenshot) or random (one of this stream); file, folder, seconds
    place       scene, source, x, y (where its middle goes, 0 to 1), size (1: as it is), glide (or at once), seconds (0: it stays)
    strength    source, filter, setting (one of its numbers), value, over (seconds to get there), seconds (0: it stays)
    screenshot  source ("": the scene that's on), discord (also post it there, with discord_text), say (say say_text in chat);
                what comes after it waits for it (see screenshots.py)
On Twitch (see moderation.py; seconds: how long, before it goes back):
    mod_timeout who (a text with {words}), seconds, reason, all (also VIPs and subs), tell (say why it can't)
    mod_end     who, tell (a timeout or a ban is over)
    mod_delete  who (their last message), tell
    mod_warn    who, reason, all, tell
    mod_slow    wait (seconds between messages), seconds
    mod_followers  minutes (that they follow), seconds
    mod_subs, mod_emotes, mod_shield    seconds
In the chat on stream (see chatlog.py):
    chat_mark   message (text: what they typed, next: their next message, or reply: the message theirs answers), color, seconds (0: as long as it's there), say (also in Twitch's
                chat), allow (the user has to say yes)
    chat_one    the same, without a color: that message, large
    chat_ask    (what they typed is a question for the user: see questions.py)
    poll_start, predict_start    saved (the id of a saved one of the tool Polls), name (see polls.py)
    chat_show   show (True, False or "toggle"), seconds (0: it stays)
    wall        emotes (names, with {words}; "": those in the message, or else those used lately), count, how ("": as set for the emote wall), see wall.py
If one of the first four, or of the first three of the chat, can't be done, nothing after it happens, unless {did} is used somewhere: then an If can look at that.
And:
    if          tests: [{"left", "test" (of TESTS), "right"}], all have to be true; then and else: lists of actions
    switch      look: a text with {words} ({text}), cases: [{"test" (of CASE_TESTS), "value", "actions"}], default: actions,
                any_case (upper or lower case doesn't matter), first_word (only the first word of it). The first case that fits does
                its actions; none (or nothing to look at): the default
    var         name, how (set, up or down), to: a text with {words}, or a number for up and down (see variables.py)

What has them (an "item") is a dict in the settings with "id", "on", "do" (the list), and a counter: "count", or with
"per_game" one for each game in "games"; "zero": it starts again with every stream; "counter": the id of another item, to use
that one's. See new_item.
"""

import os
import random
import re
import uuid

from .songplay import new_song_action
from .words import ABOUT_THEM, fill, uptime, var_name

KINDS = {"say": "Say something in chat", "sound": "Play a sound", "alert": "Show an alert", "next": "Next song", "play_song": "Play a song",
         "discord": "Post to Discord",
         "count": "Count up", "set": "Set the counter", "wait": "Wait",
         "effect": "OBS: an effect", "source": "OBS: show or hide a source", "filter": "OBS: turn a filter on or off",
         "scene": "OBS: go to a scene", "media": "OBS: play a video", "text": "OBS: change a text", "mute": "OBS: mute a microphone",
         "replay": "OBS: save a replay", "marker": "OBS: a marker in the recording", "picture": "OBS: change a picture",
         "place": "OBS: move a source", "strength": "OBS: a filter's strength", "screenshot": "OBS: a screenshot", "if": "If", "switch": "Switch", "var": "Set a variable", "mod_timeout": "Timeout", "mod_end": "End a timeout", "mod_delete": "Delete the message",
         "mod_warn": "Warn", "mod_slow": "Slow mode", "mod_followers": "Only followers", "mod_subs": "Only subs", "mod_emotes": "Only emotes",
         "mod_shield": "Shield", "chat_mark": "Highlight a message", "chat_one": "One message, large", "chat_show": "Show or hide the chat", "wall": "Emotes over the screen",
         "chat_ask": "Put it in the question list (!ask)", "poll_start": "Start a poll", "predict_start": "Start a prediction",
         "read": "Read aloud"}
TESTS = {"is": "is", "not": "isn't", "has": "has in it", "more": "is more than", "less": "is less than", "empty": "is empty",
         "full": "isn't empty", "mod": "is a mod", "sub": "is a sub", "follows": "follows"}
ALONE = ("empty", "full", "mod", "sub", "follows")        # tests without a right side
CASE_TESTS = {"is": "is", "not": "isn't", "has": "has in it", "begins": "begins with", "more": "is more than", "less": "is less than"}
MOST_CASES = 10
HOWS = {"set": "becomes", "up": "goes up by", "down": "goes down by"}
MOST_TESTS = 5
WAYS = {"message": "As a message", "reply": "As a reply", "announce": "As an announcement"}
PICKS = {"random": "One of them, at random", "all": "All of them, one after the other"}
APART = 1.2                     # seconds between the texts, when all are said
ALERT_SECONDS = 5
HIGHEST = 1_000_000_000         # of a counter
ANY = "any"


def new_action(kind):
    return {"do": kind, **{"say": {"texts": [], "way": "message"}, "sound": {"what": "all", "name": ""},
                           "alert": {"look": "card", "title": "", "text": "", "picture": ""}, "count": {"by": 1}, "set": {"to": "{text}"},
                           "wait": {"seconds": 2}, "effect": {"look": "shake", "scene": "", "source": "", "seconds": 5},
                           "source": {"scene": "", "source": "", "show": True, "seconds": 5},
                           "filter": {"source": "", "filter": "", "on": True, "seconds": 5}, "scene": {"scene": "", "seconds": 10},
                           "media": {"scene": "", "source": ""}, "text": {"source": "", "text": "{user}", "seconds": 0},
                           "mute": {"source": "", "seconds": 5}, "marker": {"text": "{user}"},
                           "picture": {"source": "", "to": "file", "file": "", "folder": "", "seconds": 30},
                           "place": {"scene": "", "source": "", "x": 0.5, "y": 0.5, "size": 2.0, "glide": True, "seconds": 20},
                           "strength": {"source": "", "filter": "", "setting": "", "value": 0, "over": 2, "seconds": 15},
                           "screenshot": {"source": "", "discord": False, "discord_text": "📸 {user} took a screenshot of {obs.scene}",
                                          "say": False, "say_text": "Got it! Screenshot #{shot.number} 📸"},
                           "if": {"tests": [{"left": "{text}", "test": "is", "right": ""}], "then": [], "else": []},
                           "switch": {"look": "{text}", "cases": [{"test": "is", "value": "", "actions": []}], "default": [],
                                      "any_case": True, "first_word": False},
                           "var": {"name": "", "how": "set", "to": "{text}"},
                           "mod_timeout": {"who": "{target}", "seconds": 60, "reason": "", "all": True, "tell": True},
                           "mod_end": {"who": "{target}", "tell": True}, "mod_delete": {"who": "{user}", "tell": False},
                           "mod_warn": {"who": "{target}", "reason": "", "all": True, "tell": True}, "mod_slow": {"wait": 10, "seconds": 300},
                           "mod_followers": {"minutes": 10, "seconds": 300}, "mod_subs": {"seconds": 60}, "mod_emotes": {"seconds": 60},
                           "mod_shield": {"seconds": 300},
                           "chat_mark": {"message": "text", "color": "#ffbf3f", "seconds": 60, "say": True, "allow": False},
                           "chat_one": {"message": "text", "seconds": 60, "say": True, "allow": False},
                           "chat_show": {"show": "toggle", "seconds": 0}, "wall": {"emotes": "", "count": 20, "how": ""},
                           "discord": {"text": "{user} …"},
                           "poll_start": {"saved": "", "name": ""}, "predict_start": {"saved": "", "name": ""},
                           "read": {"text": "{user} says: {text}", "voice": ""}, "play_song": new_song_action()}.get(kind, {})}


def every(actions):
    """All of them, also those in an If."""
    for action in actions:
        yield action
        if action["do"] == "if":
            yield from every(action["then"])
            yield from every(action["else"])
        elif action["do"] == "switch":
            for case in action["cases"]:
                yield from every(case["actions"])
            yield from every(action["default"])


def say(*texts, way="message"):
    return {"do": "say", "texts": list(texts), "way": way}


def new_item(**values):
    return {"id": uuid.uuid4().hex[:12], "on": True, "do": [], "count": 0, "games": {}, "zero": False, "per_game": False,
            "counter": "", **values}


def texts(item):
    """What it can say."""
    return [text for action in every(item["do"]) if action["do"] == "say" for text in action["texts"]]


TEXT_ONLY = ("say", "count", "set", "wait", "if", "switch", "var")


def from_discord(kind, actions):
    """May this kind of action run for a command used on Discord? Moderation and the chat never (their {user} is a Twitch name)."""
    if kind.startswith(("mod_", "chat_", "poll_", "predict_")):
        return False
    return actions or kind in TEXT_ONLY


def counts_itself(item):
    """Does {count} go up every time it's used? Only if nothing else changes it."""
    return not item["counter"] and not any(action["do"] in ("count", "set") for action in every(item["do"]))


def number_only(text):
    """The number that the text is, or None."""
    try:
        value = float(text.replace(",", ".")) if re.fullmatch(r"\s*-?\d{1,15}(?:[.,]\d+)?\s*", text) else None
    except ValueError:
        return None
    return value


def number(text, old=None):
    """The number in a text, or old."""
    found = re.search(r"-?\d{1,10}", str(text))
    return max(-HIGHEST, min(HIGHEST, int(found[0]))) if found else old


class Run:
    """One time that an item does what it does. who: a viewer, or "" (a timer); rest: what they typed after the command;
    answer(text, way): say it to them; values: other {words} than usual, such as the {song} that was requested; test: from its
    window, so counters stay as they are; told(text): what happened; paid: with Bits, so it goes on while everything is paused;
    roles: of who typed it ("moderator", "subscriber", …), if that's known; said: the message, if a keyword started it; settle(ok, why): called once, for a reward for points:
    are they used, or do they go back because the moderation or the message in it can't be done?"""

    def __init__(self, plugin, item, who="", rest="", answer=None, test=False, told=lambda text: None, values=None, paid=False,
                 roles=None, said=None, settle=None):
        self.plugin, self.api, self.item = plugin, plugin.api, item
        self.who, self.answer, self.test, self.told, self.paid, self.roles = who, answer, test, told, paid, roles
        if said is not None:                    # (then {target} is the first @name in it)
            rest = said
            named = [word.lstrip("@") for word in said.split() if word.startswith("@") and word.lstrip("@")]
            self.target = named[0] if named else who
        else:
            words = rest.split()
            self.target = words[0].lstrip("@") if words and words[0].lstrip("@") else who
        words = rest.split()
        self.about = None               # what Twitch says about {target}
        self.settle, self.did, self._looks = settle, False, False
        self.league = False             # an alert of League: its alert on stream goes to the source of those (set by alerts.py)
        self.reply = None               # the message theirs answers: {"id", "user", "text"} (set by commands.py)
        self.mid = self.user_id = ""    # the message that started it, and who typed it (set by commands.py)
        self.in_chat = False            # is what they typed in the chat already, so Twitch let it through?
        self.shot = None                # the screenshot it took (see screenshots.py)
        self.discord = None             # from Discord (the plugin Discord bot): None, "text" (only what's said) or "actions"
        self.trial = plugin.counters.read(item)     # the counter while testing
        twitch = plugin.twitch
        self.values = {
            "user": who, "target": self.target, "text": rest, "count": lambda: self.count, "song": self._song,
            "game": lambda: twitch is not None and twitch.stream["game"] or "a game",
            "uptime": lambda: uptime(twitch.stream["began"] if twitch is not None else 0), "request": plugin.request_word,
            "quote": plugin.quotes.word,
            "their_game": lambda: self.about and self.about["game"] or "something nice",
            "their_link": lambda: self.about["link"] if self.about else "twitch.tv/" + self.target,
            **{str(n): words[n - 1] if n <= len(words) else "" for n in range(1, 10)},
            "obs.scene": self._scene_now, "obs.live": lambda: "yes" if plugin.live else "no", "obs.recording": self._recording,
            "obs.muted.*": self._muted, "shot.number": lambda: plugin.screenshots.words(self.shot or plugin.screenshots.last())["shot.number"],
            "shot.who": lambda: plugin.screenshots.words(self.shot or plugin.screenshots.last())["shot.who"], "var.*": plugin.variables.get,
            "last.*": plugin.alert_list.last, "lol.*": plugin.league.word, "goal.*": plugin.goals.word,
            **{f"schedule.{key}": (lambda key=key: plugin.schedule.word("schedule." + key)) for key in ("next", "when", "week", "back")},
            **{f"giveaway.{key}": (lambda key=key: plugin.giveaways.word("giveaway." + key)) for key in ("prize", "word", "count", "who")},
            "did": lambda: "yes" if self.did else "no",
            **(values or {})}

    # (Not _scene: _ and the kind of an action is what does it, see _go.)
    def _scene_now(self):
        effects = self.plugin.effects
        return effects.plugin.scenes.now or "" if effects is not None and effects.connected else ""

    def _recording(self):
        effects = self.plugin.effects
        return "yes" if effects is not None and effects.connected and getattr(effects, "recording", None) else "no"

    def _muted(self, name):
        """{obs.muted.Mic}: yes or no."""
        effects = self.plugin.effects
        return "yes" if effects is not None and effects.connected and effects.mutes.get(name.partition(".")[2].partition(".")[2]) else "no"

    def _song(self):
        song = self.api.current_song()
        if song is None or not song["playing"]:
            return "nothing"
        return f"{song['title']} by {song['artist']}" if song.get("artist") else song["title"]

    @property
    def count(self):
        return self.trial if self.test else self.plugin.counters.read(self.item)

    def _set_count(self, value):
        value = max(-HIGHEST, min(HIGHEST, value))
        if self.test:
            self.trial = value
        else:
            self.plugin.counters.write(self.item, value)

    def start(self):
        if counts_itself(self.item):
            self._set_count(self.count + 1)
        whole = "\n".join(str(value) for action in every(self.item["do"]) for value in
                          (*action.get("texts", ()), action.get("title", ""), action.get("text", ""), action.get("to", ""), action.get("who", ""), action.get("reason", ""),
                           *(test.get(side, "") for test in action.get("tests", ()) for side in ("left", "right")),
                           action.get("look", ""), *(case.get("value", "") for case in action.get("cases", ()))))
        self._looks = "{did}" in whole.casefold()
        league = self.plugin.league.wanted(whole)
        effects = self.plugin.effects
        if effects is not None and effects.connected and hasattr(effects, "states") and re.search(r"\{obs\.(muted\.|recording\})", whole, re.I):
            names = list(dict.fromkeys(found[1] for found in re.finditer(r"\{obs\.muted\.([^{}]+)\}", whole, re.I)))
            then = (lambda: self.plugin.league.look_up(league, lambda: self._start(whole))) if league else lambda: self._start(whole)
            effects.states(names, then)         # (what OBS says now)
        elif league:
            self.plugin.league.look_up(league, lambda: self._start(whole))
        else:
            self._start(whole)

    def _start(self, whole):
        twitch = self.plugin.twitch
        if twitch is not None and self.target and any(word in whole for word in ABOUT_THEM):
            def found(about):
                self.about = about
                self.step(0)
            twitch.about(self.target, found)
        else:
            self.step(0)

    def step(self, at):
        self._go(self.item["do"], at, self._settled)

    def _settled(self, ok=True, why=""):
        if self.settle is not None:
            settle, self.settle = self.settle, None
            settle(ok, why)

    def _go(self, actions, at, then):
        """Do actions from at on, and then then(). (Waiting, and an If that has to ask Twitch, go on later.)"""
        for place, action in enumerate(actions[at:], at):
            if self.plugin.settings["paused"] and not self.test and not self.paid:
                self._settled()
                return                          # (paused while it waited)
            if self.discord is not None and not from_discord(action["do"], self.discord == "actions"):
                continue
            if action["do"] == "wait":
                self.api.after(int(action["seconds"] * 1000), lambda: self._go(actions, place + 1, then))
                return
            if action["do"] == "if":
                self._if(action, lambda: self._go(actions, place + 1, then))
                return
            if action["do"] == "switch":
                self._go(self._case(action), 0, lambda: self._go(actions, place + 1, then))
                return
            if action["do"].startswith(("mod_", "chat_", "poll_", "predict_")) or action["do"] == "read":
                self._ask_first(action, lambda: self._go(actions, place + 1, then))
                return
            if action["do"] == "screenshot":
                self._screenshot(action, lambda: self._go(actions, place + 1, then))
                return
            getattr(self, "_" + action["do"], self._obs)(action)
        then()

    def _ask_first(self, action, then):
        """Something that can still turn out not to be possible."""
        chat = action["do"].startswith("chat_")

        def over(why):
            self.did = not why
            if not why:
                self._settled()
                then()
                return
            tell = why if action.get("tell", not action["do"].startswith("mod_")) else ""
            if chat and self.paid:
                self.api.flash(f"The message of {self.who} isn't on stream, and Bits can't go back: {why}")
            if self.settle is not None:         # (the points go back)
                self._settled(False, tell)
                return
            if self.test:
                pass                            # (it's told in the window)
            elif tell and self.answer is not None:
                self.answer(tell, "")
            elif tell and self.plugin.connected:
                self.plugin.twitch.say(tell, self.who)
            if self._looks:
                then()
        (self.plugin.read_aloud if action["do"] == "read" else self.plugin.chat_log if chat else self.plugin.polls if action["do"].endswith("_start")
         else self.plugin.moderation).act(action, self, over)

    # ------------------------------------------------------------ If
    def _if(self, action, then):
        tests = list(action["tests"])

        def next_test(ok=True):
            if not ok or not tests:
                branch = action["then"] if ok else action["else"]
                if self.test:
                    self.told(f"If: {'then' if ok else 'otherwise'}.")
                self._go(branch, 0, then)
                return
            self._check(tests.pop(0), next_test)
        next_test()

    # ------------------------------------------------------------ Switch
    def _case(self, action):
        """The actions of the first case that fits, or the default."""
        value = fill(action["look"], self.values).strip()
        if action.get("first_word"):
            value = value.split()[0] if value.split() else ""
        for n, case in enumerate(action["cases"], 1):
            if value and self._fits(value, case, action.get("any_case", True)):
                if self.test:
                    self.told(f"Switch: case {n}.")
                return case["actions"]
        if self.test:
            self.told("Switch: the default.")
        return action["default"]

    @staticmethod
    def _fits(value, case, any_case):
        wanted = case.get("value", "").strip()
        a, b = (value.casefold(), wanted.casefold()) if any_case else (value, wanted)
        x, y, kind = number_only(value), number_only(wanted), case["test"]
        if kind in ("is", "not"):
            same = x == y if x is not None and y is not None else a == b
            return same == (kind == "is")
        if kind == "has":
            return bool(b) and b in a
        if kind == "begins":
            return bool(b) and a.startswith(b)
        if kind in ("more", "less"):
            return x is not None and y is not None and (x > y if kind == "more" else x < y)
        return False

    def _check(self, test, done):
        """done(True or False)."""
        left = fill(test["left"], self.values).strip()
        right = fill(test.get("right", ""), self.values).strip()
        kind, a, b = test["test"], left.casefold(), right.casefold()
        x, y = number_only(left), number_only(right)
        if kind in ("is", "not"):
            same = x == y if x is not None and y is not None else a == b
            done(same == (kind == "is"))
        elif kind == "has":
            done(b in a)
        elif kind in ("more", "less"):
            done(x is not None and y is not None and (x > y if kind == "more" else x < y))
        elif kind in ("empty", "full"):
            done((not a) == (kind == "empty"))
        elif kind in ("mod", "sub"):
            done(self._has_role(a.lstrip("@"), kind))
        elif kind == "follows":
            self._follows(a.lstrip("@"), done)
        else:
            done(False)

    def _has_role(self, name, kind):
        streamer = self.plugin.streamer.casefold()
        if name and name == streamer:
            return True
        if name and name == self.who.casefold() and self.roles is not None:
            wanted = {"moderator", "broadcaster"} if kind == "mod" else {"subscriber", "vip", "moderator", "broadcaster"}
            return bool(set(self.roles) & wanted)
        return False

    def _follows(self, name, done):
        twitch = self.plugin.twitch
        channel = getattr(twitch, "channel", None)
        if not name or channel is None:
            done(False)
            return

        def found(answer, problem):
            if problem == "permission":
                self.told("If: Twitch has to allow seeing who follows you first (the page Commands, “Allow…”).")
            done(bool(answer) and (answer["own"] or answer["followed"] is not None))
        channel.viewer(name, found, follows=True)

    def _var(self, action):
        name = var_name(action["name"])
        if name and not self.plugin.variables.change(name, action["how"], fill(action["to"], self.values), self.item.get("name") or "a timer"):
            self.told("There are too many variables.")
        elif name:
            self.told(f"{{var.{name}}} is now {self.plugin.variables.get(name)}")

    # ------------------------------------------------------------ the actions
    def _say(self, action):
        if not action["texts"]:
            return
        if action.get("pick") == "all":
            for n, text in enumerate(action["texts"]):
                self.api.after(int(n * APART * 1000), lambda text=text: self._say_one(action, fill(text, self.values)))
            return
        self._say_one(action, fill(self.plugin.pick(self.item["id"], action["texts"]), self.values))

    def _say_one(self, action, text):
        if self.discord is not None:            # (used on Discord: the answer goes there, also without Twitch)
            self.answer(text, action["way"])
            return
        twitch = self.plugin.twitch
        if twitch is None or not twitch.connected():
            self.told(f"Not connected with Twitch. It would say: {text}")
            return
        if self.answer is not None:
            self.answer(text, action["way"])
        else:
            twitch.say(text, self.who, "announce" if action["way"] == "announce" else "message")
        self.told(f"Said: {text}")

    def _sound(self, action):
        player = self.plugin.player
        if player is None:
            self.told("No sound: the plugin Sound effects isn't on, or it's older than 1.1.0.")
        elif not player.play(action["what"], self.who):
            self.told("That sound can't play now.")

    def _alert(self, action):
        alerts = self.plugin.obs_alerts
        league = self.plugin.obs_league_alerts if self.league else None
        if league is not None and (league.watched or alerts is None or not alerts.watched):
            alerts = league                 # (its own source; while that isn't in a scene: the one of Sound effects)
        if alerts is None:
            self.told("No alert: the plugin OBS overlay isn't on.")
            return
        if self.test and not alerts.watched:
            self.told("The alert isn't seen: its source isn't in the scene that's open in OBS.")
        look = action["look"] if action["look"] != ANY else random.choice(list(alerts.variations))
        picture = None
        if action.get("picture"):
            shots = self.plugin.screenshots
            one = self.shot if action["picture"] == "just" else shots.last()
            picture = shots.small(one) if one is not None else None
            if picture is None:
                self.told("The alert has its usual picture: " + ("no screenshot was taken before it." if action["picture"] == "just" else "there are no screenshots yet."))
        # ({user} stays in the line under it: the alert gives the name its own colour.)
        alerts.show(fill(action["title"], self.values)[:100], fill(action["text"], {**self.values, "user": "{user}"})[:150],
                    self.who, "!", seconds=ALERT_SECONDS, variation=look, **({"picture": picture} if picture else {}))

    def _obs(self, action):
        effects = self.plugin.effects
        if effects is None:
            self.told("Nothing in OBS: the plugin OBS overlay isn't on, or it's older than 1.6.0.")
            return
        kind = KINDS[action["do"]].removeprefix("OBS: ")

        def done(problem):
            if problem:
                self.api.log(f"{kind}: {problem}")
            self.told(f"In OBS: {problem}" if problem else f"In OBS: {kind}.")
        effects.do({**action, **{key: fill(action[key], self.values)[:500] for key in ("text",) if key in action}}, done)

    def _screenshot(self, action, then):
        """What comes after it waits for it (it can use it)."""
        shots = self.plugin.screenshots
        if self.test:
            self.told("In OBS: a screenshot (while testing it's taken too, and kept).")
        how = self.item.get("name") or self.item.get("title") or "a timer"

        def taken(one, problem):
            if one is None:
                self.api.log(f"screenshot: {problem}")
                self.told(f"No screenshot: {problem}")
                then()
                return
            self.shot = one
            self.told(f"In OBS: a screenshot, {one['file']}.")
            if action.get("discord"):
                text = fill(action.get("discord_text", ""), {**self.values, **shots.words(one)}).strip()
                shots.post(one, text, lambda problem: problem and self.told(f"Not on Discord: {problem}"))
            if action.get("say") and action.get("say_text"):
                self._say_one({"way": "message"}, fill(action["say_text"], {**self.values, **shots.words(one)}))
            then()
        shots.take(action.get("source", ""), self.who or ("Timer" if not self.test else self.plugin.streamer), how, taken)

    def _picture(self, action):
        shots, to = self.plugin.screenshots, action.get("to", "file")
        if to == "file":
            path = action.get("file", "")
        elif to == "folder":
            path = shots.from_folder(action.get("folder", ""))
        else:
            one = self.shot if to == "just" else shots.last() if to == "last" else shots.random_of_stream()
            path = shots.path(one) if one is not None else ""
        if not path:
            self.told("The picture stays: " + {"just": "no screenshot was taken before it.", "folder": "there are no pictures in that folder.",
                                                "file": "no picture was chosen."}.get(to, "there are no screenshots yet."))
            return
        self._obs({"do": "picture", "source": action["source"], "file": os.path.abspath(path), "seconds": action["seconds"]})

    def _next(self, action):
        self.api.next_song()

    def _play_song(self, action):
        self.told(self.plugin.song_player.act(action, self))

    def _discord(self, action):
        self.plugin.discord.act(action, self)

    def _wall(self, action):
        self.plugin.wall.act(action, self)

    def _count(self, action):
        self._set_count(self.count + action["by"])

    def _set(self, action):
        self._set_count(number(fill(action["to"], self.values), self.count))


class Counters:
    def __init__(self, plugin):
        self.plugin = plugin

    def holder(self, item):
        """The item that has the counter that this one uses."""
        return (self.plugin.item(item["counter"]) if item["counter"] else None) or item

    def game(self):
        twitch = self.plugin.twitch
        return twitch.stream["game"] if twitch is not None else ""

    def read(self, item):
        holder = self.holder(item)
        return holder["games"].get(self.game(), 0) if holder["per_game"] else holder["count"]

    def write(self, item, value):
        holder = self.holder(item)
        if holder["per_game"]:
            holder["games"][self.game()] = value
        else:
            holder["count"] = value
        self.plugin.save_soon()

    def new_stream(self):
        for item in self.plugin.items:
            if item["zero"]:
                item.update(count=0, games={})
