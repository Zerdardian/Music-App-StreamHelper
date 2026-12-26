"""League of Legends while it's played on this PC: the game itself tells what happens (riot.GAME, the Live Client Data; no key needed).
From that: alerts of League (alerts.py, kinds "lol_…"), a prediction that starts and ends by itself, the music during a game, and the
source of OBS overlay for League (/league, its looks are in league.html there). The settings are in "league" (see league.py): "predict",
"question", "answers", "open", "remake", "music_game", "music_loading", "music_after", "music_lost", and "obs_…" for the source.

A game "starts" when the game answers with GameStart among its events, and "ends" with GameEnd (Victory or Defeat) or when it stops
answering. Nothing comes from the League client before the game (champion select): Riot doesn't support that.
"""

import time

from . import riot
from .league import split_name as league_name

EVERY = 2000                    # ms between two looks while it's wanted
IDLE = 10000                    # ms between two looks while no game is on
CALM = 10                       # seconds between two alerts of League (these always come: BIG)
BIG = ("lol_penta", "lol_win", "lol_lose", "lol_start", "lol_end")
REMAKE = 300                    # seconds: a game that ends sooner can be a remake
REFRESH = 30 * 60               # seconds: the rank and today's wins in the source are asked again this often (and after each game)
RETRY = 3 * 60                  # seconds: after Riot didn't answer
AFTER_GAME = (90, 300)          # seconds after a game: then Riot knows its result and the new LP
MUSIC = {"as": "As it is", "softer_50": "Softer, to 50%", "softer_30": "Softer, to 30%", "softer_20": "Softer, to 20%", "softer_10": "Softer, to 10%",
         "pause": "Pause"}
AFTER = {"back": "Back as it was", "as": "As it is"}
LOST = {"": "Nothing"}          # (and "list:<id>" for a playlist of the player)
OPEN = {60: "1 minute", 120: "2 minutes", 180: "3 minutes", 300: "5 minutes", 600: "10 minutes"}
OBJECTIVES = {"DragonKill": "a dragon", "BaronKill": "Baron", "HeraldKill": "the Herald", "HordeKill": "the Voidgrubs"}
MULTI = {2: "a double kill", 3: "a triple kill", 4: "a quadra kill", 5: "a pentakill"}


class LolGame:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self.state = "off"              # "off" (no game here), "loading" or "game"
        self.data = None                # what the game told the last time
        self.me = set()                 # the streamer's names in this game
        self.team = ""                  # "ORDER" or "CHAOS"
        self.result = ""                # "Win" or "Lose", once it's over
        self._seen = -1                 # the last event that was handled
        self._calm = 0.0                # time.monotonic() of the last alert of League
        self._asking = self._running = False
        self._music = None              # what was done with the music: None, "softer", "pause" or "list"
        self._place = None              # where the music was before a playlist
        self._predicted = ""            # the id of the prediction that was started for this game
        self._started_at = 0.0
        self._rank = {}                 # for the source: {"ranks": {"solo", "flex"}, "queue", "wins", "losses", "icon", "name", "main_key"}
        self._rank_at = -1e9            # time.time() it was asked
        self._rank_of = None            # (the Riot ID, since when "today" is) it was asked for
        self._rank_busy = False
        self._first_lp = {}             # queue -> LP at the first look of the stream: so many were won today
        kept = plugin.settings.get("lol_kept")
        if isinstance(kept, dict) and isinstance(kept.get("rank"), dict):        # (as it was when the player closed: not asked again)
            self._rank, self._rank_at = kept["rank"], float(kept.get("at") or 0)
            self._rank_of = tuple(kept.get("of") or ()) or None
            self._first_lp = dict(kept.get("first_lp") or {})

    # ------------------------------------------------------------ the settings
    @property
    def league(self):
        return self.plugin.league

    def rule(self, name):
        return self.league.rule(name)

    @property
    def obs(self):
        """The source of OBS overlay for League, or None."""
        source = self.api.shared("obs", "league")
        return source if hasattr(source, "set") else None

    @property
    def wanted(self):
        """Is it worth asking the game? (Only on this PC: that's cheap.)"""
        alerts = self.plugin.alert_list
        return (any(alerts.get(kind)["on"] for kind in alerts.lol_kinds()) or self.rule("predict") or self.rule("music_game") != "as"
                or self.rule("music_loading") != "as" or bool(self.rule("music_lost")) or self.obs is not None and self.obs.watched)

    # ------------------------------------------------------------ every so often
    def look(self):
        """(Each second.) Start asking, if that's wanted."""
        if not self._running and self.wanted:
            self._running = True
            self._ask()
        self._to_obs()

    def _ask(self):
        if not self.wanted:
            self._running = False
            if self.state != "off":
                self._over(stopped=True)
            return
        if self._asking:
            return
        self._asking = True

        def read():
            try:
                return riot.get(riot.GAME)
            except (riot.Nothing, riot.RiotError):
                return None
        self.api.run_in_background(read, lambda data, error: self._told(None if error else data))

    def _told(self, data):
        self._asking = False
        try:
            self._heard(data)
        finally:
            self.api.after(EVERY if self.state != "off" or data else IDLE, self._ask)

    def _heard(self, data):
        if not isinstance(data, dict) or "events" not in data or data.get("gameData", {}).get("gameMode") == "TFT":
            if self.state != "off":
                self._over(stopped=True)
            return
        self.data = data
        events = data["events"].get("Events") or []
        if self.state == "off":
            self._new_game(data, events)
        started = any(one.get("EventName") == "GameStart" for one in events)
        if self.state == "loading" and started:
            self._begin(fresh=True)
        for one in events:
            if one.get("EventID", -1) > self._seen:
                self._seen = one["EventID"]
                self._event(one)
        self._fill_words()

    def _new_game(self, data, events):
        player = data.get("activePlayer") or {}
        self.me = {name.casefold() for name in (player.get("riotId"), player.get("riotIdGameName"), player.get("summonerName")) if name}
        mine = next((p for p in data.get("allPlayers") or () if {n.casefold() for n in (p.get("riotId"), p.get("riotIdGameName"), p.get("summonerName"))
                                                                    if n} & self.me), {})
        self.team, self.result = mine.get("team", ""), ""
        self.state = "loading"
        self._seen = max((one.get("EventID", -1) for one in events), default=-1)       # (what was before: not again)
        game_time = float(data.get("gameData", {}).get("gameTime") or 0)
        if any(one.get("EventName") == "GameStart" for one in events):
            self._begin(fresh=game_time < 60)       # (the player was started during a game: no alert, no prediction)
        else:
            self._music_to(self.rule("music_loading"))

    def _begin(self, fresh):
        self.state, self._started_at = "game", time.monotonic()
        self._music_to(self.rule("music_game"))
        if fresh:
            self._fill_words()
            self.plugin.alert_list.lol("lol_start", self._values())
            self._predict()
        self.plugin.alert_list.lol_seen()
        if fresh:
            self._ask_rank(force=True)          # (which queue: Solo/Duo or Flex)

    def _over(self, stopped=False):
        """The game ended (result known), or it stopped answering."""
        if self.state == "off":
            return
        was_game = self.state == "game"
        long = time.monotonic() - self._started_at
        self.state = "off"
        if was_game:
            self.plugin.alert_list.lol("lol_end", self._values())
            for seconds in AFTER_GAME:          # (the rank and today's wins: once Riot knows)
                self.api.after(seconds * 1000, lambda: self._ask_rank(force=True))
        self._end_prediction(remake=was_game and long < REMAKE and not self.result or self.result and long < REMAKE and self.rule("remake"))
        self._music_back(lost=self.result == "Lose")
        self.data, self.me, self._seen = None, set(), -1

    # ------------------------------------------------------------ what happened
    def _mine(self, name):
        return bool(name) and name.casefold() in self.me

    def _ours(self, name):
        """Is this player (or minion, turret) of the streamer's team?"""
        if not self.data or not name:
            return False
        return any(p.get("team") == self.team and name.casefold() in {n.casefold() for n in (p.get("riotId"), p.get("riotIdGameName"),
                                                                                                   p.get("summonerName"), p.get("championName")) if n}
                   for p in self.data.get("allPlayers") or ())

    def _event(self, one):
        name = one.get("EventName")
        if name == "GameEnd":
            self.result = one.get("Result", "")
            if self.result in ("Win", "Lose"):
                self._alert("lol_win" if self.result == "Win" else "lol_lose")
            self._over()
        elif name == "ChampionKill":
            if self._mine(one.get("KillerName")):
                self._alert("lol_kill", victim=one.get("VictimName", ""))
            elif self._mine(one.get("VictimName")):
                self._alert("lol_death", killer=one.get("KillerName", ""))
                self.plugin.event_log.add("lol", self.plugin.streamer, f"died ({one.get('KillerName', '')})", "died")
        elif name == "Multikill" and self._mine(one.get("KillerName")):
            streak = int(one.get("KillStreak") or 0)
            if streak >= 5:
                self._alert("lol_penta")
            elif streak >= 2:
                self._alert("lol_multi", streak=MULTI[streak])
        elif name == "FirstBlood" and self._ours(one.get("Recipient")):
            self._alert("lol_first")
        elif name in OBJECTIVES and self._ours(one.get("KillerName")):
            self._alert("lol_objective", objective=OBJECTIVES[name])
        elif name == "Ace" and one.get("AcingTeam") == self.team and self.team:
            self._alert("lol_ace")
        if name == "ChampionKill" and self._mine(one.get("KillerName")):
            self.plugin.event_log.add("lol", self.plugin.streamer, f"killed {one.get('VictimName', '')}", "kill")

    def _alert(self, kind, **more):
        now = time.monotonic()
        if kind not in BIG and now - self._calm < CALM or not self.plugin.alert_list.get(kind)["on"]:
            return
        if kind not in BIG:
            self._calm = now
        self._fill_words()
        values = self._values(**more)
        self.league.heard_game(values)
        self.plugin.alert_list.lol(kind, values)

    def _scores(self):
        if not self.data:
            return {}
        mine = next((p for p in self.data.get("allPlayers") or () if {n.casefold() for n in (p.get("riotId"), p.get("riotIdGameName"),
                                                                                              p.get("summonerName")) if n} & self.me), None)
        if mine is None:
            return {}
        scores = mine.get("scores") or {}
        seconds = float(self.data.get("gameData", {}).get("gameTime") or 0)
        key = mine.get("rawChampionName", "").rpartition("_")[2]        # (its name in Data Dragon; championName is in the language of the game)
        return {"champion": mine.get("championName", ""), "key": key, "kills": scores.get("kills", 0), "deaths": scores.get("deaths", 0),
                "assists": scores.get("assists", 0), "cs": scores.get("creepScore", 0), "seconds": seconds}

    def _values(self, **more):
        found = self._scores()
        values = {key: str(found.get(key, "")) for key in ("champion", "kills", "deaths", "assists")}
        values["time"] = f"{int(found.get('seconds', 0) // 60)} minutes"
        values["result"] = {"Win": "Victory", "Lose": "Defeat"}.get(self.result, "")
        return {**values, "victim": "", "killer": "", "streak": "", "objective": "", **more}

    def _fill_words(self):
        """{lol.champion} and the like, as the game tells them now."""
        found = self._scores()
        if found:
            self.league.heard_game({"champion": found["champion"], "kda": f"{found['kills']} / {found['deaths']} / {found['assists']}",
                                    "kills": str(found["kills"]), "deaths": str(found["deaths"]), "assists": str(found["assists"]),
                                    "time": f"{int(found['seconds'] // 60)} minutes", "match": "yes"})

    # ------------------------------------------------------------ a prediction
    def _predict(self):
        polls = self.plugin.polls
        if not self.rule("predict") or not self.plugin.live or polls.running("prediction") is not None:
            return
        answers = [a.strip() for a in self.rule("answers").split("·") if a.strip()][:2]

        def done(why):
            one = polls.running("prediction")
            self._predicted = one["id"] if not why and one is not None else ""
            if why:
                self.api.log(f"League: no prediction: {why}")
        polls.start("prediction", self.rule("question"), answers, self.rule("open"), done=done)

    def _end_prediction(self, remake):
        polls, wanted = self.plugin.polls, self._predicted
        self._predicted = ""
        one = polls.running("prediction")
        if not wanted or one is None or one["id"] != wanted:
            return                      # (none of ours: the user decides)
        if remake or self.result not in ("Win", "Lose"):
            polls.end("prediction", "back")
            return
        answer = one["answers"][0 if self.result == "Win" else 1]
        polls.end("prediction", "won", winner=answer["id"])

    # ------------------------------------------------------------ the music
    def _music_to(self, how):
        api = self.api
        if how.startswith("softer_"):
            self.plugin.soften("lol", int(how[7:]) / 100, 2)
            self._music = "softer"
        elif how == "pause" and self._music != "pause":
            self._music = "pause" if api.pause() else self._music
        elif how == "as" and self._music in ("softer", "pause"):
            self._music_back()

    def _music_back(self, lost=False):
        api, was = self.api, self._music
        self._music = None
        if was == "softer":
            self.plugin.soften("lol", 1, 2)
        elif was == "pause":
            api.resume()
        if lost and self.rule("music_lost").startswith("list:"):
            if api.play_list(self.rule("music_lost")[5:]):
                self._music = None

    # ------------------------------------------------------------ the source in OBS
    def _to_obs(self):
        obs = self.obs
        if obs is None:
            return
        shows = self.rule("obs_show")
        on = shows == "always" or shows == "game" and self.state == "game" or shows == "league" and (self.league.on or self.state != "off")
        if self.rule("obs_break") and (self.api.on_break is not None or self.api.starting_soon is not None):
            on = False
        if on and (self.rule("obs_rank") or self.rule("obs_today")) and obs.watched:
            self._ask_rank()
        found = self._scores() if self.state == "game" and self.rule("obs_kda") else {}
        known = self._rank if self.rule("obs_rank") else {}
        ranks, queue = known.get("ranks") or {}, known.get("queue") or "solo"
        today = self.rule("obs_today")
        both = {name: None if one is None else {**one, "today": {"wins": known.get("wins", 0), "losses": known.get("losses", 0),
                                                                  "lp": one.get("lp_won", 0)} if today else None}
                for name, one in ranks.items()}
        rank = both.get(queue) or both.get("solo") or both.get("flex") or {}        # (for the OBS overlay before 1.8.0: one rank)
        obs.set(on, self.rule("obs_look"), {
            "rank": rank.get("rank", ""), "lp": rank.get("lp", ""), "tier": rank.get("tier", ""),
            "today": rank.get("today") if rank else {"wins": known.get("wins", 0), "losses": known.get("losses", 0), "lp": 0} if today else None,
            "ranks": both if known else None, "queue": queue,
            "me": {"name": known.get("name", ""), "icon": known.get("icon")} if known.get("name") else None,
            "game": {"champion": found["champion"], "key": found["key"], "kda": f"{found['kills']} / {found['deaths']} / {found['assists']}",
                     "cs": found["cs"], "minutes": int(found["seconds"] // 60), "seconds": int(found["seconds"] % 60)} if found else None,
            "main": self.rule("champion"), "main_key": known.get("main_key", "")})

    def _ask_rank(self, force=False):
        """The rank, and the wins and losses of today, with the key: once in a while (REFRESH, also after the player was closed),
        when a game begins (force: which queue) and after a game (AFTER_GAME). Not each time the source is shown."""
        league = self.league
        if not league.key or not self.rule("id") or self._rank_busy:
            return
        of = (self.rule("id"), int(league._since()))
        if not force and of == self._rank_of and 0 <= time.time() - self._rank_at < REFRESH:
            return
        if of != self._rank_of:
            self._first_lp = {}                 # (another account, or a new stream: today begins again)
        self._rank_at, self._rank_of, self._rank_busy = time.time(), of, True
        playing, today, main = self.state != "off", self.rule("obs_today"), self.rule("champion")

        def ask():
            pid = league._my_id()
            if pid is None:
                return None
            riot_ = league.riot
            ranks = riot_.ranks(pid)
            won, lost = riot_.today(pid, league._since(), new=riot.NEW_MATCHES) if today else (0, 0)
            # The queue: of the match now (Riot says which), else of the last ranked one. (A normal match or ARAM: the last one stays.)
            queue = riot_.queue_now(pid) if playing else None
            try:
                queue = queue or riot_.last_queue(pid)
            except riot.Nothing:
                pass
            name, tag = league_name(league.rule("id"))
            return {"ranks": ranks, "queue": queue, "wins": won, "losses": lost, "icon": riot_.icon(pid),
                    "name": riot_.find(name, tag)[1], "main_key": riot_.key_of(main) if main else ""}

        def done(found, error):
            self._rank_busy = False
            if error is not None or not found:
                if error is not None:           # (Riot didn't answer: again in a few minutes, not after half an hour)
                    self._rank_at = time.time() - REFRESH + RETRY
                return
            for queue, one in found["ranks"].items():
                if one is not None:
                    first = self._first_lp.setdefault(queue, one["lp"])
                    one["lp_won"] = one["lp"] - first
            found["queue"] = found["queue"] or self._rank.get("queue") or ("solo" if found["ranks"].get("solo") or not found["ranks"].get("flex")
                                                                         else "flex")
            self._rank = found
            self.plugin.settings["lol_kept"] = {"rank": found, "at": self._rank_at, "of": list(of), "first_lp": self._first_lp}
            self.plugin.save_soon()
            league.save_kept()
            self._to_obs()
        self.api.run_in_background(ask, done)

    def close(self):
        self.league.save_kept()
        if self._music is not None:
            self._music_back()
        obs = self.obs
        if obs is not None:
            obs.set(False)
