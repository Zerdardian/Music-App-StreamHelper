"""Screenshots: the action "OBS: a screenshot" (see actions.py) has OBS save a PNG, and the player keeps each one, with who took it,
with what, in which scene and when; the page Screenshots shows them (see screenshotpage.py). They can be used again: as the picture
of an image source in OBS ("change a picture"), in an alert, and in the slideshow during a break (OBS overlay's source Screenshots).

The list is a file next to the pictures (screenshots.json), not in the settings: it can get long. Each one is
{"id", "file" (its name in the folder), "at" (time.time()), "who", "how" (the command, reward, alert … or "Stream Deck"), "scene",
"stream" (when the stream began, 0: not live), "number" (which one of that stream), "discord" (posted there)}.
"""

import json
import os
import random
import time

from . import outlet, webhook

RULES = {"keep": 500, "folder": "", "slides": True, "slide_seconds": 6, "slides_end": False}
KEEPS = {100: "The last 100", 500: "The last 500", 1000: "The last 1000", 0: "All of them"}
SLIDE_SECONDS = (3, 4, 6, 8, 10, 15)
APART = 5                       # seconds: a second screenshot within this waits (so a reward can't fill the disk)
INDEX = "screenshots.json"
PICTURES = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")


class Screenshots:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self._list = None               # (read when it's needed)
        self._last_at = 0.0             # when the next one can be taken (time.monotonic())
        self.page = None                # the page Screenshots, while it's there

    # ------------------------------------------------------------ the settings
    def rule(self, name):
        return self.plugin.settings.setdefault("screenshots", {}).get(name, RULES[name])

    def change_rule(self, name, value):
        self.plugin.settings.setdefault("screenshots", {})[name] = value
        if name == "keep":
            self._trim()
            self._save()
        self.plugin.changed()
        self.plugin.slides_changed()

    @property
    def folder(self):
        return self.rule("folder") or os.path.join(self.api.data_dir, "screenshots")

    # ------------------------------------------------------------ the list
    @property
    def all(self):
        """Newest first."""
        if self._list is None:
            try:
                with open(os.path.join(self.folder, INDEX), encoding="utf-8") as file:
                    found = json.load(file)
                self._list = [one for one in found if isinstance(one, dict) and one.get("file")] if isinstance(found, list) else []
            except (OSError, ValueError):
                self._list = []
        return self._list

    def path(self, one):
        return os.path.join(self.folder, one["file"])

    def there(self):
        """Those of which the picture is still there."""
        return [one for one in self.all if os.path.exists(self.path(one))]

    def last(self):
        return next(iter(self.there()), None)

    def stream_now(self):
        twitch = self.plugin.twitch
        return int(twitch.stream["began"]) if self.plugin.live and twitch is not None and twitch.stream.get("began") else 0

    def of_stream(self, stream=None):
        stream = self.stream_now() if stream is None else stream
        return [one for one in self.there() if one.get("stream") == stream] if stream else []

    def count(self):
        """How many of this stream (quick: for the Stream Deck, which asks every second)."""
        stream = self.stream_now()
        return sum(1 for one in self.all if one.get("stream") == stream) if stream else 0

    def random_of_stream(self):
        """One of this stream; while not live, one of the last 20."""
        found = self.of_stream() or self.there()[:20]
        return random.choice(found) if found else None

    def streams(self):
        """[(when it began, how many)], newest first; 0: those taken while not live."""
        counts = {}
        for one in self.all:
            counts[one.get("stream", 0)] = counts.get(one.get("stream", 0), 0) + 1
        return sorted(counts.items(), key=lambda pair: -pair[0] if pair[0] else 1)

    def _save(self):
        try:
            os.makedirs(self.folder, exist_ok=True)
            with open(os.path.join(self.folder, INDEX), "w", encoding="utf-8") as file:
                json.dump(self.all, file, ensure_ascii=False)
        except OSError as exc:
            self.api.log(f"screenshots: can't save the list: {exc}")

    def _trim(self):
        keep = self.rule("keep")
        if keep and len(self.all) > keep:
            for one in self.all[keep:]:
                try:
                    os.remove(self.path(one))
                except OSError:
                    pass
            del self.all[keep:]

    def remove(self, one):
        try:
            os.remove(self.path(one))
        except OSError:
            pass
        self._list = [other for other in self.all if other["id"] != one["id"]]
        self._save()
        self._show()

    def move_to(self, folder):
        """Another folder: the pictures and their list go along. Returns what went wrong, or ""."""
        old, new = self.folder, folder or os.path.join(self.api.data_dir, "screenshots")
        if os.path.normcase(os.path.abspath(old)) == os.path.normcase(os.path.abspath(new)):
            return ""
        try:
            os.makedirs(new, exist_ok=True)
            for one in self.all:
                if os.path.exists(os.path.join(old, one["file"])):
                    os.replace(os.path.join(old, one["file"]), os.path.join(new, one["file"]))
        except OSError as exc:
            return f"They can't be moved there: {exc.strerror or exc}"
        try:
            os.remove(os.path.join(old, INDEX))
        except OSError:
            pass
        self.plugin.settings.setdefault("screenshots", {})["folder"] = folder
        self._save()
        self.plugin.changed()
        self._show()
        return ""

    def _show(self):
        if self.page is not None:
            self.page.refresh()
        self.plugin.slides_changed()

    # ------------------------------------------------------------ taking one
    def take(self, source, who, how, done):
        """Have OBS save one: source "" is the scene that's on. done(the new one, or None, and what went wrong)."""
        effects = self.plugin.effects
        if effects is None or not hasattr(effects, "pictures"):
            self.api.after(0, lambda: done(None, "the plugin OBS overlay (1.11.0 or newer) isn't on"))
            return
        if not effects.connected:
            self.api.after(0, lambda: done(None, "OBS isn't connected"))
            return
        wait = self._last_at + APART - time.monotonic()
        self._last_at = max(self._last_at + APART, time.monotonic())
        if wait > 0:
            self.api.after(int(wait * 1000), lambda: self._take(effects, source, who, how, done))
        else:
            self._take(effects, source, who, how, done)

    def _take(self, effects, source, who, how, done):
        try:
            os.makedirs(self.folder, exist_ok=True)
        except OSError as exc:
            done(None, f"the folder for screenshots can't be made: {exc.strerror or exc}")
            return
        at = time.time()
        name = time.strftime("%Y-%m-%d %H-%M-%S", time.localtime(at))
        n = 1
        while os.path.exists(os.path.join(self.folder, f"{name}{'' if n == 1 else f' ({n})'}.png")):
            n += 1
        file = f"{name}{'' if n == 1 else f' ({n})'}.png"
        scene = effects.plugin.scenes.now or ""

        def saved(problem):
            path = os.path.join(self.folder, file)
            if problem or not os.path.exists(path):
                done(None, problem or "OBS didn't save it")
                return
            stream = self.stream_now()
            one = {"id": f"{int(at * 1000):x}", "file": file, "at": at, "who": who or self.plugin.streamer, "how": how,
                   "scene": source or scene, "stream": stream, "number": len(self.of_stream(stream)) + 1 if stream else 0, "discord": False}
            self.all.insert(0, one)
            self._trim()
            self._save()
            self._show()
            done(one, "")
        effects.do({"do": "screenshot", "source": source, "path": os.path.abspath(os.path.join(self.folder, file))}, saved)

    # ------------------------------------------------------------ Discord
    def post(self, one, text, told=lambda problem: None):
        """On Discord, with its webhook (Settings › Webhooks)."""
        discord = self.plugin.discord
        if not discord.where("screenshots"):
            told("Give “Screenshots” a webhook first, in Settings › Webhooks.")
            return
        path, text = self.path(one), webhook.plain(text)[:webhook.LONGEST]

        def work(link):
            with open(path, "rb") as file:
                data = file.read()
            body = {"content": text, "allowed_mentions": {"parse": []}, **self.plugin.webhooks.username("screenshots")}
            try:
                return outlet.post_file(link, body, "screenshot.png", data)
            except webhook.Forum:
                return outlet.post_file(link, {**body, "thread_name": (text or "Screenshot")[:90]}, "screenshot.png", data)

        def posted(answer):
            one["discord"] = True
            self._save()
            self._show()
        discord._send(work, posted, told, kind="screenshots")

    def words(self, one):
        """{shot.number}, {shot.who}: of this one."""
        return {"shot.number": (one or {}).get("number") or len(self.all), "shot.who": (one or {}).get("who", "")}

    def small(self, one, wide=640):
        """(PNG bytes of it, at most wide pixels wide, "image/png"), or None: for an alert."""
        import io
        from PIL import Image
        try:
            with Image.open(self.path(one)) as image:
                image = image.convert("RGB")
                image.thumbnail((wide, wide))
                out = io.BytesIO()
                image.save(out, "PNG")
        except Exception:
            return None
        return out.getvalue(), "image/png"

    # ------------------------------------------------------------ pictures from a folder
    @staticmethod
    def from_folder(folder):
        """One picture of the folder, at random, or ""."""
        try:
            found = [name for name in os.listdir(folder) if name.casefold().endswith(PICTURES)]
        except OSError:
            return ""
        return os.path.join(folder, random.choice(found)) if found else ""
