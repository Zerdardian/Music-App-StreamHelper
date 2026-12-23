"""The songs of each stream: which song played when, who requested it, and in which game. Kept in a file of this plugin (streams.json),
the last MOST streams. Songs › On stream shows them (streamlogpage.py); the credits in OBS use the stream of now (credits.py).

A stream: {"id", "began" (time.time() of its first song), "live" (when it went live, or None: not yet), "ended" (or None: it's on), "songs"}.
A song: {"t" (when it started), "path", "title", "artist", "by" (who requested it, or ""), "how" ("command", "points", "bits", "soon",
"break" or ""), "game", "heard" (seconds, once the next one started), "skipped"}.
"""

import json
import os
import time
import uuid
from datetime import datetime

MOST = 100                      # streams that are kept
STALE = 3600                    # seconds: songs from before going live, longer ago than this, are another stream
SAVE = 3000                     # ms
LONGEST_POST = 1900             # characters of one post on Discord
HOW = {"points": "♥", "bits": "◆", "command": "★"}
RULES = {"on": True, "soon": True, "least": 30}


def clock(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 3600}:{seconds // 60 % 60:02}:{seconds % 60:02}"


def day_name(when):
    day, today = datetime.fromtimestamp(when), datetime.now()
    if day.date() == today.date():
        name = "Today"
    elif (today.date() - day.date()).days == 1:
        name = "Yesterday"
    else:
        name = f"{day:%a} {day.day} {day:%b}" + ("" if day.year == today.year else f" {day.year}")
    return f"{name}, {day:%H:%M}"


def named(song):
    return f"{song['title']} – {song['artist']}" if song.get("artist") else song["title"]


class StreamLog:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self._path = os.path.join(self.api.data_dir, "streams.json")
        self.streams = []               # the newest first
        self._saving = False
        self.changed = lambda: None     # (the page, when it's there)
        try:
            with open(self._path, encoding="utf-8") as f:
                self.streams = [s for s in json.load(f) if isinstance(s.get("songs"), list) and isinstance(s.get("began"), (int, float))]
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError, TypeError) as exc:
            self.api.log(f"can't read the songs of streams: {exc!r}")
        self.api.on("song_started", self._started)
        self.api.on("song_skipped", self._skipped)

    # ------------------------------------------------------------ the rules
    def rule(self, name):
        return {**RULES, **self.plugin.settings.get("song_log", {})}[name]

    def change_rule(self, name, value):
        self.plugin.settings["song_log"] = {**RULES, **self.plugin.settings.get("song_log", {}), name: value}
        self.plugin.save()
        self.changed()

    # ------------------------------------------------------------ what happens
    @property
    def current(self):
        """The stream that's on, or None."""
        return self.streams[0] if self.streams and self.streams[0]["ended"] is None else None

    def _context(self):
        if self.api.starting_soon is not None:
            return "soon"
        return "break" if getattr(self.api, "on_break", None) is not None else ""

    def _keeps(self):
        return self.rule("on") and (self.plugin.live or self.rule("soon") and self._context())

    def _started(self, song):
        now, stream = time.time(), self.current
        if not self._keeps():
            if stream is not None and stream["live"] is None:       # (Starting soon without going live)
                self._end(stream, now)
            return
        if stream is not None and stream["live"] is None and stream["songs"] and now - stream["songs"][-1]["t"] > STALE:
            self._end(stream, now)
            stream = None
        if stream is None:
            stream = self._new(now)
        self._heard(stream, now)
        twitch = self.plugin.twitch
        entry = {"t": now, "path": song["path"], "title": song["title"], "artist": song.get("artist") or "", "by": "",
                 "how": self._context(), "game": twitch is not None and twitch.stream.get("game") or "", "heard": None, "skipped": False}
        stream["songs"].append(entry)
        self.api.after(300, lambda: self._who(entry))      # (the plugin Twitch hears it too, maybe after this one)
        self._save_soon()

    def _who(self, entry):
        request = self.api.shared("twitch", "request")
        if request and request.get("path") == entry["path"]:
            entry.update(by=request["user"], how=request.get("how") or "command")
            self._save_soon()

    def _skipped(self, song=None):
        stream = self.current
        if stream is not None and stream["songs"] and (song is None or not isinstance(song, dict) or song.get("path") == stream["songs"][-1]["path"]):
            stream["songs"][-1]["skipped"] = True
            self._save_soon()

    def _heard(self, stream, now):
        if stream["songs"] and stream["songs"][-1]["heard"] is None:
            stream["songs"][-1]["heard"] = round(now - stream["songs"][-1]["t"])

    def _new(self, now):
        stream = {"id": uuid.uuid4().hex[:10], "began": now, "live": now if self.plugin.live else None, "ended": None, "songs": []}
        self.streams.insert(0, stream)
        del self.streams[MOST:]
        return stream

    def _end(self, stream, now):
        self._heard(stream, now)
        stream["ended"] = now
        self._save_soon()

    def live_changed(self, live, new):
        """From the plugin: the stream started (new: not again after a short break in the connection) or ended."""
        now, stream = time.time(), self.current
        if live:
            if stream is not None and stream["live"] is None:
                if stream["songs"] and now - stream["songs"][-1]["t"] > STALE:
                    self._end(stream, now)
                    stream = None
                else:
                    stream["live"] = now            # (the songs of Starting soon come before it)
            elif stream is not None and new:
                self._end(stream, now)
                stream = None
            if stream is None and self.rule("on"):
                stream = self._new(now)
                song = self.api.current_song()
                if song is not None and song["playing"]:            # (it plays already: it's the first one)
                    self._started(song)
        elif stream is not None:
            self._end(stream, now)
        self._save_soon()

    # ------------------------------------------------------------ saving
    def _save_soon(self):
        self.changed()
        if not self._saving:
            self._saving = True
            self.api.after(SAVE, self.save)

    def save(self):
        self._saving = False
        try:
            with open(self._path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(self.streams, f, ensure_ascii=False)
            os.replace(self._path + ".tmp", self._path)
        except OSError as exc:
            self.api.log(f"can't save the songs of streams: {exc!r}")

    def forget(self, sid):
        self.streams = [s for s in self.streams if s["id"] != sid]
        self._save_soon()

    # ------------------------------------------------------------ reading
    def find(self, sid):
        return next((s for s in self.streams if s["id"] == sid), None)

    def songs(self, stream, all_of_them=False):
        """Those that count: not those that played less than the least (unless it's the one that plays now)."""
        least = self.rule("least")
        return [s for n, s in enumerate(stream["songs"]) if all_of_them or s["heard"] is None or s["heard"] >= least]

    def at(self, stream, song):
        """When in the stream: seconds since it went live (negative: before)."""
        return song["t"] - (stream["live"] if stream["live"] is not None else stream["began"])

    def length(self, stream):
        end = stream["ended"] or time.time()
        return end - (stream["live"] or stream["began"])

    def games(self, stream):
        return list(dict.fromkeys(s["game"] for s in stream["songs"] if s["game"]))

    def chapters(self, stream):
        """For the description of a VOD: "0:00:00 Title – Artist", one line each. The last song from before going live starts it."""
        songs, lines = self.songs(stream), []
        before = [s for s in songs if self.at(stream, s) < 0]
        after = [s for s in songs if self.at(stream, s) >= 0]
        if before and (not after or self.at(stream, after[0]) >= 1):
            lines.append(f"0:00:00 {named(before[-1])}")
        lines += [f"{clock(self.at(stream, s))} {named(s)}" for s in after]
        return "\n".join(lines)

    def as_list(self, stream):
        return "\n".join(named(s) + (f" (for {s['by']})" if s["by"] else "") for s in self.songs(stream))

    def as_csv(self, stream):
        import csv
        import io
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["at", "title", "artist", "requested by", "game", "skipped"])
        for s in self.songs(stream, True):
            at = self.at(stream, s)
            writer.writerow([clock(at) if at >= 0 else "before", s["title"], s["artist"], s["by"], s["game"], "yes" if s["skipped"] else ""])
        return out.getvalue()

    def posts(self, stream):
        """The text for Discord, in pieces that fit."""
        lines = [f"Music of the stream ({day_name(stream['began'])}):"] + [f"♪ {line}" for line in self.as_list(stream).split("\n") if line]
        posts, now = [], ""
        for line in lines:
            if len(now) + len(line) + 1 > LONGEST_POST:
                posts.append(now)
                now = ""
            now += ("\n" if now else "") + line
        return [*posts, now] if now else posts
