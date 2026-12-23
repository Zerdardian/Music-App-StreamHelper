"""The action "Play a song" (a welcome song for raids, for example): a song, or one of a list at random, or the song of who raids you.

The action has:
    what        "song" (path) or "list" (list, an id of a list of the player: see its api.list_menu; name: what it was called)
    theirs      a viewer with a song of their own (settings "their_songs": {name in lower case: {"name", "path"}}) gets that one
    when        "now" (the song that plays fades out) or "next" (first in Up next)
    after       "back": then the music from before goes on, where it was; "on": it goes on after it (with the list)
    playing     only when music plays: paused or stopped music stays so
    hold        !skip and the skip reward can't skip it (the plugin Twitch asks held_song)
{song} in what comes after it is that song.
"""

import random

AFTER = {"back": "Back to what played", "on": "Go on after it"}
WHEN = {"now": "Right away (fades out)", "next": "Next"}
WHAT = {"song": "A song", "list": "One of a list, at random"}
HOLD_AFTER = 20                 # seconds after it should have ended, that it's still held (in case it never started)


def new_song_action():
    return {"what": "list", "path": "", "list": None, "name": "", "theirs": True, "when": "now", "after": "back", "playing": False,
            "hold": True}


def named(song):
    return f"{song['title']} by {song['artist']}" if song.get("artist") else song["title"]


class SongPlayer:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self.held = None                # the path of a song that can't be skipped while it plays
        self._back = None               # where the music was, to go back to
        self.api.share("held_song", self.held_song)
        self.api.on("song_started", self._song_started)

    def held_song(self):
        return self.held

    # ------------------------------------------------------------ the songs of raiders
    @property
    def theirs(self):
        return self.plugin.settings.setdefault("their_songs", {})

    def set_theirs(self, name, path):
        """path "" takes theirs away."""
        key = name.strip().lstrip("@").casefold()
        if not key:
            return
        if path:
            self.theirs[key] = {"name": name.strip().lstrip("@"), "path": path}
        else:
            self.theirs.pop(key, None)
        self.plugin.save()

    def theirs_of(self, who):
        one = self.theirs.get(str(who).casefold())
        return one["path"] if one and self.api.song(one["path"]) is not None else ""

    # ------------------------------------------------------------ playing it
    def pick(self, action, who=""):
        """The path it would play for this viewer, or "" (and why)."""
        if action.get("theirs", True) and who:
            path = self.theirs_of(who)
            if path:
                return path, ""
        if action["what"] == "song":
            return (action["path"], "") if action["path"] and self.api.song(action["path"]) is not None else ("", "That song isn't in the library any more.")
        songs = self.api.list_songs(action["list"]) if action.get("list") is not None and hasattr(self.api, "list_songs") else []
        if not songs:
            return "", "That list is empty, or gone." if hasattr(self.api, "list_songs") else "This needs Music Player 1.22.0 or newer."
        now = self.api.current_song()
        others = [p for p in songs if not now or p != now["path"]]
        return random.choice(others or songs), ""

    def act(self, action, run):
        """For Run: plays it, and {song} becomes it. Returns what happened, for the window."""
        path, why = self.pick(action, run.who)
        if not path:
            return why
        now = self.api.current_song()
        if action.get("playing") and (now is None or not now["playing"]):
            return "The music doesn't play, so it stays that way."
        song = self.api.song(path)
        run.values["song"] = named(song)
        list_id = action.get("list") if action["what"] == "list" and action.get("list") is not None and path in self.api.list_songs(action["list"]) else None
        if action["when"] == "next":
            self.api.add_to_up_next([path], at=0)
            self._hold(action, path, song)
            return f"Next: {named(song)}"
        back = self.api.place() if action["after"] == "back" and now is not None else None
        self._hold(action, path, song)
        if back is not None:            # (last_song fades over to it; after it the music stops, and then goes back)
            self._back = (path, back)
            self.api.last_song(path, fade=3, done=self._go_back)
            return f"Plays: {named(song)}, then back to {now['title']}"
        try:
            self.api.play(path, list_id, fade=True)
        except TypeError:               # (a player older than 1.22.0)
            self.api.play(path)
        return f"Plays: {named(song)}"

    def _hold(self, action, path, song):
        if action.get("hold", True):
            self.held = path

    def _song_started(self, song):
        if self.held and song["path"] != self.held and self._started_held:
            self.held = None
        self._started_held = bool(self.held) and song["path"] == self.held

    _started_held = False

    def _go_back(self):
        if self._back is not None:
            path, back = self._back
            self._back = None
            self.held = None
            self.api.go_back(back)


class TheirSongs:
    """The window with the song of each raider (or any viewer): a friend who raids you often gets their own."""

    def __init__(self, plugin, over, changed=lambda: None):
        import tkinter as tk
        from tkinter import simpledialog, ttk
        from .table import Table
        self.plugin, self.api, self.changed, self._ask = plugin, plugin.api, changed, simpledialog.askstring
        self.player = plugin.song_player
        c = plugin.api.colors()
        win = self.win = plugin.api.open_window("Songs of raiders", "560x420")
        win.transient(over)
        page = ttk.Frame(win, padding=(24, 18))
        page.pack(fill="both", expand=True)
        row = ttk.Frame(page)
        row.pack(side="bottom", fill="x", pady=(12, 0))
        ttk.Button(row, text="Done", style="Accent.TButton", takefocus=0, command=win.destroy).pack(side="right")
        ttk.Button(row, text="Add a raider…", takefocus=0, command=self._add).pack(side="left")
        ttk.Label(page, text="THE SONG FOR EACH RAIDER", style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        self.table = Table(c, page, [("RAIDER", 170), ("THEIR SONG", 0)], 220, None, self._change, self._remove,
                           empty="Nobody yet. A friend who raids you often can get a song of their own.")
        self.table.frame.pack(fill="both", expand=True)
        ttk.Label(page, style="Muted.TLabel", wraplength=500, justify="left",
                  text="When “Play a song” has “Who has a song of their own gets that one”, they get theirs; everybody else gets what "
                       "the action chose. Click a row to choose another song.").pack(anchor="w", pady=(8, 0))
        self.tk = tk
        self._fill()

    def _fill(self):
        rows = []
        for key, one in sorted(self.player.theirs.items()):
            song = self.api.song(one["path"])
            rows.append({"id": key, "on": True, "tick": False,
                         "cells": [one["name"], named(song) if song else "A song that's gone"]})
        self.table.fill(rows)

    def _add(self):
        name = (self._ask("Add a raider", "Their name on Twitch:", parent=self.win) or "").strip().lstrip("@")
        if name:
            self._choose(name)

    def _choose(self, name):
        path = self.api.choose_song(self.win, f"The song for {name}")
        if path:
            self.player.set_theirs(name, path)
            self._fill()
            self.changed()

    def _change(self, key):
        one = self.player.theirs.get(key)
        if one:
            self._choose(one["name"])

    def _remove(self, key):
        one = self.player.theirs.get(key)
        if one:
            self.player.set_theirs(one["name"], "")
            self._fill()
            self.changed()
