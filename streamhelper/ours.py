"""Our own standard commands: those for mods (!addcom, !editcom, !delcom, !break and !permit), those about the stream (!clip, !uptime, …), the music
(!pause, !play and !volume), and those about League of Legends.
This has the same standard(), texts and so on as the object that the Twitch plugin shares (see its extras.py); what they do is in
streamcommands.py and league.py.

What's changed is in settings["mod_commands"], {"add": {"on", "name", "who", and the ticks}}, and settings["mod_texts"], {id of a
text: {"text", "way", "all"}}.
"""

import re
import time

from .alerts import AUTOMOD, SHOUTOUTS
from .commands import answering, shared_ok

FIELD = re.compile(r"\{(\w+)\}")
MODS = {"mods": "Mods and me", "me": "Only me"}        # who can use those for mods: others could make you say anything
# key: (its name, what it does, the title of its window, seconds to wait, is the wait for each viewer?)
MOD = {"add": ("!addcom", "Adds a command from chat", "Add a command", 0, True),
       "edit": ("!editcom", "Changes what a command says", "Change a command", 0, True),
       "delete": ("!delcom", "Removes a command", "Remove a command", 0, True),
       "break": ("!break", "Starts and ends your break", "Take a break", 0, True),
       "permit": ("!permit", "Lets a viewer post one link", "Allow one link", 0, True),
       "skiptts": ("!skiptts", "Stops what's read aloud now", "Skip what's read aloud", 0, True),
       "nowplaying": ("!nowplaying", "Turns the new song in chat on or off", "The new song in chat", 0, True),
       "poll": ("!poll", "Starts a poll on Twitch", "Start a poll", 0, True),
       "endpoll": ("!endpoll", "Ends the poll", "End the poll", 0, True),
       "predict": ("!predict", "Starts and ends a prediction", "A prediction", 0, True),
       "credits": ("!credits", "Rolls the credits in OBS", "Roll the credits", 0, True)}
STREAM = {"clip": ("!clip", "Makes a clip of your stream", "Make a clip", 30, False),
          "title": ("!title", "Says the title, mods change it", "The title of your stream", 5, False),
          "game": ("!game", "Says the game, mods change it", "The game you stream", 5, False),
          "uptime": ("!uptime", "Tells how long you've been live", "How long you've been live", 10, False),
          "followage": ("!followage", "Tells how long they've followed", "How long they've followed", 10, True),
          "accountage": ("!accountage", "Tells how old their account is", "How old their account is", 10, True),
          "dice": ("!dice", "Throws a dice", "Throw a dice", 10, True),
          "ball": ("!8ball", "Answers a question", "Answer a question", 10, True),
          "quote": ("!quote", "Says something funny from before", "Say a quote", 10, False),
          "ask": ("!ask", "Puts a question in your list", "Ask you something", 5, True),
          "schedule": ("!schedule", "Tells when you stream next", "When you stream next", 10, False),
          "commands": ("!commands", "Sends viewers to the list on Discord", "The list of commands", 15, False)}
SHOUT = {"so": ("!so", "Sends viewers to another streamer", "Give a shoutout", 0, False)}
MUSIC = {"pause": ("!pause", "Pauses the music", "Pause the music", 0, False),
         "play": ("!play", "Plays the music again", "Play the music again", 0, False),
         "volume": ("!volume", "Tells how loud it is, or changes it", "How loud the music is", 0, False)}
LEAGUE = {"rank": ("!rank", "League: a player's rank", "Tell the rank", 5, True),
          "champion": ("!champion", "League: who they play", "Tell who they play", 5, True),
          "mastery": ("!mastery", "League: mastery of a player", "Tell the mastery", 5, True),
          "kda": ("!kda", "League: how your match goes", "Tell how the match goes", 5, False),
          "today": ("!today", "League: wins this stream", "Tell what was won and lost", 10, False)}
ALL = {**MOD, **SHOUT, **STREAM, **MUSIC, **LEAGUE}
AT_FIRST = {key: "mods" for key in (*SHOUT, *MUSIC)}       # who can use it, if that isn't everyone
OFF_AT_FIRST = {"commands"}                                 # (on once its list is on Discord: see first_list())
MOST_VOLUME = 70                        # what mods can set at most
FIRST_ALSO = {"rank": ["!elo"]}         # other names that they have at first
# key: {a setting: (its text, its value at first)}
TICKS = {"title": {"mods": ("Mods can change it with !title and the new one", True)},
         "game": {"mods": ("Mods can change it with !game and its name", True)},
         "so": {"twitch": ("Also Twitch's own shoutout, with a Follow button", True)},
         **{key: {"others": ("Viewers can ask for other players", True)} for key in ("rank", "champion", "mastery")}}
NEEDS = {"clip": "clips:edit", "followage": "moderator:read:followers", "title": "channel:manage:broadcast", "game": "channel:manage:broadcast",
         "so": SHOUTOUTS, "ask": AUTOMOD}
ONLY_WITH = {"title": "mods", "game": "mods", "so": "twitch"}      # (that tick of it needs it)
HOW = {"add": "{addcom} !socials Find me on…", "edit": "{editcom} !socials Now on…", "delete": "{delcom} !socials"}
ALLOW = ("Twitch hasn't allowed it yet", "That doesn't work yet: {channel} has to allow it on Twitch first.", ("channel", "user"))
NOBODY = ("There's no such viewer", "There's nobody called {target} on Twitch.", ("target", "user"))
NO_PLAYER = ("Nobody with that name", "I can't find {player} on {server}.", ("player", "server", "user"))
NO_NAME = ("No name, and none of yours", "Type a name with it: {command} name#tag", ("command", "user"))
RIOT = ("Riot doesn't answer", "Riot doesn't answer now. Try again in a minute.", ("user",))
RIOT_KEY = ("It isn't set up yet", "That doesn't work yet: {channel} has to fill in their Riot ID and a key first.", ("channel", "user"))
IDLE = ("No match", "{player} isn't in a match now.", ("player", "user"))
FAILED = ("It didn't work", "Twitch didn't answer. Try it again in a moment.", ("user",))
# id: (when it's said, the text, the words in it)
TEXTS = {
    "add_done": ("It's added", "{command} is added.", ("command", "user", "editcom", "delcom")),
    "add_how": ("Something is missing", "Type {addcom} !name and what it should say.", ("user", "addcom")),
    "add_mine": ("It's there already", "{command} is a command already. Change it with {editcom}.", ("command", "user", "editcom")),
    "add_no": ("That name can't be used", "{why}", ("why", "command", "user")),
    "edit_done": ("It's changed", "{command} is changed.", ("command", "user")),
    "edit_how": ("Something is missing", "Type {editcom} !name and what it should say.", ("user", "editcom")),
    "edit_none": ("There's no such command", "There's no command {command}.", ("command", "user", "addcom")),
    "delete_done": ("It's removed", "{command} is removed.", ("command", "user")),
    "delete_how": ("Something is missing", "Type {delcom} !name", ("user", "delcom")),
    "delete_none": ("There's no such command", "There's no command {command}.", ("command", "user")),
    "break_done": ("The break starts", "Time for a break! Back in {minutes}.", ("minutes", "user", "break")),
    "break_over": ("The break is over", "And we're back!", ("user",)),
    "break_already": ("It's a break already", "It's a break already, with {minutes} to go. End it with {break} off.", ("minutes", "user", "break")),
    "break_none": ("There's no break to end", "There's no break now.", ("user", "break")),
    "credits_off": ("The OBS overlay is off", "The credits can't roll: the OBS overlay isn't on.", ("user",)),
    "break_cant": ("It can't start now", "A break can't start now: “Starting soon” is still on.", ("user",)),
    "permit_done": ("They can", "{target} can post one link in the next minute.", ("target", "user")),
    "permit_how": ("No name with it", "Type {permit} and a name.", ("user", "permit")),
    "skiptts_none": ("Nothing is read", "Nothing is read aloud now.", ("user",)),
    "nowplaying_on": ("It's on now", "Each new song is said in chat again.", ("user",)),
    "nowplaying_off": ("It's off now", "New songs aren't said in chat any more.", ("user",)),
    "poll_how": ("Something is missing", "Type {poll_command} and: the question | an answer | another one", ("user", "poll_command")),
    "poll_wrong": ("Twitch wouldn't take it", "{why}", ("why", "user")),
    "poll_already": ("There's one already", "There's a poll already. End it with {endpoll}.", ("user", "endpoll")),
    "poll_failed": ("It didn't work", "{why}", ("why", "user")),
    "poll_allow": ALLOW,
    "endpoll_none": ("There's none", "There's no poll now.", ("user", "poll_command")),
    "endpoll_failed": ("It didn't work", "{why}", ("why", "user")),
    "predict_how": ("Something is missing", "Type {predict} and: the question | an answer | another one. Later {predict} close, {predict} won 1 or {predict} back.", ("user", "predict")),
    "predict_wrong": ("Twitch wouldn't take it", "{why}", ("why", "user")),
    "predict_already": ("There's one already", "There's a prediction already. End it with {predict} won 1, or {predict} back.", ("user", "predict")),
    "predict_none": ("There's none", "There's no prediction now.", ("user", "predict")),
    "predict_closed": ("It's closed already", "Nobody can choose any more. Who won? Type {predict} won and the number.", ("user", "predict")),
    "predict_which": ("Which one won?", "Type {predict} won and the number: {answers}", ("answers", "user", "predict")),
    "predict_failed": ("It didn't work", "{why}", ("why", "user")),
    "predict_allow": ALLOW,
    "so_done": ("A shoutout", "Go follow {target}! They last played {game}. {link}", ("target", "game", "link", "user")),
    "so_nogame": ("They never streamed", "Go follow {target}! {link}", ("target", "link", "user")),
    "so_how": ("No name with it", "Type {so} and a name.", ("user", "so")),
    "so_nobody": NOBODY,
    "so_failed": FAILED,
    "pause_done": ("It's paused", "The music is paused.", ("user", "play")),
    "pause_already": ("Nothing plays", "There's no music on now.", ("user", "play")),
    "play_done": ("It plays again", "The music plays again.", ("user", "song", "pause")),
    "play_already": ("It plays already", "The music plays already.", ("user", "song")),
    "play_nothing": ("Nothing to play", "There's no song to play.", ("user",)),
    "volume_done": ("How loud it is", "The music is at {volume}%.", ("volume", "user")),
    "volume_new": ("It's changed", "The music is at {volume}% now.", ("volume", "user")),
    "volume_how": ("That's no number", "Type {volume_command} and a number up to {most}, or + or −.", ("volume_command", "most", "user")),
    "quote_done": ("A quote", "#{number}: “{quote}” ({game}, {date})", ("number", "quote", "game", "date", "by", "user")),
    "quote_short": ("Without a game or a day", "#{number}: “{quote}”", ("number", "quote", "by", "user")),
    "quote_none": ("There are none yet", "There are no quotes yet.", ("user",)),
    "quote_missing": ("There's no such quote", "There's no quote with {text}.", ("text", "user")),
    "quote_added": ("It's saved", "Quote #{number} is saved.", ("number", "quote", "user")),
    "quote_deleted": ("It's taken away", "Quote #{number} is gone.", ("number", "user")),
    "quote_how": ("Something is missing", "Type {quote_command} add and what was said, or {quote_command} delete and its number.", ("quote_command", "user")),
    "ask_done": ("It's in the list", "{user}, your question is in the list: number {number}.", ("user", "number", "text")),
    "ask_how": ("Nothing was asked", "Type {ask} and your question.", ("ask", "user")),
    "ask_closed": ("They're closed", "Questions are closed now.", ("user",)),
    "ask_already": ("They have one waiting", "{user}, you have a question in the list already.", ("user",)),
    "ask_full": ("The list is full", "The list is full now. Try it later.", ("user",)),
    "ask_no": ("It isn't allowed", "{user}, that question can't be in the list.", ("user",)),
    "ask_failed": FAILED,
    "ask_allow": ALLOW,
    "clip_done": ("The clip is there", "{user} made a clip: {link}", ("user", "link", "title", "song")),
    "clip_start": ("Right away", "Making a clip…", ("user",)),
    "clip_offline": ("The stream isn't live", "There's nothing to clip: the stream isn't live.", ("user",)),
    "clip_failed": ("It didn't work", "That clip didn't work. Try it again in a moment.", ("user",)),
    "clip_wait": ("During the wait", "A clip was just made: {link}", ("user", "link", "title", "song")),
    "clip_allow": ALLOW,
    "title_done": ("The title", "The title is: {title}", ("title", "user")),
    "title_new": ("It's changed", "The title is now: {title}", ("title", "user")),
    "title_refused": ("Twitch doesn't accept it", "Twitch doesn't accept that title.", ("user",)),
    "title_failed": FAILED,
    "title_allow": ALLOW,
    "game_done": ("The game", "The stream is about {game}.", ("game", "user")),
    "game_new": ("It's changed", "The game is now {game}.", ("game", "user")),
    "game_none": ("There's no such game", "Twitch has no game called {text}.", ("text", "user")),
    "game_failed": FAILED,
    "game_allow": ALLOW,
    "uptime_done": ("You're live", "Live for {uptime}, playing {game}.", ("uptime", "game", "user")),
    "uptime_offline": ("The stream isn't live", "The stream isn't live now.", ("user",)),
    "schedule_done": ("Your next streams", "Next: {next}. {later}", ("next", "when", "later", "week", "user")),
    "schedule_vacation": ("You're on vacation", "On vacation, back on {back}!", ("back", "next", "user")),
    "schedule_none": ("Nothing planned", "There's no stream planned yet. Follow to see when I'm live!", ("user",)),
    "schedule_failed": FAILED,
    "commands_done": ("The list", "All commands are on our Discord: {link}", ("link", "message", "user")),
    "commands_none": ("There's no list yet", "There's no list of commands yet.", ("user",)),
    "followage_done": ("They follow", "{target} has followed for {time}, since {date}.", ("target", "time", "date", "user")),
    "followage_none": ("They don't follow", "{target} doesn't follow the channel yet.", ("target", "user")),
    "followage_own": ("It's you", "{target} is the one who's streaming!", ("target", "user")),
    "followage_nobody": NOBODY,
    "followage_failed": FAILED,
    "followage_allow": ALLOW,
    "accountage_done": ("How old it is", "The account of {target} is {time} old, made on {date}.", ("target", "time", "date", "user")),
    "accountage_nobody": NOBODY,
    "accountage_failed": FAILED,
    "dice_done": ("It's thrown", "{user} throws {number}!", ("user", "number", "dice")),
    "dice_how": ("That's no dice", "Type !dice, !dice 20 or !dice 2d6", ("user",)),
    "ball_done": ("The answer", "Yes, for sure.\nLooks good to me.\nI'd say so.\nThe signs say yes.\nOnly if you believe in it.\nAsk me again after this song."
                  "\nHard to say right now.\nThe stars are busy, try again later.\nI wouldn't count on it.\nBetter not.\nNo.\nHa! No way.", ("user", "text")),
    "ball_how": ("Nothing was asked", "Ask me something, such as: {8ball} will we win this one?", ("user", "8ball")),
    "rank_done": ("The rank", "{player} is {rank} with {lp} LP", ("player", "rank", "lp", "wins", "losses", "server", "user")),
    "rank_unranked": ("Not ranked (yet)", "{player} has no rank this season.", ("player", "server", "user")),
    "rank_none": NO_PLAYER, "rank_how": NO_NAME, "rank_failed": RIOT, "rank_key": RIOT_KEY,
    "champion_done": ("In a match", "{player} is playing {champion}{position}", ("player", "champion", "position", "server", "user")),
    "champion_last": ("Not in a match", "{player} isn't in a match. The last one was with {champion}.", ("player", "champion", "server", "user")),
    "champion_idle": ("No match at all", *IDLE[1:]),
    "champion_none": NO_PLAYER, "champion_how": NO_NAME, "champion_failed": RIOT, "champion_key": RIOT_KEY,
    "mastery_done": ("With one champion", "{player} has mastery {level} with {champion}: {points} points", ("player", "champion", "level", "points", "user")),
    "mastery_best": ("The best three", "{player} is best with {champions}", ("player", "champions", "user")),
    "mastery_never": ("Never played", "{player} has no mastery with {champion} yet.", ("player", "champion", "user")),
    "mastery_which": ("No such champion", "I know no champion called {text}. For a player, type their tag too: {command} name#tag", ("text", "command", "user")),
    "mastery_none": NO_PLAYER, "mastery_how": NO_NAME, "mastery_failed": RIOT, "mastery_key": RIOT_KEY,
    "kda_done": ("In a match", "{kda} with {champion}, after {minutes}", ("kda", "champion", "minutes", "player", "user")),
    "kda_last": ("Not in a match", "The last match: {kda} with {champion}", ("kda", "champion", "player", "user")),
    "kda_idle": ("No match at all", *IDLE[1:]), "kda_none": NO_PLAYER, "kda_failed": RIOT, "kda_key": RIOT_KEY,
    "today_done": ("Won and lost", "{wins} and {losses} today", ("wins", "losses", "player", "user")),
    "today_nothing": ("Nothing yet", "No matches are over yet today.", ("player", "user")),
    "today_none": NO_PLAYER, "today_failed": RIOT, "today_key": RIOT_KEY,
}
ABOUT = {"command": "the command that they typed", "user": "who typed it", "why": "why not, such as “!sr is a command already”",
         "channel": "your channel", "target": "who it's about", "minutes": "such as “5 minutes”", "link": "the link of the clip",
         "title": "the title", "game": "the game", "text": "what they typed", "uptime": "such as “2 hours and 5 minutes”",
         "time": "such as “2 years and 3 months”", "date": "such as “5 March 2024”", "number": "what they threw", "dice": "such as “2d6”",
         "player": "such as “PixelFox#EUW”", "rank": "such as “Gold II”", "lp": "their League Points", "wins": "how many were won",
         "losses": "how many were lost", "server": "your server, such as “Europe West”", "champion": "the champion",
         "position": "such as “, mid”, or nothing", "level": "their mastery with them", "points": "their mastery points",
         "champions": "such as “Ahri (12) and Zed (7)”", "kda": "kills, deaths and assists",
         "volume": "how loud, such as 40", "most": "the most they can set", "quote": "what was said", "by": "who added it", "song": "what's playing",
         "answers": "such as “1 Yes, 2 No”", "next": "such as “Wednesday 20:00 – League of Legends”", "when": "such as “in 2 days”",
         "later": "such as “Then Sunday 15:00 – Music. Friday is off this week.”", "week": "the streams of the coming 7 days",
         "back": "when your vacation ends, such as “6 January”"}
ABOUT_OF = {"quote_done": {"number": "its number", "game": "the game that was on"}, "quote_added": {"number": "its number"}, "quote_deleted": {"number": "its number"},
            "ask_done": {"number": "its place in the list", "text": "the question"}, "so_done": {"game": "what they streamed last", "link": "the link of their channel"},
            "so_nogame": {"link": "the link of their channel"},
            "clip_done": {"song": "the song that was playing, or nothing"}, "clip_wait": {"song": "the song that was playing, or nothing"}}         # where those above don't fit
CALLED = {"addcom": "add", "editcom": "edit", "delcom": "delete", "break": "break", "8ball": "ball", "permit": "permit", "so": "so", "ask": "ask",
          "play": "play", "pause": "pause", "volume_command": "volume", "quote_command": "quote", "poll_command": "poll", "endpoll": "endpoll", "predict": "predict"}       # {words} that are the name of a command
EXAMPLE = {"command": "!socials", "why": "!sr is a command already: requests a song.", "minutes": "5 minutes", "link": "https://clips.twitch.tv/…",
           "title": "Chill evening with music", "game": "Minecraft", "text": "will we win?", "uptime": "2 hours and 5 minutes",
           "time": "2 years and 3 months", "date": "5 March 2024", "number": "4", "dice": "1d6", "target": "Ann", "player": "PixelFox#EUW", "rank": "Gold II", "lp": "64", "wins": "41",
           "losses": "38", "server": "Europe West", "champion": "Ahri", "position": ", mid", "level": "12", "points": "148,320",
           "champions": "Ahri (12), Thresh (9) and Zed (7)", "kda": "7 / 2 / 11", "volume": "40", "most": "70", "quote": "Who put a wall there?", "by": "Zed", "song": "Gourmet Race by Jun Ishikawa", "answers": "1 Yes!, 2 Never",
           "next": "Wednesday 20:00 – League of Legends", "when": "in 2 days", "later": "Then Sunday 15:00 – Music. Friday is off this week.",
           "week": "Wed 20:00 League of Legends · Sun 15:00 Music", "back": "6 January"}
EXAMPLES = {"quote_done": {"number": "25", "game": "Mario Kart World", "date": "14 December"}, "quote_added": {"number": "27"}, "quote_deleted": {"number": "27"},
            "quote_missing": {"text": "“mouse”"}, "ask_done": {"number": "3"}, "so_done": {"link": "twitch.tv/ann", "game": "Celeste"}, "so_nogame": {"link": "twitch.tv/ann"},
            "mastery_which": {"text": "Zedd"}, **{f"{key}_wrong": {"why": "Type two answers or more."} for key in ("poll", "predict")},
            **{f"{key}_failed": {"why": "Twitch didn't answer. Try it again in a moment."} for key in ("poll", "endpoll", "predict")}, "today_done": {"wins": "3 wins", "losses": "1 loss"}, "kda_done": {"minutes": "24 minutes"},
            **{f"{key}_how": {"command": LEAGUE[key][0]} for key in ("rank", "champion", "mastery")}}      # where those above don't fit


class OurCommands:
    def __init__(self, plugin, does):
        """does: {key: a function(rest, message, reply)} that calls reply(which text, done=False, **what's filled in)."""
        self.plugin, self.does = plugin, does
        self._used = {}                 # (command, viewer or "") -> when
        settings = plugin.settings
        if not settings.pop("from_chat", True):         # (one tick for those three, before they were in the list)
            settings["mod_commands"] = {key: {"on": False} for key in HOW}
        # A new one that the user made already stays off: theirs goes on.
        theirs = {name for one in settings["commands"] for name in (one["name"], *one["also"])}
        for key in ALL:
            if key not in settings["met"]:
                settings["met"].append(key)
                if ALL[key][0] in theirs:
                    settings["mod_commands"].setdefault(key, {"on": False})
                self._first_names(key, theirs)

    def _first_names(self, key, taken=()):
        also = [name for name in FIRST_ALSO.get(key, ()) if name not in taken]
        if also and f"streamhelper:{key}" not in self.plugin.settings["standard"]:
            self.plugin.standard.keep(f"streamhelper:{key}", also=also)

    def _kept(self, key):
        return self.plugin.settings["mod_commands"].get(key, {})

    def name(self, key):
        return self._kept(key).get("name") or ALL[key][0]

    def is_on(self, key):
        return self._kept(key).get("on", key not in OFF_AT_FIRST)

    def first_list(self):
        """The list of commands is on Discord for the first time: !commands goes on, unless it was turned off or on before."""
        if "on" not in self._kept("commands"):
            self.change_standard("commands", on=True)

    def setting(self, key, name):
        return self._kept(key).get(name, TICKS.get(key, {}).get(name, ("", ""))[1])

    def standard(self):
        found = []
        for key, (first, about, title, wait, each) in ALL.items():
            one = {"key": key, "name": self.name(key), "first": first, "on": self.is_on(key), "about": about, "title": title, "who": AT_FIRST.get(key, "all"),
                   "wait": wait, "each": each, "group": "mods" if key in MOD or key in SHOUT else "songs" if key in MUSIC else "stream"}
            if key in MOD:
                one.update(who=self._kept(key).get("who", "mods"), whos=MODS)
            if key in TICKS:
                one["ticks"] = {name: (text, self.setting(key, name)) for name, (text, _) in TICKS[key].items()}
            found.append(one)
        return found

    def change_standard(self, key, **values):
        """on, name, who (those for mods) and the ticks."""
        self.plugin.settings["mod_commands"][key] = {**self._kept(key), **values}
        self.plugin.needs_changed()

    def reset(self, key):
        self.plugin.settings["mod_commands"][key] = {name: value for name, value in self._kept(key).items() if name in ("on", "webhook", "most", "adds", "deletes", "length", "alert")}
        self._first_names(key, {name for one in self.plugin.settings["commands"] for name in (one["name"], *one["also"])})
        self.plugin.needs_changed()

    def words(self):
        return [self.name(key) for key in ALL if self.is_on(key)]

    def needs(self):
        """What Twitch has to allow for those that are on."""
        return {need for key, need in NEEDS.items() if self.is_on(key) and (key not in ONLY_WITH or self.setting(key, ONLY_WITH[key]))}

    def how(self):
        """How to type those that change commands."""
        return "\n".join(self._fill(text, {}) for key, text in HOW.items() if self.is_on(key))

    # ------------------------------------------------------------ their texts
    def _fill(self, text, values):
        values = {**{word: self.name(key) for word, key in CALLED.items()}, **values}
        return FIELD.sub(lambda m: " ".join(str(values.get(m[1], m[0])).split()), text)

    def text_groups(self, key):
        return [("Texts", [(tid, when) for tid, (when, _, _) in TEXTS.items() if tid.startswith(key + "_")])]

    def text(self, tid):
        return {"text": TEXTS[tid][1], "way": "", "all": False, **self.plugin.settings["mod_texts"].get(tid, {}),
                "standard": TEXTS[tid][1], "part": False}

    def change_text(self, tid, text, way, sends_all):
        text = "\n".join(line for line in (" ".join(line.split()) for line in text.split("\n")) if line)
        now = {"text": text, "way": way, "all": sends_all}
        if not text or now == {"text": TEXTS[tid][1], "way": "", "all": False}:         # (empty: the standard one)
            self.plugin.settings["mod_texts"].pop(tid, None)
        else:
            self.plugin.settings["mod_texts"][tid] = now
        self.plugin.save_soon()

    def text_words(self, tid):
        own = ABOUT_OF.get(tid, {})
        return [(word, own.get(word) or ABOUT[word] if word in own or word in ABOUT else f"the command {ALL[CALLED[word]][0]}, also if it has another name") for word in TEXTS[tid][2]]

    @property
    def ways(self):
        return self.plugin.twitch.ways if self.plugin.twitch is not None else {}

    def connected(self):
        return self.plugin.connected

    def example(self, tid, line, way="", user="Ann"):
        values = {**EXAMPLE, **EXAMPLES.get(tid, {}), "user": user, "channel": self.plugin.streamer}
        return ("@Ann " if way == "mention" else "") + self._fill(line, {word: values[word] for word in TEXTS[tid][2] if word in values})

    def test_text(self, tid, line, way=""):
        user = self.plugin.streamer
        return self.plugin.twitch.say(self.example(tid, line, user=user), user, way or "message") if self.connected() else ""

    # ------------------------------------------------------------ somebody typed one
    def typed(self, word, rest, message):
        """Returns True if it's one of these."""
        plugin = self.plugin
        one = next((o for o in plugin.standard.list if o["owner"] == "streamhelper" and o["on"] and o["name"].casefold() == word), None)
        if one is None:
            return False
        if not plugin.chat.may(one["who"], message) or not shared_ok(plugin, one, message):
            return True
        message = answering(message, one)
        now, viewer = time.monotonic(), (one["key"], message["user_id"] if one["each"] else "")
        if not (message["mod"] and plugin.settings["mods_free"]) and now - self._used.get(viewer, -1e9) < one["wait"]:
            last = plugin.stream_commands.last_clip
            if one["key"] == "clip" and last is not None and now - last["at"] < one["wait"] + 60:      # (the one that was just made)
                self._say("clip_wait", message, {"user": message["user"], "channel": plugin.streamer, "link": last["link"], "title": last["title"],
                                             "song": last.get("song", "")})
            return True
        if len(self._used) > 5000:
            self._used.clear()
        self._used[viewer] = now

        def reply(which, done=False, **values):
            if which:                   # ("": it did what it does, and there's nothing to say)
                self._say(f"{one['key']}_{which}", message, {"user": message["user"], "channel": plugin.streamer, **values})
            if done:
                plugin.standard.worked(word, rest, message, {})
        self.does[one["key"]](" ".join(rest.split()), message, reply)
        return True

    def _say(self, tid, message, values):
        text = self.text(tid)
        lines = [line for line in text["text"].split("\n") if line]
        lines = lines if text["all"] else [self.plugin.pick(tid, lines)]
        if text["way"] != "none":
            message["answer"]("\n".join(self._fill(line, values) for line in lines), text["way"])
