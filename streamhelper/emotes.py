"""Emotes in chat: Twitch's own, and those of 7TV, BetterTTV and FrankerFaceZ if the user wants them. Those websites only get the number
of the channel. What they gave is kept in emotes.json, so it stays when one can't be reached.

A message comes from the Twitch plugin in pieces (see _read() in its chat.py); parts() makes of them what's shown: texts and pictures.
"""

import json
import os
import time
import urllib.error
import urllib.request

SITES = {"7tv": "7TV", "bttv": "BetterTTV", "ffz": "FrankerFaceZ"}      # the first one that has an emote wins
EVERY, AGAIN = 300, 60          # seconds between looking, also after it didn't work
BIGGEST = 20_000_000            # bytes of an answer
OVER = {"cvMask", "cvHazmat", "SoSnowy", "IceCold", "SantaHat", "TopHat", "ReinDeer", "CandyCane"}      # (of BetterTTV: put over the one before)
TWITCH = "https://static-cdn.jtvnw.net/emoticons/v2/{}/{}/dark/{}"
SIZES = {"small": ("Small", .75), "normal": ("Normal", 1), "large": ("Large", 1.4), "huge": ("Very large", 1.9)}


def ask(link):
    """What's there, or None if they don't know it (404)."""
    try:
        with urllib.request.urlopen(urllib.request.Request(link, headers={"User-Agent": "music-player"}), timeout=15) as answer:
            data = answer.read(BIGGEST + 1)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    if len(data) > BIGGEST:
        raise ValueError("too big")
    return json.loads(data)


# Each gives {name: {"id", "moves", "over", and for ffz "links"}}.
def _7tv(emotes):
    found = {}
    for one in emotes or ():
        data = one.get("data") or {}
        found[str(one["name"])] = {"id": str(one["id"]), "moves": bool(data.get("animated")), "over": bool((one.get("flags") or 0) & 1)}
    return found


def _bttv(emotes):
    return {str(one["code"]): {"id": str(one["id"]), "moves": bool(one.get("animated")), "over": one["code"] in OVER}
            for one in emotes or () if not one.get("modifier")}


def _ffz(sets):
    found = {}
    for one in (emote for group in sets for emote in group.get("emoticons") or ()):
        if one.get("modifier") or one.get("hidden"):
            continue
        still, moving = one.get("urls") or {}, one.get("animated") or {}
        found[str(one["name"])] = {"id": str(one["id"]), "moves": bool(moving), "over": False, "links": {
            kind: [links.get("1") or "", links.get("4") or links.get("2") or links.get("1") or ""] for kind, links in (("still", still), ("moving", moving)) if links}}
    return found


def look_up(site, channel):
    """(those of the channel, those for everybody)"""
    if site == "7tv":
        mine, everybody = ask(f"https://7tv.io/v3/users/twitch/{channel}"), ask("https://7tv.io/v3/emote-sets/global")
        return _7tv(((mine or {}).get("emote_set") or {}).get("emotes")), _7tv((everybody or {}).get("emotes"))
    if site == "bttv":
        mine, everybody = ask(f"https://api.betterttv.net/3/cached/users/twitch/{channel}") or {}, ask("https://api.betterttv.net/3/cached/emotes/global")
        return _bttv([*(mine.get("sharedEmotes") or ()), *(mine.get("channelEmotes") or ())]), _bttv(everybody)
    mine, everybody = ask(f"https://api.frankerfacez.com/v1/room/id/{channel}") or {}, ask("https://api.frankerfacez.com/v1/set/global") or {}
    sets = everybody.get("sets") or {}
    return _ffz((mine.get("sets") or {}).values()), _ffz([sets[str(n)] for n in everybody.get("default_sets") or () if str(n) in sets])


def picture(site, one, large, moves):
    """The link to its picture. large: for OBS."""
    if site == "twitch":
        return TWITCH.format(one["id"], "default" if moves else "static", "3.0" if large else "1.0")
    if site == "7tv":
        return f"https://cdn.7tv.app/emote/{one['id']}/{3 if large else 1}x{'' if moves or not one['moves'] else '_static'}.webp"
    if site == "bttv":
        return f"https://cdn.betterttv.net/emote/{one['id']}/{'' if moves or not one['moves'] else 'static/'}{3 if large else 1}x.webp"
    links = one["links"]
    return ((links.get("moving") if moves else None) or links.get("still") or links["moving"])[large]


class Emotes:
    def __init__(self, plugin, log):
        """log: the chat (chatlog.py), which has the settings."""
        self.plugin, self.api, self.log = plugin, plugin.api, log
        self._file = os.path.join(self.api.data_dir, "emotes.json")
        self.sites = {}                 # site -> {"channel" (its number), "at", "mine", "all"}
        self.problems = {}              # site -> why it couldn't be reached
        self._asking, self._tried = set(), {}
        self._all = None                # name -> (site, emote), of those that are on
        try:
            with open(self._file, encoding="utf-8") as f:
                kept = json.load(f)
            self.sites = {site: kept[site] for site in SITES if isinstance(kept.get(site), dict)}
        except (OSError, ValueError, AttributeError):
            pass

    def on(self, site):
        return self.log.rule(site)

    def changed(self):
        """One was turned on or off."""
        self._all = None
        self.look_again()

    # ------------------------------------------------------------ the websites
    def look_again(self, now=False):
        """(Every second.) now: the user asked for it."""
        channel = getattr(self.plugin.twitch, "channel_id", "")
        for site in SITES if channel else ():
            if not self.on(site) or site in self._asking:
                continue
            kept, tried = self.sites.get(site, {}), self._tried.get(site, -1e9)
            fresh = kept.get("channel") == channel and time.time() - kept.get("at", 0) < EVERY
            if now or not fresh and time.monotonic() - tried >= AGAIN:
                self._ask(site, channel)

    def _ask(self, site, channel):
        self._asking.add(site)
        self._tried[site] = time.monotonic()

        def done(found, error):
            self._asking.discard(site)
            if error is not None:
                self.problems[site] = "it can't be reached now"
                self.api.log(f"no emotes from {SITES[site]}: {error!r}")
            else:
                self.problems.pop(site, None)
                kept, self.sites[site] = self.sites.get(site) or {}, {"channel": channel, "at": time.time(), "mine": found[0], "all": found[1]}
                self._keep()
                if (kept.get("mine"), kept.get("all")) != found:
                    self._all = None
                    self.log.refresh()
            self.log.show_page()
        self.api.run_in_background(lambda: look_up(site, channel), done)

    def _keep(self):
        try:
            os.makedirs(self.api.data_dir, exist_ok=True)
            with open(self._file + ".new", "w", encoding="utf-8") as f:
                json.dump(self.sites, f, ensure_ascii=False)
            os.replace(self._file + ".new", self._file)
        except OSError as exc:
            self.api.log(f"can't keep the emotes: {exc!r}")

    def about(self, site):
        """What the page says about it."""
        if not self.on(site):
            return "Off"
        kept, problem = self.sites.get(site), self.problems.get(site, "")
        if site in self._asking and kept is None:
            return "Looking…"
        if kept is None:
            return f"Not yet: {problem}" if problem else "Not yet: Twitch has to be connected first"
        minutes = int((time.time() - kept["at"]) // 60)
        when = "just now" if minutes < 1 else f"{minutes} minute{'s' * (minutes != 1)} ago" if minutes < 120 else "a while ago"
        text = f"{len(kept['mine'])} of your channel and {len(kept['all'])} for everybody"
        return text + (f" · {problem}, so these stay" if problem else f" · looked {when}")

    # ------------------------------------------------------------ in a message
    @property
    def all(self):
        if self._all is None:
            self._all, on = {}, [site for site in SITES if self.on(site) and site in self.sites]
            for which in ("all", "mine"):               # (the ones of the channel win)
                for site in reversed(on):
                    for name, one in self.sites[site][which].items():
                        self._all[name] = site, one
        return self._all

    def parts(self, pieces, large=False, moves=None, pictures=None):
        """([{"t": a text} or {"e": a link to a picture, "n": its name, "o": is it put over the one before?, "m": does it move?}], are they only emotes?)
        moves and pictures: None as the user chose for the chat."""
        found, text, all_, log = [], [], self.all, self.log
        moves = log.rule("move") if moves is None else moves
        pictures, never = log.rule("pictures") if pictures is None else pictures, {name for name in log.rule("never")}

        def put(site, one, name):
            if not pictures or name in never:
                text.append(name)
                return
            if text:
                found.append({"t": "".join(text)})
                text.clear()
            try:
                link = picture(site, one, large, moves)
            except (KeyError, IndexError, TypeError):
                link = ""
            if not link.startswith("https://"):
                text.append(name)
                return
            found.append({"e": link, "n": name, "o": bool(one.get("over")), "m": bool(one["moves"] and moves)})
        for piece in pieces:
            if piece["type"] == "emote" and str(piece.get("id", "")).replace("_", "").isalnum():
                put("twitch", {"id": piece["id"], "moves": piece.get("moves", False)}, piece["text"])
            elif piece["type"] == "text" and all_:
                for n, word in enumerate(piece["text"].split(" ")):
                    if n:
                        text.append(" ")
                    if word in all_:
                        put(*all_[word], word)
                    else:
                        text.append(word)
            else:
                text.append(piece["text"])
        if text:
            found.append({"t": "".join(text)})
        return found, any("e" in part for part in found) and all("e" in part or not part["t"].strip() for part in found)
