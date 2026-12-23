"""Stream helper plugin: the streamer's own commands in chat, timers and rewards. The plugin Twitch does the talking, Sound effects
plays the sounds and OBS overlay shows the alerts, so nothing here has a login of its own.

    actions.py    what a command, timer or reward does: say something, count, play a sound, …; and the counters
    words.py      the {words} in texts
    commands.py   the commands, also changing them from chat
    keywords.py   commands that also answer to something that's said
    ours.py       our own standard commands: their names and texts
    streamcommands.py  what those do, and webhook.py for clips
    quotes.py     !quote and {quote}, with quotepage.py
    league.py     those about League of Legends, with riot.py (what Riot and the game tell) and secret.py (the key)
    lolgame.py    League while it's played on this PC: its alerts, a prediction per game, the music, the source in OBS
    standard.py   the commands of the Twitch plugin and Sound effects, which are in the same list
    timers.py     the timers
    rewards.py    all rewards for channel points and Bits, also those of other plugins
    examples.py   commands and timers to start from, and reading those of another bot
    alerts.py     follows, subs, raids and so on: shown in the OBS overlay's own source
    events.py     what happened: on the page Events and in a block (eventpage.py), and in OBS
    settings.py   the pages in Settings: Overview, Commands, Timers, Rewards, Alerts (alertpage.py), Events, Chat, Moderation, and Settings (generalpage.py) with League of Legends (leaguepage.py)
    alerteditor.py  the window of one alert
    moderation.py  the rules for chat, what AutoMod holds, and what's done to somebody: the page Moderation (modpage.py), the window of a
                  rule (ruleeditor.py), the tool Moderator (modtool.py), and what a command or reward can do (modcard.py)
    chatlog.py    the chat: the page Chat (chatpage.py), the tool Chat and its block (chattool.py), what's shown of it in OBS, and what a
                  command or reward can do with it (chatcard.py); emotes.py has the emotes, also those of 7TV, BetterTTV and FrankerFaceZ
    questions.py  what viewers ask: the tool Questions (questiontool.py)
    polls.py      polls and predictions of Twitch: the tool Polls (polltool.py, polleditor.py, pollcard.py)
    viewers.py    what the player keeps about viewers, and a note of the user; viewercard.py shows it in the tool Moderator
    sounds.py     the short sounds for the user
    rewardpage.py that last one, and the block with rewards that wait for the user
    editor.py     the window to change a command or timer
    rewardeditor.py  and that for a reward
    table.py      the lists on those pages
    textcard.py   the texts of a standard command, in its window
    textbox.py    a box for texts
"""

import random
import time

from .actions import Counters, every
from .ads import Ads
from .alerts import Alerts
from .events import Events
from .commands import Commands
from .obscard import needs_obs
from .keywords import Keywords
from .league import League
from .moderation import SHIELD, Moderation
from .modtool import ModTool
from .ours import OurCommands
from .readaloud import ReadAloud
from .discord import Discord
from .duck import Duck
from .lolgame import LolGame
from .chatlog import ChatLog
from .chattool import ChatBlock, ChatTool
from .chatview import Pictures
from .eventpage import EventsBlock
from .polls import Polls
from .polltool import PollTool
from .questions import Questions
from .questiontool import QuestionTool
from .quotes import Quotes
from .rewardpage import WaitingBlock
from .rewards import Rewards
from .settings import CHAT_PAGE, COMMANDS_PAGE, PAGES, QUOTES, TABS, TWITCH, TWITCH_PAGES, SettingsPages
from .standard import Standard
from .streamcommands import StreamCommands
from .timers import Timers
from .variables import Variables
from .viewers import Viewers
from .wall import Wall

LOOK = 1000                     # ms between looking if the Twitch plugin is (still) on
SAVE = 1500                     # ms until a counter is kept
INTERRUPTED = 1800              # seconds: a stream that starts again within this is the same one, for the counters
DEFAULTS = {
    "paused": False,
    "commands": [],             # see commands.py
    "mod_commands": {},         # see ours.py
    "mod_texts": {},
    "met": [],                  # the standard commands of ours that were there before
    "wait_together": True,      # one wait for everybody, not for each viewer
    "mods_free": True,          # mods and the streamer never wait
    "live_commands": False,     # only while streaming
    "standard": {},             # what's different here for the commands of other plugins, see standard.py
    "timers": [],               # see timers.py
    "live_timers": True,
    "rewards": [],              # see rewards.py
    "after_rewards": {},        # what else happens after those of other plugins
    "rising": {},               # the ones that get more expensive, see rising.py
    "variables": {},            # see variables.py
    "vars_reset": False,        # back to their start with a new stream
    "reward_rules": {},         # when they're paused, if it's different from RULES there
    "waiting": [],              # uses of rewards that the user has to do something for
    "not_away": True,           # not during “Starting soon…” and a break
    "keep_apart": True,         # never two within
    "apart": 5,                 # minutes
    "live_at": 0,               # when we last knew that the channel was live (time.time())
    "alerts": {},               # see alerts.py
    "alert_rules": {},
    "last_alerts": {},          # {last.follower} and so on
    "events": [],               # what happened, see events.py
    "event_rules": {},
    "league": {},               # see league.py
    "moderation": {},           # see moderation.py
    "mod_log": [],
    "mod_back": {},
    "chat": {},                 # what's different from RULES in chatlog.py
    "wall": {},                 # the emote wall: what's different from RULES in wall.py
    "discord": {},              # live on Discord: what's different from RULES in discord.py
    "duck": {},                 # the music softer while you talk: what's different from RULES in duck.py
    "count_viewers": True,      # see viewers.py
    "quotes": [],               # see quotes.py
    "questions": [],            # see questions.py
    "question_rules": {},
    "polls": [],                # the saved ones, see polls.py
    "poll_rules": {},
    "poll_items": {},
}


class StreamHelper:
    def __init__(self, api):
        self.api = api
        self.page = self.twitch = None
        self._save = self._live = False
        self._last = {}                 # texts -> the one that was picked the last time
        self._softer = {}               # what makes the music softer now -> how much (see soften)
        self.settings = {**DEFAULTS, "commands": [], "timers": [], "standard": {}, "rewards": [], "after_rewards": {},
                         "reward_rules": {}, "waiting": [], "mod_commands": {}, "mod_texts": {}, "met": [], "alerts": {},
                         "alert_rules": {}, "last_alerts": {}, "events": [], "event_rules": {}, "rising": {}, "league": {},
                         "moderation": {}, "mod_log": [], "mod_back": {}, "chat": {}, "wall": {}, "discord": {}, "duck": {}, "quotes": [], "questions": [], "question_rules": {}, "polls": [], "poll_rules": {}, "poll_items": {},
                         **api.load_settings({})}
        self.counters = Counters(self)
        self.variables = Variables(self)
        self.event_log = Events(self)
        self.alert_list = Alerts(self)
        self.standard = Standard(self)
        self.stream_commands, self.quotes = StreamCommands(self), Quotes(self)
        self.league = League(self)
        self.moderation = Moderation(self)
        self.polls = Polls(self)
        self.questions, self.viewers = Questions(self), Viewers(self)
        self.chat_log, self.pictures = ChatLog(self), Pictures(api)
        self.wall = Wall(self)
        self.discord = Discord(self)
        self.duck = Duck(self)
        self.lol_game = LolGame(self)
        self.read_aloud = ReadAloud(self)
        self.ours = OurCommands(self, {**self.stream_commands.does, **self.league.does})
        self.chat = Commands(self)
        self.keywords = Keywords(self)
        self.timers = Timers(self)
        self.ads = Ads(self)
        self.rewards_list = Rewards(self)
        self._closing = False           # is the whole player closing?
        self._needs = self.needs()
        api.on("app_closing", lambda: setattr(self, "_closing", True))
        api.on("output_changing", self.read_aloud.let_go)
        self._look()

    def save(self):
        self._save = False
        self.api.save_settings(self.settings)

    def save_soon(self):
        """(A busy chat can change a counter many times.)"""
        if not self._save:
            self._save = True
            self.api.after(SAVE, lambda: self._save and self.save())

    def change(self, **values):
        paused = self.settings["paused"]
        self.settings.update(values)
        if paused != self.settings["paused"]:
            self.timers.restart()
            if hasattr(self.twitch, "paused_changed"):
                self.twitch.paused_changed()
        self.changed()

    def changed(self):
        self.save()
        needs = self.needs()
        if needs != self._needs:        # (a command with a timeout, for example)
            self._needs = needs
            self.needs_changed()
        if self.page is not None:
            self.page.refresh()

    def time_passed(self):
        if self.page is not None:
            self.page.time_passed()

    @property
    def items(self):
        return self.settings["commands"] + self.settings["timers"] + self.settings["rewards"]

    def item(self, iid):
        return next((item for item in self.items if item["id"] == iid), None)

    def remove(self, item):
        for name in ("commands", "timers", "rewards"):
            self.settings[name] = [one for one in self.settings[name] if one["id"] != item["id"]]
        for other in self.items:                # (those that used its counter go on with their own)
            if other["counter"] == item["id"]:
                other.update(counter="", count=item["count"], games=dict(item["games"]), zero=item["zero"], per_game=item["per_game"])
        self.changed()

    def keep(self, name, item):
        """Put it in the list ("commands", "timers" or "rewards"), or in the place of what it was."""
        them = self.settings[name]
        at = next((n for n, one in enumerate(them) if one["id"] == item["id"]), None)
        if at is None:
            them.append(item)
        else:
            them[at] = item
        self.changed()

    def pick(self, key, texts):
        """One of these, not the same twice in a row if there are more."""
        key, texts = (key, *texts), list(dict.fromkeys(texts))
        text = random.choice([t for t in texts if t != self._last.get(key)] or texts)
        if len(self._last) > 2000:
            self._last.clear()
        self._last[key] = text
        return text

    # ------------------------------------------------------------ the other plugins
    def _look(self):
        twitch = self.api.shared("twitch", "extras")
        twitch = twitch if hasattr(twitch, "channel") else None
        if twitch is not self.twitch:
            self.twitch = twitch
            if twitch is not None:
                twitch.join(self.api.id, self)
            self.status_changed()
        self.api.hide_pages([] if hasattr(twitch, "make_pages") else TWITCH_PAGES)     # (those of the plugin Twitch, see settings.py)
        effects = self.effects
        if effects is not None and (self.api.id in effects.wanted) != self.uses_obs():
            effects.use(self.api.id, self.api.id not in effects.wanted)
        self.rewards_list.look_again()
        self.alert_list.look_again()
        self.event_log.to_obs()
        self.moderation.look()
        self.chat_log.look()
        self.discord.look()
        self.duck.look()
        self.lol_game.look()
        self.polls.look()
        self.viewers.look()
        if self.live and time.time() - self.settings["live_at"] > 300:
            self.settings["live_at"] = time.time()
            self.save_soon()
        self.api.after(LOOK, self._look)

    @property
    def connected(self):
        return self.twitch is not None and self.twitch.connected()

    @property
    def live(self):
        return self.twitch is not None and self.twitch.live is True

    @property
    def streamer(self):
        return self.twitch is not None and self.twitch.streamer or "You"

    @property
    def player(self):
        """The sounds of Sound effects, or None."""
        return self.api.shared("soundeffects", "player")

    @property
    def obs_alerts(self):
        """The alerts of the OBS overlay, or None."""
        alerts = self.api.shared("obs", "alerts")
        return alerts if hasattr(alerts, "variations") else None

    @property
    def effects(self):
        """What OBS overlay does in OBS, or None."""
        effects = self.api.shared("obs", "effects")
        return effects if hasattr(effects, "do") else None

    @property
    def doers(self):
        """Everything that has a list of actions."""
        return (*self.items, *self.settings["after_rewards"].values(), *self.settings["standard"].values(), *self.settings["alerts"].values(),
                *self.moderation.items, *self.polls.items)

    def soften(self, why, part, seconds=2):
        """Make the music softer: part 1 is as loud as the user chose. why: what does it ("alert", "read", "duck"): those add up,
        40% of 30% is 12%."""
        if part >= 1:
            self._softer.pop(why, None)
        else:
            self._softer[why] = part
        level = 1.0
        for one in self._softer.values():
            level *= one
        self.api.set_level(level, seconds)

    def uses_obs(self):
        return self.duck.wanted or self.chat_log.rule("scenes_on") or any(needs_obs(action) for item in self.doers for action in every(item.get("do", ())))

    def request_word(self):
        """How to request a song now, or "" while that's closed."""
        requests = self.api.shared("twitch", "requests")
        return requests()["command"] if callable(requests) else ""

    # ------------------------------------------------------------ what the Twitch plugin asks and tells (see its extras.py)
    manages = True              # all commands and rewards are in our lists, so those plugins hide their own pages

    @property
    def paused(self):
        return self.settings["paused"]

    def main_word(self, word):
        return self.standard.main_word(word)

    def rule(self, word, message):
        return self.standard.rule(word, message)

    def keyword(self, message):
        return self.keywords.heard(message)

    def worked(self, word, rest, message, values):
        self.event_log.command(word, rest, message["user"], values)
        one = self.standard.named(word)
        if one is not None and one["id"] == "twitch:sr":
            self.viewers.requested(message["user_id"], message["user"], values)
        self.standard.worked(word, rest, message, values)

    def needs(self):
        return self.ours.needs() | self.alert_list.needs() | self.moderation.needs() | self.chat_log.needs() | self.polls.needs() | self.ads.needs()

    def alerts(self):
        return [*dict.fromkeys((*self.alert_list.wanted(), *self.moderation.wanted(), *self.chat_log.wanted(), *self.polls.wanted()))]

    def alert(self, about):
        if about["kind"] == "held":
            self.moderation.held_event(about)
        elif about["kind"] in ("poll", "prediction"):
            self.polls.heard(about)
        else:
            self.viewers.alert(about)
            self.chat_log.alert(about)
            self.alert_list.heard(about)

    def needs_changed(self):
        if hasattr(self.twitch, "needs_changed"):
            self.twitch.needs_changed()

    def rewards(self):
        return self.rewards_list.for_twitch(False)

    def powerups(self):
        return self.rewards_list.for_twitch(True)

    def reward_synced(self, key, values):
        self.rewards_list.synced(key, values)

    powerup_synced = reward_synced

    def reward_used(self, key, use):
        self._log_reward(key, use)
        self.rewards_list.used(key, use)

    def powerup_used(self, key, use):
        self._log_reward(key, use, use["bits"])
        self._count_bits(use)
        self.rewards_list.used(key, use, use["bits"])

    def _count_bits(self, use):
        if use.get("bits") and not use.get("late"):
            self.viewers.add(use.get("user_id"), use["user"], "bits", use["bits"])

    def _log_reward(self, key, use, bits=0):
        item = self.item(key)
        if item is not None and not use.get("late"):
            self.event_log.reward(use["user"], item["name"], bits or item["price"], bool(bits))

    def powerups_linked(self):
        return [iid.partition(":")[2] for iid, item in self.settings["after_rewards"].items() if iid.startswith("linked:") and item["do"]]

    def linked_used(self, twitch_id, use):
        self._count_bits(use)
        self.event_log.reward(use["user"], use["title"], use["bits"], True)
        self.rewards_list.linked_used(twitch_id, use)

    def reward_worked(self, owner, key, use, values):
        one = self.rewards_list.get(f"{owner}:{key}")
        if one is not None:
            self.event_log.reward(use["user"], one["name"], one["price"], one["bits"], (values or {}).get("sound", ""))
        if owner == "twitch" and key in ("reward:song", "reward:bits"):
            self.viewers.requested(use.get("user_id"), use["user"], values)
        self._count_bits(use)
        self.rewards_list.worked(owner, key, use, values)

    def commands(self):
        return self.chat.words()

    @staticmethod
    def knows_shared():
        """For the Twitch plugin: commands from the other chats of a shared chat are looked at here (see commands.shared_ok)."""
        return True

    def command_typed(self, word, rest, message):
        self.chat.typed(word, rest, message)

    def heard(self, message):
        self.moderation.heard(message)
        self.timers.heard(message)
        self.chat_log.heard(message)

    def seen(self, message, ours):
        self.viewers.seen(message, ours)
        self.chat_log.seen(message, ours)

    def gone(self, what):
        self.chat_log.gone(what)

    def status_changed(self):
        live = self.live
        if live != self._live:
            self._live = live
            # (The player can start, or connect again, in the middle of a stream.)
            new = live and self.settings["live_at"] < (self.twitch.stream["began"] or time.time()) - INTERRUPTED
            self.questions.live_changed(live, new)
            self.polls.live_changed(live)
            if new:
                self.timers.stream_started()
                self.discord.stream_started()
            elif not live and self.connected and getattr(self.twitch, "live", None) is False:     # (not when the connection is lost)
                self.timers.stream_ended()
                self.discord.stream_ended()
            if new:
                self.viewers.new_stream()
                self.counters.new_stream()
                self.variables.new_stream()
                self.rewards_list.rising.new_stream()
                self.moderation.new_stream()
            self.settings["live_at"] = time.time()
            self.save()
        if self.page is not None:
            self.page.refresh()

    # ------------------------------------------------------------ windows
    def make_pages(self, host):
        self.page = SettingsPages(self, host)
        return self.page

    @staticmethod
    def hosts_twitch():
        """For the plugin Twitch: its pages are among ours (see settings.TWITCH)."""
        return True

    def open_twitch_page(self, index):
        """For the plugin Twitch: open one of its pages (its number there)."""
        self.api.open_settings(TWITCH[index] if 0 <= index < len(TWITCH) else TWITCH[0])

    def make_tool(self, host):
        return ModTool(self, host)

    def make_chat(self, host):
        return ChatTool(self, host)

    def make_questions(self, host):
        return QuestionTool(self, host)

    def make_polls(self, host):
        return PollTool(self, host)

    def open_chat_page(self):
        self.api.open_settings(CHAT_PAGE)

    def open_quotes(self):
        self.api.open_settings(COMMANDS_PAGE)
        if self.page is not None:
            self.page.show_tab(TABS.index(QUOTES))

    def show_viewer(self, name):
        """In the tool Moderator."""
        self.api.open_tool()
        if self.moderation.tool is not None:
            self.moderation.tool.show(name)

    # ------------------------------------------------------------ the Stream Deck
    def remote_state(self):
        now, left = self.read_aloud.now, self.ads.left()
        return {"shield": bool(self.moderation.shield), "held": len(self.moderation.held), "keys": True, "paused": bool(self.settings["paused"]),
                "reading": {"user": now["user"] if now else "", "waiting": len(self.read_aloud.waiting), "on": now is not None},
                "ad": int(left) if left is not None else None}

    def remote_read(self, params):
        """For the Stream Deck's key “Plugin action”: what it can do."""
        keys = [{"id": "cmd:" + name, "name": name, "group": "Commands"} for name in sorted(dict.fromkeys(
            [one["name"] for one in self.settings["commands"] if one.get("name")] + self.ours.words()), key=str.casefold)]
        keys += [{"id": key, "name": name, "group": "Stream helper"} for key, name in REMOTE_KEYS.items()]
        return {"keys": keys}

    def remote_act(self, params):
        do = params.get("do")
        if do == "key":
            return self._key(str(params.get("key") or ""))
        if do in REMOTE_KEYS:
            return self._key(do)
        if do != "shield":
            return {"ok": False, "error": "do: key, shield, " + ", ".join(REMOTE_KEYS)}
        if not self.connected or not self.moderation.can(SHIELD):
            return {"ok": False, "error": "Twitch has to allow it first"}
        self.moderation.toggle_shield("the Stream Deck")
        return {"ok": True}

    def _key(self, key):
        if key.startswith("cmd:"):
            if not self.connected:
                return {"ok": False, "error": "Not connected with Twitch"}
            name, twitch, streamer = key[4:].split()[0].casefold() if key[4:].split() else "", self.twitch, self.streamer
            message = {"id": "", "user": streamer, "user_id": "", "login": streamer.casefold(), "roles": {"broadcaster"}, "mod": True,
                       "blocked": False, "reply": None, "text": name, "answer": lambda text, way="": twitch.say(text, streamer, "announce" if way == "announce" else "message")}
            self.command_typed(name, "", message)        # (as if you typed it in chat)
        elif key == "skipread":
            self.read_aloud.skip()
        elif key == "stopread":
            self.read_aloud.stop_all()
        elif key == "pause":
            self.change(paused=not self.settings["paused"])
        elif key == "snooze":
            self.ads.snooze(lambda text: self.api.log(f"snooze, from the Stream Deck: {text}"))
        elif key == "shield":
            return self.remote_act({"do": "shield"})
        else:
            return {"ok": False, "error": "that isn't something it can do"}
        return {"ok": True}

    def close(self):
        if not self._closing:           # (without us nothing would make them cheaper again)
            self.rewards_list.rising.look_again(everything=True)
        if self._save:
            self.save()
        self.viewers.save()
        self.alert_list.close()
        self.chat_log.close()
        self.read_aloud.close()
        self.duck.close()
        self.lol_game.close()
        if self.page is not None:               # (Settings doesn't tell us any more, and the pages of Twitch in ours go too)
            self.page.closed()
        if self.twitch is not None:
            self.twitch.leave(self.api.id)


_plugin = None
REMOTE_KEYS = {"skipread": "Skip what is read", "stopread": "Stop all reading", "pause": "Pause everything (commands, timers, rewards)",
               "snooze": "Snooze the next ad", "shield": "Shield"}


def activate(api):
    global _plugin
    _plugin = StreamHelper(api)
    api.add_settings(PAGES, _plugin.make_pages)
    api.hide_pages(TWITCH_PAGES)            # (until the plugin Twitch is there, see _look)
    api.add_tool("Chat", _plugin.make_chat, key="chat")
    api.add_tool("Questions", _plugin.make_questions, key="questions")
    api.add_tool("Polls", _plugin.make_polls, key="polls")
    api.add_tool("Moderator", _plugin.make_tool)
    _plugin.questions.changed()
    api.share("rising", _plugin.rewards_list.rising)
    api.add_remote(read=_plugin.remote_read, act=_plugin.remote_act, state=_plugin.remote_state)
    api.add_block("waiting", "Waiting for you", lambda block: WaitingBlock(_plugin, block), place="side", height=140)
    api.add_block("events", "Events", lambda block: EventsBlock(_plugin, block), place="side", height=160)
    api.add_block("chat", "Chat", lambda block: ChatBlock(_plugin, block), place="side", height=260)


def deactivate(api):
    if _plugin is not None:
        _plugin.close()
