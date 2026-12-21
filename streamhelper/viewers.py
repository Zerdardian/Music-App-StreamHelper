"""What the player keeps about viewers, for the card of a viewer in the tool Moderator (viewercard.py): in how many streams they said something, their
requests, Bits and gifts, timeouts and warnings, and a note of the user. It's in viewers.json on this computer, and nowhere else. The user can turn the
counting off ("count_viewers" in the settings), and empty it for a viewer.

{"stream": a number for each stream, "viewers": {id: {"name", "first" and "last" (time.time()), and if there are any: "streams", "stream" (the last one that was counted),
"songs", "from" ({an album: how many}), "bits", "gifts", "timeouts", "warnings", "note"}}}
"""

import json
import os
import time

MOST, MOST_FROM, LONGEST_NOTE = 20_000, 15, 500
SAVE = 300                      # seconds between saving, while there's something new


class Viewers:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self._file = os.path.join(self.api.data_dir, "viewers.json")
        self.stream, self.all = self._load()
        self._new, self._saved = False, time.monotonic()

    def _load(self):
        try:
            with open(self._file, encoding="utf-8") as f:
                kept = json.load(f)
            return int(kept["stream"]), {str(uid): one for uid, one in kept["viewers"].items() if isinstance(one, dict)}
        except FileNotFoundError:
            return 1, {}
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            self.api.log(f"what was kept about viewers can't be read: {exc!r}")
            try:                                # (it isn't lost: it can be looked at)
                os.replace(self._file, self._file + ".old")
            except OSError:
                pass
            return 1, {}

    def save(self):
        if not self._new:
            return
        self._new, self._saved = False, time.monotonic()
        try:
            os.makedirs(self.api.data_dir, exist_ok=True)
            with open(self._file + ".new", "w", encoding="utf-8") as f:
                json.dump({"stream": self.stream, "viewers": self.all}, f, ensure_ascii=False, separators=(",", ":"))
            os.replace(self._file + ".new", self._file)
        except OSError as exc:
            self._new = True
            self.api.log(f"can't keep what's counted about viewers: {exc!r}")

    def look(self):
        """Every second."""
        if self._new and time.monotonic() - self._saved > SAVE:
            self.save()

    # ------------------------------------------------------------ counting
    @property
    def counts(self):
        return self.plugin.settings["count_viewers"]

    def turn(self, on):
        self.plugin.change(count_viewers=on)

    def _get(self, uid, name):
        one = self.all.get(uid)
        if one is None:
            if len(self.all) >= MOST:           # (those that weren't here for the longest time, without a note)
                for old in sorted((uid for uid, kept in self.all.items() if not kept.get("note")), key=lambda uid: self.all[uid]["last"])[:MOST // 20]:
                    del self.all[old]
            one = self.all[uid] = {"name": name, "last": time.time()}
        one["name"] = name or one["name"]
        self._new = True
        return one

    def add(self, uid, name, what, n=1):
        """what: songs, bits, gifts, timeouts or warnings."""
        if self.counts and uid and n:
            one = self._get(uid, name)
            one[what] = one.get(what, 0) + n

    def seen(self, message, ours):
        uid = message.get("user_id")
        if not self.counts or ours or not uid or message.get("from"):
            return
        one, now = self._get(uid, message["user"]), time.time()
        one.setdefault("first", now)
        one["last"] = now
        if self.plugin.live and one.get("stream") != self.stream:
            one.update(stream=self.stream, streams=one.get("streams", 0) + 1)

    def new_stream(self):
        self.stream += 1
        self._new = True

    def requested(self, uid, name, values):
        """They requested a song."""
        if not self.counts or not uid:
            return
        self.add(uid, name, "songs")
        album = (values or {}).get("album")
        if album:
            them = self.all[uid].setdefault("from", {})
            them[album] = them.get(album, 0) + 1
            if len(them) > MOST_FROM:
                del them[min((other for other in them if other != album), key=them.get)]

    def alert(self, about):
        if about["kind"] == "bits":
            self.add(about.get("user_id"), about["user"], "bits", about["bits"])
        elif about["kind"] == "gift":
            self.add(about.get("user_id"), about["user"], "gifts", about["number"])

    # ------------------------------------------------------------ for the card
    def get(self, uid):
        return self.all.get(uid) or {}

    @staticmethod
    def mostly(one):
        """What more than half of their requests were from, or ""."""
        them = one.get("from") or {}
        album = max(them, key=them.get, default="")
        return album if album and them[album] > 1 and them[album] * 2 > one.get("songs", 0) else ""

    def note(self, uid):
        return self.get(uid).get("note", "")

    def change_note(self, uid, name, text):
        text = "\n".join(line.rstrip() for line in text.strip().splitlines())[:LONGEST_NOTE]
        if not uid or text == self.note(uid):
            return
        had, one = bool(self.note(uid)), self._get(uid, name)
        if text:
            one["note"] = text
        else:
            one.pop("note", None)
        self.save()
        if had != bool(text):                   # (the sign behind their name)
            for row in list(self.plugin.chat_log.rows):
                if row["user_id"] == uid:
                    self.plugin.chat_log._changed(row)

    def empty(self, uid):
        """What was counted; the note stays."""
        note, one = self.note(uid), self.all.pop(uid, None)
        if note:
            self.all[uid] = {"name": one["name"], "last": one["last"], "note": note}
        self._new = True
        self.save()
