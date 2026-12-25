"""The pictures of rewards on Twitch, for the list of rewards and a reward's window. Twitch doesn't let a program send a picture (only
the name, price, colour and so on), so "Change on Twitch…" opens the right page in the browser, and "Look again" asks Twitch how they
are now. The plugin Twitch (1.12.0 or newer) knows the links (see picture() in its extras.py); the pictures are downloaded from Twitch
as the list is used, and kept a while in the plugin's folder so it opens fast. Power-ups with Bits have no picture: only a colour."""

import base64
import hashlib
import os
import time
import tkinter as tk
import urllib.request
import webbrowser

FOLDER = "reward_pictures"
KEEP = 30 * 86400               # seconds that a downloaded picture is kept
BIGGEST = 200_000               # bytes
BITS_COLOR = "#9147ff"


def download(link):
    """(On another thread.) The picture's bytes."""
    request = urllib.request.Request(link, headers={"User-Agent": "MusicPlayer-StreamHelper"})
    with urllib.request.urlopen(request, timeout=8) as answer:
        if not answer.headers.get_content_type().startswith("image/"):
            raise ValueError("not a picture")
        data = answer.read(BIGGEST + 1)
    if len(data) > BIGGEST:
        raise ValueError("too large")
    return data


class RewardPictures:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self._bytes = {}                # link -> bytes, or None (didn't work)
        self._busy = set()
        self._images = {}               # (link, small) -> tk.PhotoImage
        self._waiting = []              # done() of those who wait for one
        self._cleaned = False

    # ------------------------------------------------------------ which reward
    @staticmethod
    def key_of(one):
        """The key of a reward of the rewards list (rewards.py) for the plugin Twitch, or None for a Power-up (no picture)."""
        owner = one.get("owner", "")
        if one.get("bits") or owner == "linked":
            return None
        if owner == "twitch":
            return one["key"].partition(":")[2]         # ("reward:song" -> "song")
        if owner == "soundeffects":
            return "soundeffects:" + one["key"].partition(":")[2]      # ("points:id" -> "soundeffects:id")
        return f"{owner}:{one['key']}" if owner else "streamhelper:" + one["id"]

    def about(self, one):
        """{"image", "standard", "color"} as the plugin Twitch knows it (see the top), or None."""
        twitch, key = self.plugin.twitch, self.key_of(one)
        if key is None or not hasattr(twitch, "picture"):
            return None
        return twitch.picture(key)

    def can(self):
        return hasattr(self.plugin.twitch, "picture")

    def change_on_twitch(self):
        twitch = self.plugin.twitch
        webbrowser.open(twitch.rewards_page() if hasattr(twitch, "rewards_page") else "https://dashboard.twitch.tv/")

    def look_again(self):
        twitch = self.plugin.twitch
        if hasattr(twitch, "look_again"):
            twitch.look_again()

    # ------------------------------------------------------------ the picture itself
    def icon(self, one, master, small=True, done=None):
        """(a tk.PhotoImage or None while it isn't there (yet), the colour behind it, what it is: for hovering). done(): once a picture
        that was downloaded is there."""
        if one.get("bits") or one.get("owner") == "linked":
            return None, BITS_COLOR, "A Power-up with Bits: Twitch gives those no picture, only a colour"
        about = self.about(one)
        if not about:
            return None, "", "Not on Twitch yet" if self.can() else "Needs the plugin Twitch 1.12.0 or newer"
        own = bool(about["image"])
        link = about["image"] or about["standard"]
        tip = "Its own picture" if own else "Twitch's standard picture, on its colour"
        return self._image(link, master, small, done), about["color"] or "", tip

    def _path(self, link):
        return os.path.join(self.api.data_dir, FOLDER, hashlib.sha1(link.encode()).hexdigest()[:20] + ".png")

    def _image(self, link, master, small, done):
        if not link:
            return None
        key = (link, small)
        if key in self._images:
            return self._images[key]
        data = self._bytes.get(link)
        if data is None and link not in self._bytes:
            path = self._path(link)
            try:
                with open(path, "rb") as file:
                    data = self._bytes[link] = file.read()
            except OSError:
                self._fetch(link, done)
                return None
        if not data:
            return None
        try:
            image = tk.PhotoImage(master=master, data=base64.b64encode(data).decode())
            if small and image.width() > 32:
                image = image.subsample(max(1, image.width() // 28))
        except tk.TclError:
            self._bytes[link] = None
            return None
        self._images[key] = image
        return image

    def _fetch(self, link, done):
        if done is not None:
            self._waiting.append(done)
        if link in self._busy or not link.startswith("https://"):
            return
        self._busy.add(link)

        def got(data, error):
            self._busy.discard(link)
            self._bytes[link] = None if error else data
            if not error:
                self._save(link, data)
            waiting, self._waiting = self._waiting, []
            for one in waiting:
                one()
        self.api.run_in_background(lambda: download(link), got)

    def _save(self, link, data):
        folder = os.path.join(self.api.data_dir, FOLDER)
        try:
            os.makedirs(folder, exist_ok=True)
            with open(self._path(link), "wb") as file:
                file.write(data)
            if not self._cleaned:
                self._cleaned = True
                for name in os.listdir(folder):
                    path = os.path.join(folder, name)
                    if time.time() - os.path.getmtime(path) > KEEP:
                        os.remove(path)
        except OSError:
            pass
