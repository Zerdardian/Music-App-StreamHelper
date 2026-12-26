"""League of Legends: what !rank, !champion, !mastery, !kda and !today do (their names and texts are in ours.py), and the {lol.…} words. Riot and
the game itself answer (riot.py). Its tab on the page Settings is leaguepage.py.

In the settings: "league": {"id": "Name#TAG", "server", "when": "league" (only when that's the game on Twitch) or "always", "champion": the one that
!mastery is about when nothing is typed after it and the streamer isn't in a match ("": their best three)}. The key is in a
file of its own that only this Windows user can read (secret.py).
"""

import json
import os
import re
import time

from . import secret
from .riot import Nothing, Riot, RiotError, SERVERS, squeezed

GAME = "league of legends"
WHEN = {"league": "When I stream League", "always": "Always"}
RULES = {"id": "", "server": "euw1", "when": "league", "champion": "",
         # a prediction per game, the music, the source in OBS (see lolgame.py)
         "predict": False, "question": "Will we win this one?", "answers": "Win · Lose", "open": 180, "remake": True,
         "music_game": "as", "music_loading": "as", "music_after": "back", "music_lost": "",
         "obs_look": "rank", "obs_show": "league", "obs_rank": True, "obs_today": True, "obs_kda": True, "obs_break": False}
WORD = re.compile(r"\{lol\.(\w+)\}", re.I)
MATCH = {"champion", "kda", "time", "match", "mastery"}      # words that need to know if there's a match
ABOUT = {"player": "your Riot ID", "rank": "your rank, such as “Gold II”", "lp": "your League Points", "champion": "who you play now, or played last",
         "kda": "your kills, deaths and assists", "mastery": "your points with who you play", "time": "how long the match is on",
         "wins": "matches you won this stream", "losses": "and lost", "match": "yes or no: are you in a match",
         "kills": "your kills in this match", "deaths": "your deaths", "assists": "your assists",
         "victim": "who you killed (an alert of League)", "killer": "who killed you (an alert of League)",
         "streak": "such as “a triple kill”", "objective": "such as “Baron”", "result": "Victory or Defeat"}
UNKNOWN = {"rank": "Unranked", "lp": "0", "champion": "nobody", "kda": "0 / 0 / 0", "mastery": "0", "time": "0 minutes", "wins": "0", "losses": "0", "match": "no",
           "kills": "0", "deaths": "0", "assists": "0"}


def plural(number, word, more=""):
    return f"{number} {word if number == 1 else more or word + 's'}"


def split_name(text):
    """("Name", "TAG") of what's typed, such as "@Hide on bush #KR1"."""
    name, _, tag = text.strip().lstrip("@").partition("#")
    return " ".join(name.split()), "".join(tag.split())


class League:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        plugin.settings["league"] = {**RULES, **plugin.settings["league"]}
        if self.rule("server") not in SERVERS:
            plugin.settings["league"]["server"] = RULES["server"]
        self._file = os.path.join(self.api.data_dir, "riot.key")
        self.key = secret.load(self._file)
        self.riot = Riot()
        self.riot.change(self.key, self.rule("server"))
        self._kept_file = os.path.join(self.api.data_dir, "riot_kept.json")
        self._load_kept()
        self.status = None              # (what the page says about the account, about the key), each: (text, is it right?)
        self._checks = self._choices = 0
        self._words = {}                # {lol.…} as they were the last time
        self.does = {"rank": self._command(self._rank), "champion": self._command(self._champion), "mastery": self._command(self._mastery),
                     "kda": self._command(self._kda), "today": self._command(self._today)}

    def rule(self, name):
        return self.plugin.settings["league"][name]

    # ------------------------------------------------------------ kept after closing
    def _load_kept(self):
        """Who players are and matches that are over, as Riot told before the player was closed (for the same server)."""
        try:
            with open(self._kept_file, encoding="utf-8") as f:
                kept = json.load(f)
            if kept.get("server") == self.rule("server"):
                self.riot.keep(kept.get("items"))
        except (OSError, ValueError, AttributeError, TypeError):
            pass

    def save_kept(self):
        if not self.key:
            return
        try:
            with open(self._kept_file, "w", encoding="utf-8") as f:
                json.dump({"server": self.rule("server"), "items": self.riot.kept()}, f)
        except (OSError, TypeError, ValueError) as exc:
            self.api.log(f"League: what Riot told isn't kept: {exc}")

    def change(self, key=None, **values):
        """What's chosen on the page."""
        if key is not None and key != self.key:
            self.key = key
            secret.save(self._file, key, self.api.log)
        self.plugin.settings["league"].update(values)
        self.riot.change(self.key, self.rule("server"))
        self._words = {}
        self.plugin.changed()

    @property
    def used(self):
        """Did the user set anything up here?"""
        return bool(self.key or self.rule("id"))

    @property
    def on(self):
        """Is it League that's streamed? (Or doesn't that matter.)"""
        twitch = self.plugin.twitch
        return self.rule("when") == "always" or twitch is not None and twitch.stream["game"].casefold() == GAME

    @property
    def server(self):
        return SERVERS[self.rule("server")][0]

    @property
    def me(self):
        """How the streamer is called: not by a name in the game that they didn't fill in here."""
        name, tag = split_name(self.rule("id"))
        return f"{name}#{tag or self.riot.tag()}" if name else self.plugin.streamer

    def _my_id(self):
        """The streamer for Riot, or None without a Riot ID or a key."""
        name, tag = split_name(self.rule("id"))
        return self.riot.find(name, tag)[0] if name and self.key else None

    def _since(self):
        """Since when "today" is: the start of the stream, or midnight."""
        twitch = self.plugin.twitch
        began = twitch.stream["began"] if twitch is not None else 0
        return began or time.mktime((*time.localtime()[:3], 0, 0, 0, 0, 0, -1))

    # ------------------------------------------------------------ the page: does it work?
    def check(self):
        """Ask Riot about the account and the key; then status is filled in."""
        self._checks += 1
        number, name = self._checks, split_name(self.rule("id"))
        if not self.key:
            self.status = (("Needs the key, to look you up", False) if name[0] else ("", True), ("", True))
            self._show()
            return
        self.status = (("", True), ("Asking Riot…", True))
        self._show()

        def ask():
            told, real = ("", True), ""
            try:
                if not name[0]:
                    self.riot.level("-")                    # (only to see if the key is accepted)
                pid, real = self.riot.find(*name)
                told = (f"●  Found: level {self.riot.level(pid)}, {(self.riot.rank(pid) or {'rank': 'no rank this season'})['rank']}", True)
            except Nothing:
                if name[0]:
                    told = (f"●  Riot knows nobody called {self.me} on {self.server}", False)
            except RiotError as exc:
                return "", told, {"key": ("●  Riot doesn't accept this key. One for testing stops after a day: ask for a personal key", False),
                              "busy": ("●  Riot is asked too much right now. Try again in a minute", False)}.get(
                    exc.kind, ("●  Riot doesn't answer now", False))
            return real, told, ("●  It works", True)

        def done(found, error):
            if number == self._checks:
                if error is None and found[0] and found[0] != self.rule("id"):
                    self.plugin.settings["league"]["id"] = found[0]         # (as Riot writes it)
                    self.plugin.save_soon()
                self.status = found[1:] if error is None else (("", True), ("●  That didn't work: see the log", False))
                self._show()
        self.api.run_in_background(ask, done)

    def choose_champion(self, typed, told):
        """The standard one for !mastery. told(what's wrong, or "")."""
        self._choices += 1
        number = self._choices

        def done(found, error):
            if number != self._choices:
                return
            champion, wrong = found if error is None else (None, "That didn't work: see the log")
            if champion or not typed:
                self.change(champion=champion[1] if champion else "")
            told(wrong or ("" if champion or not typed else f"There's no champion called {typed}"))

        def look():
            try:
                return (self.riot.champion(typed) if typed else None), ""
            except RiotError:
                return None, "Riot doesn't answer now. Try again in a minute"
        self.api.run_in_background(look, done)

    def _show(self):
        if self.plugin.page is not None:
            self.plugin.page.league.show_status()

    # ------------------------------------------------------------ the commands
    def _command(self, work):
        """work(typed) runs on another thread and gives (which text, what's filled in)."""
        def does(rest, message, reply):
            if not self.on:
                return                          # (another game: say nothing)
            key = work.__name__[1:]
            typed = rest if key in ("rank", "champion", "mastery") and self.plugin.ours.setting(key, "others") else ""
            if typed.lstrip("@").casefold() == self.plugin.streamer.casefold():
                typed = ""
            command = self.plugin.ours.name(key)

            def ask():
                try:
                    return work(typed)
                except Nothing:
                    name, tag = split_name(self.rule("id") if not typed else typed)
                    return "none", {"player": f"{name}#{tag or self.riot.tag()}"}
                except RiotError as exc:
                    return "key" if exc.kind == "key" else "failed", {}

            def done(found, error):
                which, values = found if error is None else ("failed", {})
                if which == "key" and not self.used:
                    return                      # (League isn't set up here at all)
                reply(which, which in ("done", "last", "best"), command=command, server=self.server, **values)
            self.api.run_in_background(ask, done)
        return does

    def _who(self, typed):
        """(id, "Name#TAG") of who was typed, or of the streamer; None: nobody."""
        name, tag = split_name(typed or self.rule("id"))
        return self.riot.find(name, tag) if name else None

    def _rank(self, typed):
        who = self._who(typed)
        if who is None:
            return ("how" if self.key else "key"), {}
        rank = self.riot.rank(who[0])
        return ("done", {"player": who[1], **rank}) if rank else ("unranked", {"player": who[1]})

    def _champion(self, typed):
        live = None if typed else self.riot.live()
        if live is not None:
            return "done", {"player": self.me, "champion": live["champion"], "position": live["where"] and ", " + live["where"]}
        if not typed and not self.key and self.rule("id"):
            return "idle", {"player": self.me}
        who = self._who(typed)
        if who is None:
            return ("how" if self.key else "key"), {}
        champion = self.riot.playing(who[0])
        if champion:
            return "done", {"player": who[1], "champion": champion, "position": ""}
        last = self.riot.last(who[0])
        return ("last", {"player": who[1], "champion": last["champion"]}) if last else ("idle", {"player": who[1]})

    def _mastery(self, typed):
        """Typed: nothing, a champion, a player (with a #tag), or both."""
        champion = None
        if "#" in typed:
            words, tag = typed.split("#", 1)
            words = words.split()
            for n in range(min(4, len(words) - 1), 0, -1):      # ("Miss Fortune Mika": the longest name that's a champion)
                champion = self._exactly(" ".join(words[:n]))
                if champion:
                    words = words[n:]
                    break
            who = self.riot.find(" ".join(words), tag)
            if who is not None and champion is None:            # (the champion they play right now, if they're in a match)
                name = self.riot.playing(who[0])
                champion = self.riot.champion(name) if name else None
        else:
            if typed:
                champion = self.riot.champion(typed)
                if champion is None:
                    return "which", {"text": typed}
            who = self._who("")
            if who is None:
                return ("how" if self.key else "key"), {}
            if champion is None:                                # first who the streamer plays right now, then the standard one
                live = self.riot.live()
                name = live["champion"] if live else self.riot.playing(who[0])
                champion = self.riot.champion(name) if name else None
            if champion is None and self.rule("champion"):
                champion = self.riot.champion(self.rule("champion"))
        if champion is None:
            best = [f"{name} ({level})" for name, level in self.riot.best(who[0])]
            if not best:
                return "never", {"player": who[1], "champion": "anybody"}
            return "best", {"player": who[1], "champions": " and ".join(filter(None, (", ".join(best[:-1]), best[-1])))}
        found = self.riot.mastery(who[0], champion[0])
        if found is None:
            return "never", {"player": who[1], "champion": champion[1]}
        return "done", {"player": who[1], "champion": champion[1], "level": found["level"], "points": f"{found['points']:,}"}

    def _exactly(self, text):
        found = self.riot.champion(text)
        return found if found and squeezed(found[1]) == squeezed(text) else None

    def _kda(self, typed):
        live = self.riot.live()
        if live is not None:
            return "done", {"player": self.me, "champion": live["champion"], "kda": live["kda"], "minutes": plural(int(live["seconds"] // 60), "minute")}
        pid = self._my_id()
        last = self.riot.last(pid) if pid and not self.riot.playing(pid) else None
        if last:
            return "last", {"player": self.me, "champion": last["champion"], "kda": last["kda"]}
        return ("idle", {"player": self.me}) if self.used else ("key", {})

    def _today(self, typed):
        pid = self._my_id()
        if pid is None:
            return "key", {}
        won, lost = self.riot.today(pid, self._since())
        if not won + lost:
            return "nothing", {"player": self.me}
        return "done", {"player": self.me, "wins": plural(won, "win"), "losses": plural(lost, "loss", "losses")}

    # ------------------------------------------------------------ the {lol.…} words
    def wanted(self, text):
        """Which of them are in a text."""
        return {name.casefold() for name in WORD.findall(text)} & set(ABOUT)

    def look_up(self, words, done):
        """Ask for these, and then done(). What Riot doesn't tell stays as it was."""
        def ask():
            found = {}
            riot = self.riot
            live = riot.live() if words & MATCH else None
            if live is not None:
                found.update(champion=live["champion"], kda=live["kda"], time=plural(int(live["seconds"] // 60), "minute"), match="yes")
            elif words & MATCH:
                found.update(match="no", time=UNKNOWN["time"])
            try:
                pid = self._my_id()
                if pid is None:
                    return found
                if words & MATCH and live is None:
                    now = riot.playing(pid)                 # (on another PC)
                    last = riot.last(pid) if not now or "kda" in words else None
                    found.update(match="yes" if now else "no", **({"champion": last["champion"], "kda": last["kda"]} if last else {}))
                    if now:
                        found["champion"] = now
                if "mastery" in words and "champion" in found:
                    champion = riot.champion(found["champion"])
                    mastery = riot.mastery(pid, champion[0]) if champion else None
                    found["mastery"] = f"{mastery['points']:,}" if mastery else "0"
                if words & {"rank", "lp"}:
                    rank = riot.rank(pid) or {}
                    found.update(rank=rank.get("rank", UNKNOWN["rank"]), lp=str(rank.get("lp", 0)))
                if words & {"wins", "losses"}:
                    found["wins"], found["losses"] = map(str, riot.today(pid, self._since()))
            except (Nothing, RiotError):
                pass
            return found

        def answer(found, error):
            self._words.update(found or {})
            done()
        self.api.run_in_background(ask, answer)

    def heard_game(self, values):
        """(lolgame.py) What the game on this PC tells: champion, kda, kills, victim, …"""
        self._words.update({key: value for key, value in values.items() if key in ABOUT})

    def word(self, name):
        name = name.casefold().removeprefix("lol.")
        return self.me if name == "player" else self._words.get(name, UNKNOWN.get(name, ""))
