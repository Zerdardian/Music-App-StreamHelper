"""What Riot tells about players of League of Legends, with the user's own key; and what the game on this PC tells about the match that's
on, without one. Nothing here is for the app's thread: it waits for answers.

Riot allows 100 questions in 2 minutes with a personal key (and 20 a second), so answers are kept for a minute, and those about matches
that are over for good. Who a player is and matches that are over are also kept after the player closes (kept() and keep(), in
riot_kept.json, see league.py), so starting the player again doesn't ask Riot all of that again. We stay under that ourselves (BUDGET), and after Riot says "too many" we wait as long as it asks.
"""

import collections
import json
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

# a server: (its name, the part of the world, the same for matches, the tag that most players there have)
SERVERS = {"euw1": ("Europe West", "europe", "europe", "EUW"), "eun1": ("Europe Nordic & East", "europe", "europe", "EUNE"),
           "na1": ("North America", "americas", "americas", "NA1"), "kr": ("Korea", "asia", "asia", "KR1"),
           "jp1": ("Japan", "asia", "asia", "JP1"), "br1": ("Brazil", "americas", "americas", "BR1"),
           "la1": ("Latin America North", "americas", "americas", "LAN"), "la2": ("Latin America South", "americas", "americas", "LAS"),
           "oc1": ("Oceania", "americas", "sea", "OCE"), "tr1": ("Türkiye", "europe", "europe", "TR1"),
           "ru": ("Russia", "europe", "europe", "RU1"), "me1": ("Middle East", "europe", "europe", "ME1"),
           "sg2": ("Southeast Asia", "asia", "sea", "SG2"), "tw2": ("Taiwan", "asia", "sea", "TW2"), "vn2": ("Vietnam", "asia", "sea", "VN2")}
GAME = "https://127.0.0.1:2999/liveclientdata/allgamedata"
CHAMPIONS = "https://ddragon.leagueoflegends.com"
FRESH, LIVE_FRESH, FOUND_FRESH = 60, 5, 24 * 3600        # seconds that an answer is kept
MOST_MATCHES = 30               # of today
NEW_MATCHES = 4                 # matches of today looked up at a time for OBS (the next ones a minute later), see today()
BUDGET = (80, 120), (12, 1)     # at most so many questions in so many seconds: under Riot's 100 and 20, with room for chat commands
BUSY_WAIT = 30                  # seconds after "too many", when Riot doesn't say how long
MOST_KEPT = 2000
LASTING = ("player", "match")   # what's kept after the player closes (it doesn't change)
TIMEOUT = 8
WHERE = {"TOP": "top", "JUNGLE": "jungle", "MIDDLE": "mid", "BOTTOM": "bot", "UTILITY": "support"}
SOLO, FLEX = "RANKED_SOLO_5x5", "RANKED_FLEX_SR"
QUEUES = {420: "solo", 440: "flex"}       # the numbers of those queues in a match
NO_DIVISION = ("MASTER", "GRANDMASTER", "CHALLENGER")
ARENA = "CHERRY"                # (Riot doesn't want wins and losses of that shown)


class RiotError(Exception):
    """kind: "key" (Riot doesn't accept it), "busy" (too many questions) or "offline"."""

    def __init__(self, kind, wait=0):
        super().__init__(kind)
        self.kind, self.wait = kind, wait


class Nothing(Exception):
    """There's no such player, match, …"""


def get(url, key=""):
    """The answer (JSON). Raises Nothing or RiotError."""
    headers = {"User-Agent": "MusicPlayer-StreamHelper", **({"X-Riot-Token": key} if key else {})}
    # (The game made its own certificate, which nobody knows; and that never leaves this PC.)
    context = ssl._create_unverified_context() if url == GAME else None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=3 if url == GAME else TIMEOUT, context=context) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as exc:
        exc.close()
        if exc.code == 404 or exc.code == 400 and url != GAME:      # (400: a name that can't be)
            raise Nothing from None
        wait = 0
        if exc.code == 429:
            try:
                wait = int(exc.headers.get("Retry-After") or 0)
            except ValueError:
                pass
        raise RiotError("key" if exc.code in (401, 403) else "busy" if exc.code == 429 else "offline", wait) from None
    except (OSError, ValueError):
        raise RiotError("offline") from None


def squeezed(text):
    """A name as people type it: "Kai'Sa" and "kaisa" are the same."""
    return "".join(c for c in text.casefold() if c.isalnum())


class Riot:
    def __init__(self):
        self.key, self.server = "", "euw1"
        self._kept = {}                 # what -> (when, how long, the answer)
        self._lock = threading.RLock()  # (one question at a time: the second one often has its answer by then)
        self._wait_until = 0.0
        self._asked = collections.deque()       # when each question of the last 2 minutes was asked

    def change(self, key, server):
        if (key, server) != (self.key, self.server):
            self.key, self.server, self._kept, self._wait_until = key, server, {}, 0.0

    def kept(self):
        """What lasts, to keep after closing: [[what, time.time() it was asked, how long, the answer]]."""
        now, wall = time.monotonic(), time.time()
        with self._lock:
            return [[list(what), wall - (now - at), seconds, answer] for what, (at, seconds, answer) in self._kept.items()
                    if what[0] in LASTING and answer is not Nothing and now - at < seconds]

    def keep(self, items):
        """What kept() gave, the last time (for the same server: see league.py)."""
        now, wall = time.monotonic(), time.time()
        with self._lock:
            for what, asked, seconds, answer in items or ():
                if isinstance(what, list) and what and what[0] in LASTING and 0 <= wall - asked < seconds:
                    if what[0] == "player" and isinstance(answer, list):
                        answer = tuple(answer)
                    self._kept.setdefault(tuple(what), (now - (wall - asked), seconds, answer))

    def _ask(self, what, seconds, work):
        """The answer that's kept, or that of work(). That there's nothing is kept as well."""
        with self._lock:
            kept = self._kept.get(what)
            if kept is None or time.monotonic() - kept[0] >= kept[1]:
                try:
                    answer = work()
                except Nothing:
                    answer = Nothing
                if len(self._kept) > MOST_KEPT:
                    self._kept.clear()
                kept = self._kept[what] = (time.monotonic(), seconds, answer)
        if kept[2] is Nothing:
            raise Nothing
        return kept[2]

    def _riot(self, path, where=""):
        if not self.key:
            raise RiotError("key")
        now = time.monotonic()
        if now < self._wait_until:
            raise RiotError("busy")
        asked = self._asked
        (most, seconds), (fast, second) = BUDGET
        while asked and now - asked[0] > seconds:
            asked.popleft()
        if len(asked) >= most:
            raise RiotError("busy")             # (not asked: Riot would say no, and then wait longer)
        while len(asked) >= fast and now - asked[-fast] < second:      # (many at once, such as !today: a moment later)
            time.sleep(second - (now - asked[-fast]) + 0.01)
            now = time.monotonic()
        asked.append(now)
        try:
            return get(f"https://{where or self.server}.api.riotgames.com{path}", self.key)
        except RiotError as exc:
            if exc.kind == "busy":
                self._wait_until = time.monotonic() + max(exc.wait, BUSY_WAIT)
            raise

    # ------------------------------------------------------------ champions
    def _champions(self):
        """{number: (name, the name it has inside the game)}"""
        def ask():
            newest = get(CHAMPIONS + "/api/versions.json")[0]
            return {int(one["key"]): (one["name"], one["id"]) for one in get(f"{CHAMPIONS}/cdn/{newest}/data/en_US/champion.json")["data"].values()}
        return self._ask("champions", FOUND_FRESH, ask)

    def name_of(self, number):
        try:
            return self._champions()[number][0]
        except (KeyError, Nothing, RiotError):
            return "a new champion"

    def key_of(self, text):
        """The name of a champion in the links of Data Dragon ("Kai'Sa" -> "Kaisa"), or ""."""
        try:
            found = self.champion(text)
            return self._champions()[found[0]][1] if found else ""
        except (Nothing, RiotError):
            return ""

    def champion(self, text):
        """(number, name) of the champion they typed, or None. The start of a name is enough if it's the only one."""
        typed = squeezed(text)
        if not typed:
            return None
        them = {number: names for number, names in self._champions().items()}
        exact = [n for n, names in them.items() if typed in map(squeezed, names)]
        found = exact or [n for n, names in them.items() if len(typed) >= 3 and squeezed(names[0]).startswith(typed)]
        return (found[0], them[found[0]][0]) if len(found) == 1 else None

    # ------------------------------------------------------------ players
    def tag(self):
        return SERVERS[self.server][3]

    def find(self, name, tag=""):
        """(the player's id, "Name#TAG"). Without a tag: the one that most players on this server have."""
        name, tag = " ".join(name.split())[:32], ("".join(tag.split()) or self.tag())[:10]
        if len(name) < 2:
            raise Nothing

        def ask():
            one = self._riot(f"/riot/account/v1/accounts/by-riot-id/{urllib.parse.quote(name, safe='')}/{urllib.parse.quote(tag, safe='')}",
                             SERVERS[self.server][1])
            return one["puuid"], f"{one.get('gameName') or name}#{one.get('tagLine') or tag}"
        return self._ask(("player", name.casefold(), tag.casefold()), FOUND_FRESH, ask)

    def _summoner(self, pid):
        """Raises Nothing for a player of another server."""
        return self._ask(("level", pid), FRESH, lambda: self._riot(f"/lol/summoner/v4/summoners/by-puuid/{pid}"))

    def level(self, pid):
        return self._summoner(pid)["summonerLevel"]

    def icon(self, pid):
        """The number of their profile icon, or None."""
        try:
            number = self._summoner(pid).get("profileIconId")
        except Nothing:
            return None
        return number if isinstance(number, int) else None

    def rank(self, pid):
        """{"rank", "lp", "wins", "losses"}, or None. That of Solo/Duo; of Flex if there's no other."""
        them = {one["queueType"]: one for one in self._ask(("rank", pid), FRESH, lambda: self._riot(f"/lol/league/v4/entries/by-puuid/{pid}"))}
        one = them.get(SOLO) or them.get(FLEX)
        if one is None:
            self.level(pid)
            return None
        rank = one["tier"].capitalize() + ("" if one["tier"] in NO_DIVISION else f" {one['rank']}") + ("" if SOLO in them else " in Flex")
        return {"rank": rank, "lp": one["leaguePoints"], "wins": one["wins"], "losses": one["losses"]}

    def ranks(self, pid):
        """{"solo": {"rank", "tier", "lp", "wins", "losses"} or None, "flex": the same}."""
        them = {one["queueType"]: one for one in self._ask(("rank", pid), FRESH, lambda: self._riot(f"/lol/league/v4/entries/by-puuid/{pid}"))}
        found = {}
        for queue, kind in (("solo", SOLO), ("flex", FLEX)):
            one = them.get(kind)
            found[queue] = None if one is None else {
                "rank": one["tier"].capitalize() + ("" if one["tier"] in NO_DIVISION else f" {one['rank']}"), "tier": one["tier"].casefold(),
                "lp": one["leaguePoints"], "wins": one["wins"], "losses": one["losses"]}
        return found

    def queue_now(self, pid):
        """"solo" or "flex" if they're in such a match now, else None."""
        try:
            match = self._active(pid)
        except Nothing:
            return None
        return QUEUES.get(match.get("gameQueueConfigId"))

    def last_queue(self, pid):
        """"solo" or "flex": the queue of their last ranked match, or None."""
        for mid in self._matches(pid, "type=ranked&count=1"):
            one = self._match(mid, pid)
            if one is not None:
                return QUEUES.get(one.get("queue"))
        return None

    def _active(self, pid):
        return self._ask(("playing", pid), FRESH, lambda: self._riot(f"/lol/spectator/v5/active-games/by-summoner/{pid}"))

    def playing(self, pid):
        """The name of the champion in the match they're in, or None."""
        try:
            match = self._active(pid)
        except Nothing:
            return None
        one = next((one for one in match["participants"] if one.get("puuid") == pid), None)
        return self.name_of(one["championId"]) if one else None

    def mastery(self, pid, champion):
        """{"level", "points"} with that champion (its number), or None."""
        try:
            one = self._ask(("mastery", pid, champion), FRESH, lambda: self._riot(
                f"/lol/champion-mastery/v4/champion-masteries/by-puuid/{pid}/by-champion/{champion}"))
        except Nothing:
            return None
        return {"level": one["championLevel"], "points": one["championPoints"]}

    def best(self, pid):
        """[(champion, level)], the best three."""
        them = self._ask(("best", pid), FRESH, lambda: self._riot(f"/lol/champion-mastery/v4/champion-masteries/by-puuid/{pid}/top?count=3"))
        return [(self.name_of(one["championId"]), one["championLevel"]) for one in them]

    # ------------------------------------------------------------ matches that are over
    def _match(self, mid, pid):
        """What they did in it: {"champion", "kda", "won" (None: it doesn't count)}, or None."""
        def ask():
            info = self._riot(f"/lol/match/v5/matches/{mid}", SERVERS[self.server][2])["info"]
            one = next((one for one in info["participants"] if one["puuid"] == pid), None)
            if one is None:
                return None
            counts = info.get("gameMode") != ARENA and not one.get("gameEndedInEarlySurrender")
            return {"champion": one["championId"], "kda": f"{one['kills']} / {one['deaths']} / {one['assists']}", "won": one["win"] if counts else None,
                    "queue": info.get("queueId")}
        return self._ask(("match", mid, pid), FOUND_FRESH, ask)

    def _matches(self, pid, how):
        return self._ask(("matches", pid, how), FRESH, lambda: self._riot(f"/lol/match/v5/matches/by-puuid/{pid}/ids?{how}", SERVERS[self.server][2]))

    def last(self, pid):
        """{"champion" (its name), "kda"} of their last match, or None."""
        for mid in self._matches(pid, "count=1"):
            one = self._match(mid, pid)
            if one is not None:
                return {**one, "champion": self.name_of(one["champion"])}
        return None

    def today(self, pid, since, new=None):
        """(won, lost) in the matches that started after that (time.time()). new: look up at most so many matches that aren't known
        yet (the next ones the next time), so that the first time after starting doesn't use up what Riot allows."""
        them = []
        for mid in self._matches(pid, f"startTime={int(since)}&count={MOST_MATCHES}"):
            if ("match", mid, pid) not in self._kept:
                if new is not None and new <= 0:
                    continue
                new = None if new is None else new - 1
            try:
                them.append(self._match(mid, pid))
            except RiotError:
                if new is None:
                    raise
                break                       # (busy: what's known so far, the rest later)
        won = [one["won"] for one in them if one is not None and one["won"] is not None]
        return won.count(True), won.count(False)

    # ------------------------------------------------------------ the game on this PC
    def live(self):
        """The match that's on here: {"champion", "where", "kda", "seconds"}, or None."""
        def ask():
            try:
                return self._read_live(get(GAME))
            except (Nothing, RiotError, KeyError, TypeError, AttributeError, ValueError):       # (no match, or it's still loading, or watching one)
                return None
        return self._ask("live", LIVE_FRESH, ask)

    def _read_live(self, data):
        me, mode = data["activePlayer"], data["gameData"]
        names = {me.get("riotId"), me.get("summonerName")} - {None, ""}
        one = next((p for p in data["allPlayers"] if {p.get("riotId"), p.get("summonerName")} & names), None)
        if one is None or mode.get("gameMode") == "TFT":
            return None
        champion, scores = one["championName"], one["scores"]
        try:                            # (its name is in the language of the game)
            inside = one.get("rawChampionName", "").rpartition("_")[2].casefold()
            champion = next((name for name, own in self._champions().values() if own.casefold() == inside), champion)
        except (RiotError, Nothing):
            pass
        return {"champion": champion, "where": WHERE.get(one.get("position"), ""), "seconds": float(mode["gameTime"]),
                "kda": f"{scores['kills']} / {scores['deaths']} / {scores['assists']}"}
