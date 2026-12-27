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
    screenshots.py  the screenshots that commands, rewards and the Stream Deck take in OBS: kept, posted, and the page Screenshots
                  (screenshotpage.py); cheese.py has the ready-made reward “Say cheese!”
    commandlist.py  the list of commands on Discord, for !commands: the tab Commands › On Discord (commandlistpage.py)
    ready.py      “Ready to go live?”: the check before a stream, its window, and its choices in Settings › General
    hype.py       a hype train: alerts, chat texts, the bar in OBS and the record (hypepage.py: its window)
    breakclips.py clips of the channel during a break or Starting soon, in OBS overlay's Clips source (clipspage.py)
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
from .deck import Deck
from .obscard import needs_obs
from .keywords import Keywords
from .league import League
from .moderation import Moderation
from .modtool import ModTool
from .ours import OurCommands
from .readaloud import ReadAloud
from .discord import Discord
from .schedule import Schedule
from .screenshots import Screenshots
from .patchnotes import PatchNotes
from .commandlist import CommandList
from .ready import Ready
from .hype import Hype
from .goals import Goals
from .breakclips import BreakClips
from .shoutclips import ShoutClips
from .modlog import ModLog
from .songplay import SongPlayer
from .streamlog import StreamLog
from .credits import Credits
from .duck import Duck
from .lolgame import LolGame
from .chatlog import ChatLog
from .chattool import ChatBlock, ChatTool
from .chatview import Pictures
from .eventpage import EventsBlock
from .polls import Polls
from .polltool import PollTool
from .giveaway import Giveaways
from .questions import Questions
from .questiontool import QuestionTool
from .quotes import Quotes
from .rewardpage import WaitingBlock
from .rewards import Rewards
from .rewardpics import RewardPictures
from .settings import CHAT_PAGE, COMMANDS_PAGE, PAGES, QUOTES, TABS, TWITCH, SettingsPages
from .tabs import GROUPS, WHERE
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
    "tabs": {},                 # our page in Settings -> its tab that was chosen last, see tabs.py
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
    "alert_boxes": [{"number": 1, "name": "Main"}],    # sources in OBS for the alerts (?box=2): an alert picks one, see alerts.py
    "last_alerts": {},          # {last.follower} and so on
    "events": [],               # what happened, see events.py
    "event_rules": {},
    "league": {},               # see league.py
    "moderation": {},           # see moderation.py
    "mod_log": [],
    "discord_mod_log": {},      # the moderator log on Discord: RULES of modlog.py
    "mod_back": {},
    "chat": {},                 # what's different from RULES in chatlog.py
    "wall": {},                 # the emote wall: what's different from RULES in wall.py
    "discord": {},              # live on Discord: what's different from RULES in discord.py
    "schedule": {},             # the stream schedule: what's different from RULES in schedule.py
    "patch_notes": {},          # what changed, for Discord: see patchnotes.py
    "duck": {},                 # the music softer while you talk: what's different from RULES in duck.py
    "count_viewers": True,      # see viewers.py
    "quotes": [],               # see quotes.py
    "questions": [],            # see questions.py
    "question_rules": {},
    "polls": [],                # the saved ones, see polls.py
    "poll_rules": {},
    "poll_items": {},
    "screenshots": {},          # what's different from RULES in screenshots.py
    "ready": {},                # “Ready to go live?”: what's different from RULES in ready.py
    "hype": {},                 # a hype train: RULES of hype.py
    "goals": [],                # the goals for followers, subs and Bits: see goals.py
    "clips": {},                # clips during the break: RULES of breakclips.py
    "shout_clips": {},          # a shoutout with a clip: RULES of shoutclips.py
    "webhooks": {},             # Settings › Webhooks: see webhooks.py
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
                         "moderation": {}, "mod_log": [], "mod_back": {}, "chat": {}, "wall": {}, "discord": {}, "schedule": {}, "patch_notes": {}, "duck": {}, "quotes": [], "questions": [], "question_rules": {}, "polls": [], "poll_rules": {}, "poll_items": {}, "ready": {}, "hype": {}, "clips": {}, "shout_clips": {}, "discord_mod_log": {},
                         **api.load_settings({})}
        self.counters = Counters(self)
        self.variables = Variables(self)
        self.event_log = Events(self)
        self.deck = Deck(self)
        self._chat_dock = self._helper_dock = self._polls_dock = self._giveaway_dock = None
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
        self.screenshots = Screenshots(self)
        self._slides = None             # OBS overlay's slideshow, as last told (see slides_changed)
        self.schedule = Schedule(self)
        self.patch_notes = PatchNotes(self)
        self.command_list = CommandList(self)
        self.mod_log = ModLog(self)
        from .webhooks import Webhooks
        self.webhooks = Webhooks(self)          # (all of them in one place: Settings › Webhooks)
        from . import outlet
        outlet.setup(self)                      # (228: the links of the Discord bot's own webhooks, kept)
        self.ready = Ready(self)
        self.hype = Hype(self)
        self.goals = Goals(self)
        self.break_clips = BreakClips(self)
        self.shout_clips = ShoutClips(self)
        self.song_player = SongPlayer(self)
        self.stream_log = StreamLog(self)
        self.credits = Credits(self)
        self.duck = Duck(self)
        self.lol_game = LolGame(self)
        self.read_aloud = ReadAloud(self)
        self.ours = OurCommands(self, {**self.stream_commands.does, **self.league.does})
        self.chat = Commands(self)
        self.keywords = Keywords(self)
        self.timers = Timers(self)
        self.ads = Ads(self)
        self.giveaways = Giveaways(self)
        self.rewards_list = Rewards(self)
        self.reward_pictures = RewardPictures(self)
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
        self.event_log.look_again()
        needs = self.needs()
        if needs != self._needs:        # (a command with a timeout, for example)
            self._needs = needs
            self.needs_changed()
        if self.page is not None:
            self.page.refresh()

    def others_changed(self):
        """Sound effects changed one of its rewards or Power-ups (in the window of a sound, for example): our list shows it now."""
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
        if self.page is not None and self.page.win.winfo_exists():      # (the tabs of the plugin Twitch, see settings.py)
            self.page.host.again()
        effects = self.effects
        if effects is not None and (self.api.id in effects.wanted) != self.uses_obs():
            effects.use(self.api.id, self.api.id not in effects.wanted)
        self.rewards_list.look_again()
        self.alert_list.look_again()
        self.event_log.to_obs()
        self.moderation.look()
        self.chat_log.look()
        self.discord.look()
        if self.api.shared("obs", "slides") is not self._slides:
            self.slides_changed()
        self.duck.look()
        self.lol_game.look()
        self.polls.look()
        self.viewers.look()
        self.ready.look()
        self.hype.look()
        self.break_clips.look()
        self.patch_notes.look_plan()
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
    def obs_league_alerts(self):
        """The source of OBS overlay for the alerts of League, or None (before 1.8.0)."""
        alerts = self.api.shared("obs", "league_alerts")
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

    def slides_changed(self):
        """Tell OBS overlay's slideshow which screenshots it shows: those of this stream, or else the last 30."""
        slides = self._slides = self.api.shared("obs", "slides")
        if not hasattr(slides, "set"):
            return
        shots = self.screenshots
        found = shots.of_stream() or shots.there()[:30]
        slides.set([{"path": shots.path(one), "caption": f"{one['who']} · {time.strftime('%H:%M', time.localtime(one['at']))}"} for one in found],
                   seconds=shots.rule("slide_seconds"), on_break=shots.rule("slides"), with_credits=shots.rule("slides_end"))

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
        return self.ours.needs() | self.alert_list.needs() | self.hype.needs() | self.moderation.needs() | self.chat_log.needs() | self.polls.needs() | self.ads.needs() | self.deck.needs() | self.schedule.needs() | self.mod_log.needs() | self.goals.needs()

    def alerts(self):
        return [*dict.fromkeys((*self.alert_list.wanted(), *self.hype.wanted(), *self.moderation.wanted(), *self.chat_log.wanted(), *self.polls.wanted(), *self.mod_log.wanted(), *self.goals.wanted()))]

    def alert(self, about):
        if about["kind"] == "sub_end":          # (a sub that wasn't renewed: only for the goals)
            self.goals.heard(about)
        elif about["kind"] == "held":
            self.moderation.held_event(about)
        elif about["kind"] in ("poll", "prediction"):
            self.polls.heard(about)
        elif about["kind"] == "hype":
            self.hype.heard(about)
        elif about["kind"] == "moderate":
            self.mod_log.heard(about)
        else:
            self.goals.heard(about)
            self.hype.counted(about)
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
        if not use.get("late"):
            self.giveaways.reward(key, use)

    def powerup_used(self, key, use):
        self._log_reward(key, use, use["bits"])
        self._count_bits(use)
        self.goals.powerup(use)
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
        self.giveaways.heard(message)

    def seen(self, message, ours):
        self.viewers.seen(message, ours)
        self.chat_log.seen(message, ours)
        self.credits.seen(message, ours)

    def gone(self, what):
        self.chat_log.gone(what)

    def status_changed(self):
        live = self.live
        if live != self._live:
            self._live = live
            self.api.after(2000, self.slides_changed)           # (live or not: other screenshots)
            # (The player can start, or connect again, in the middle of a stream.)
            new = live and self.settings["live_at"] < (self.twitch.stream["began"] or time.time()) - INTERRUPTED
            self.questions.live_changed(live, new)
            self.polls.live_changed(live)
            self.goals.live_changed(live and new)
            self.stream_log.live_changed(live, new)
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
        self.open_part(TWITCH[index] if 0 <= index < len(TWITCH) else TWITCH[0])

    def open_part(self, part):
        """One of the parts of our pages in Settings (see tabs.py): its page, on its tab."""
        if self.page is not None and self.page.win.winfo_exists():
            self.page.host.show(part)
            return
        group, tab = WHERE[part]
        self.change(tabs={**self.settings.get("tabs", {}), GROUPS[group][0]: tab})
        self.api.open_settings(group)

    def open_webhooks(self):
        """Settings › Webhooks (all webhooks, see webhooks.py)."""
        from .tabs import PARTS
        self.open_part(PARTS.index("Settings › Webhooks"))

    def make_tool(self, host):
        return ModTool(self, host)

    def make_chat(self, host):
        return ChatTool(self, host)

    def make_questions(self, host):
        return QuestionTool(self, host)

    def make_polls(self, host):
        return PollTool(self, host)

    def open_chat_page(self):
        self.open_part(CHAT_PAGE)

    def open_quotes(self):
        self.open_part(COMMANDS_PAGE)
        if self.page is not None:
            self.page.show_tab(TABS.index(QUOTES))

    def show_viewer(self, name):
        """In the tool Moderator."""
        self.api.open_tool()
        if self.moderation.tool is not None:
            self.moderation.tool.show(name)

    # ------------------------------------------------------------ the Stream Deck (see deck.py)
    def remote_state(self):
        return self.deck.state()

    def remote_read(self, params):
        return self._dock(params).read(params)

    def remote_act(self, params):
        return self._dock(params).act(params)

    @property
    def helper_dock(self):
        """The Stream helper dock in OBS (see helperdock.py): made when it first asks."""
        if self._helper_dock is None:
            from .helperdock import HelperDock
            self._helper_dock = HelperDock(self)
        return self._helper_dock

    def _dock(self, params):
        """Who answers the remote control: a dock in OBS (dock=chat, helper, polls or giveaway), or else the Stream Deck."""
        dock = params.get("dock")
        if dock == "polls":
            return self.polls_dock
        if dock == "giveaway":
            return self.giveaway_dock
        return self.chat_dock if dock == "chat" else self.helper_dock if dock == "helper" else self.deck

    @property
    def giveaway_dock(self):
        """The Giveaway dock in OBS (see giveawaydock.py): made when it first asks."""
        if self._giveaway_dock is None:
            from .giveawaydock import GiveawayDock
            self._giveaway_dock = GiveawayDock(self)
        return self._giveaway_dock

    @property
    def polls_dock(self):
        """The Polls & predictions dock in OBS (see polldock.py): made when it first asks."""
        if self._polls_dock is None:
            from .polldock import PollsDock
            self._polls_dock = PollsDock(self)
        return self._polls_dock

    @property
    def chat_dock(self):
        """The Chat dock in OBS (see chatdock.py): made when it first asks."""
        if self._chat_dock is None:
            from .chatdock import ChatDock
            self._chat_dock = ChatDock(self)
        return self._chat_dock

    def close(self):
        if not self._closing:           # (without us nothing would make them cheaper again)
            self.rewards_list.rising.look_again(everything=True)
        if self._save:
            self.save()
        self.viewers.save()
        self.stream_log.save()
        self.credits.close()
        self.hype.close()
        self.shout_clips.close()
        self.break_clips.close()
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


def activate(api):
    global _plugin
    _plugin = StreamHelper(api)
    api.add_settings(PAGES, _plugin.make_pages)
    api.add_tool("Chat", _plugin.make_chat, key="chat")
    api.add_tool("Questions", _plugin.make_questions, key="questions")
    api.add_tool("Polls", _plugin.make_polls, key="polls")
    api.add_tool("Moderator", _plugin.make_tool)
    _plugin.questions.changed()
    for wait in (5000, 30000):          # (where the patch notes start: once Sound effects and Twitch are there)
        api.after(wait, _plugin.patch_notes.check)
    api.share("rising", _plugin.rewards_list.rising)
    api.share("rewards_changed", _plugin.others_changed)
    from .for_discord import ForDiscord
    api.share("for_discord", ForDiscord(_plugin))      # (for the plugin “Discord bot”)
    from .lent import Lent
    api.share("discord_pages", Lent(_plugin))           # (its Discord pages, shown in the Discord bot when that's on)
    api.share("open_webhooks", _plugin.open_webhooks)   # (for the Discord bot's Messages page)
    api.add_remote(read=_plugin.remote_read, act=_plugin.remote_act, state=_plugin.remote_state)
    if hasattr(api, "add_secret"):      # (confidential: never in a backup; after restoring, the player asks to fill them in again)
        from .tabs import PARTS
        to = lambda part: (lambda: _plugin.open_part(PARTS.index(part)))
        hooks = "Settings › Webhooks"
        for file, name, part in (("discord_webhook.bin", "Discord: the webhook of the live message", hooks),
                                 ("schedule_webhook.bin", "Discord: the webhook of the schedule", hooks),
                                 ("patchnotes_webhook.bin", "Discord: the webhook of the patch notes", hooks),
                                 ("command_list_webhook.bin", "Discord: the webhook of the list of commands", hooks),
                                 ("command_list_mods_webhook.bin", "Discord: the webhook of the list of commands for mods", hooks),
                                 ("modlog_webhook.bin", "Discord: the webhook of the moderator log", hooks),
                                 ("screenshots_webhook.bin", "Discord: the webhook of the screenshots", hooks),
                                 ("action_webhook.bin", "Discord: the webhook of “Post to Discord”", hooks),
                                 ("riot.key", "Riot key (League of Legends)", "Settings › League of Legends")):
            api.add_secret(file, name, to(part))
    api.add_block("waiting", "Waiting for you", lambda block: WaitingBlock(_plugin, block), place="side", height=140)
    api.add_block("events", "Events", lambda block: EventsBlock(_plugin, block), place="side", height=160)
    api.add_block("chat", "Chat", lambda block: ChatBlock(_plugin, block), place="side", height=260)


def deactivate(api):
    if _plugin is not None:
        _plugin.close()
