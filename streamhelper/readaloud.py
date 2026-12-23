"""Read aloud: the action "Read aloud" puts a message in a line, and it's read one at a time with a voice of Windows.

Nothing is read by itself: only what an item does with Add… › Read aloud. The rules (settings["read_aloud"]) are in RULES."""

import os
import random
import re
import time
import zlib

import wave

import numpy as np

from .chatlog import NOT_ALLOWED, NOT_NOW, NO_TEXT, links as no_links
from .piper import Piper, language_of_file
from .voices import Voices
from .words import fill

RULES = {"which": "language", "voice": "", "languages": {}, "rate": 1.0, "volume": 70, "softer": True, "check": True,
         "links": True, "emotes": True, "short": True, "longest": 200, "wait": 2, "never": [], "like": {}, "obs": False,
         "output": "",          # output: the name of another output to play on, "" where the music plays
         "piper": {},           # downloaded voices: key -> {"name", "language", "country", "quality"}
         "own": []}             # voice files of your own: [{"path", "name", "language"}]
WHICH = {"language": "By the language", "one": "Always one", "random": "A random one", "viewer": "One for each viewer"}
RATES = {0.75: "Slow", 1.0: "Normal", 1.25: "Fast", 1.5: "Very fast"}
WAITS = {0: "No wait", 1: "1 second", 2: "2 seconds", 5: "5 seconds", 10: "10 seconds"}
LONGEST = {100: "100 letters", 200: "200 letters", 300: "300 letters", 500: "500 letters"}
MOST = 30               # waiting at most
SOFTER = 0.35           # the music while it reads
TICK = 100              # ms
LANGUAGES = {"en": "English", "nl": "Dutch", "de": "German", "fr": "French", "es": "Spanish", "it": "Italian", "pt": "Portuguese"}
COMMON = {"en": "the and you is are to of it that this what i my your have was for with not be good thanks hello love",
          "nl": "de het een en ik je jij is zijn van dat dit niet wat mijn jouw heb was voor met goed bedankt hallo leuk ook maar",
          "de": "der die das und ich du ist nicht ein eine mit für was mein dein hallo danke gut auch aber",
          "fr": "le la les et je tu est pas un une avec pour que mon ton bonjour merci bien aussi mais",
          "es": "el la los y yo tu es no un una con para que mi hola gracias bien también pero",
          "it": "il la e io tu è non un una con per che mio ciao grazie bene anche ma",
          "pt": "o a os e eu tu é não um uma com para que meu olá obrigado bem também mas"}
COMMON = {key: set(words.split()) for key, words in COMMON.items()}
REPEATS = re.compile(r"(.)\1{3,}")
SAMPLE = "Hello! This is how I sound when I read a message from your chat."


class AllVoices:
    """The voices of Windows, downloaded ones and your own files, as one list: {"id", "name", "language", "gender", "kind", "path"}.
    The id of a downloaded one is "piper:" and its key, of a file "file:" and its path."""

    def __init__(self, reader, folder):
        self.reader, self.folder = reader, folder
        self.windows = Voices(folder)
        self.piper = Piper(os.path.join(os.path.dirname(folder), "piper"))

    @property
    def ready(self):
        return self.windows.ready or bool(self.windows.problem)

    @property
    def problem(self):
        return "" if self.voices else self.windows.problem

    @property
    def voices(self):
        rules, piper = self.reader.rules, self.piper
        found = [{**one, "kind": "Windows", "path": ""} for one in self.windows.voices]
        found += [{"id": "piper:" + key, "name": about["name"], "language": about["language"], "gender": "", "kind": "Downloaded",
                   "path": piper.voice_path(key), "country": about.get("country", ""), "quality": about.get("quality", "")}
                  for key, about in rules["piper"].items()]
        found += [{"id": "file:" + one["path"], "name": one["name"], "language": one["language"], "gender": "", "kind": "My own", "path": one["path"]}
                  for one in rules["own"]]
        return found

    def find(self, vid):
        return next((one for one in self.voices if one["id"] == vid), None) if vid else None

    def start(self):
        self.windows.start()

    def make(self, vid, text, rate, file, done):
        one = self.find(vid)
        if one is not None and one["path"]:
            self.piper.make(one["path"], text, rate, file, done)
        else:
            self.windows.make(vid, text, rate, file, done)

    def poll(self):
        windows = self.windows.poll()
        return self.piper.poll() or windows

    def close(self):
        self.windows.close()
        self.piper.close()


def _wav(file):
    """A WAV as frames × 2 numbers from -1 to 1, at the rate of output.py."""
    from .output import RATE
    with wave.open(file, "rb") as f:
        channels, width, rate, frames = f.getnchannels(), f.getsampwidth(), f.getframerate(), f.readframes(f.getnframes())
    if width != 2:
        raise ValueError("not 16-bit")
    data = np.frombuffer(frames, np.int16).astype(np.float32).reshape(-1, channels) / 32768
    if rate != RATE and len(data):
        at = np.arange(int(len(data) * RATE / rate)) * rate / RATE
        data = np.stack([np.interp(at, np.arange(len(data)), data[:, n]) for n in range(channels)], 1).astype(np.float32)
    if channels == 1:
        data = np.repeat(data, 2, 1)
    return np.ascontiguousarray(data[:, :2], np.float32)


def language_of(text, choices):
    """Which of choices ("en", "nl", …) text is most likely in, or "" if it can't be told."""
    words = re.findall(r"[^\W\d_]+", text.casefold())
    scores = {key: sum(word in COMMON.get(key, ()) for word in words) for key in choices}
    best = max(scores.values(), default=0)
    found = [key for key, score in scores.items() if score == best]
    return found[0] if best and len(found) == 1 else ""


class ReadAloud:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self.voices = AllVoices(self, os.path.join(self.api.data_dir, "read"))
        self.now = None                 # what's read: an item (see _item)
        self.waiting = []
        self.shows = []                 # Chat tools: changed()
        self._number, self._ticking, self._next_at, self._ready_then = 0, False, 0.0, []
        self._channel = self._sound = None
        self._output = self._voice = None       # (an Output of output.py, once "Plays on" is used)
        self._softer = False
        self.play = self._play          # (tests swap these)

    # ------------------------------------------------------------ the rules
    @property
    def rules(self):
        return {**RULES, **self.plugin.settings.setdefault("read_aloud", {})}

    def rule(self, name):
        return self.rules[name]

    def change_rule(self, name, value):
        self.plugin.settings.setdefault("read_aloud", {})[name] = value
        self.plugin.save_soon()
        if name == "obs" and not value and self.now is not None:
            self._off_stream(self.now)

    def when_ready(self, then):
        """then() once the list of voices is known (or it failed)."""
        if self.voices.ready or self.voices.problem:
            then()
            return
        if then not in self._ready_then:
            self._ready_then.append(then)
        self.voices.start()
        self._tick_on()

    def languages(self):
        """{"en": [voices], …} of the voices there are."""
        found = {}
        for one in self.voices.voices:
            found.setdefault(one["language"].split("-")[0].casefold(), []).append(one)
        return found

    def voice_for(self, text, login, chosen=""):
        voices, rules = self.voices.voices, self.rules
        if not voices:
            return ""
        if chosen and self.voices.find(chosen):
            return chosen
        which, usual = rules["which"], rules["voice"] if self.voices.find(rules["voice"]) else voices[0]["id"]
        if which == "random":
            return random.choice(voices)["id"]
        if which == "viewer" and login:
            return voices[zlib.crc32(login.encode()) % len(voices)]["id"]
        if which == "language":
            languages = self.languages()
            key = language_of(text, languages)
            if key:
                picked = rules["languages"].get(key)
                return picked if self.voices.find(picked) else languages[key][0]["id"]
        return usual

    def clean(self, text, emotes=()):
        """What's read of a text: the rules put to it."""
        rules = self.rules
        words = text.split()
        if rules["links"]:
            words = [word for word in words if not no_links(word)]
        if rules["emotes"] and emotes:
            words = [word for word in words if word not in emotes]
        never = {word.casefold() for word in rules["never"] if word.strip()}
        if never:
            words = [word for word in words if word.casefold().strip(".,!?:;\"'()") not in never]
        like = {key.casefold(): value for key, value in rules["like"].items() if key.strip()}
        if like:
            words = [like.get(word.casefold().strip(".,!?:;\"'()"), word) for word in words]
        text = " ".join(words)
        if rules["short"]:
            text = REPEATS.sub(lambda match: match[1] * 3, text)
        if len(text) > rules["longest"]:
            text = text[:rules["longest"]].rsplit(" ", 1)[0]
        return text.strip()

    # ------------------------------------------------------------ more voices (piper.py)
    def catalogue(self, done):
        """done(the voices that can be downloaded, or None, why)."""
        self.voices.piper.catalogue(done)
        self._tick_on()

    def download(self, voice, done):
        """A voice of the catalogue. done(why or "")."""
        def finished(why):
            if not why:
                language = voice.get("language") or {}
                self.change_rule("piper", {**self.rule("piper"), voice["key"]: {
                    "name": voice["name"].replace("_", " ").title(), "language": (language.get("code") or "").replace("_", "-"),
                    "country": language.get("country_english", ""), "quality": voice.get("quality", "")}})
            done(why)
            self._changed()
        self.voices.piper.download(voice, finished)
        self._tick_on()

    def get_engine(self, done):
        self.voices.piper.get_engine(done)
        self._tick_on()

    def add_file(self, path):
        """A voice file of your own (.onnx, with its .onnx.json next to it). Returns why it can't, or ""."""
        if not path.lower().endswith(".onnx"):
            return "Choose the .onnx file of a Piper voice."
        if not os.path.isfile(path + ".json"):
            return f"{os.path.basename(path)}.json has to be next to it."
        if any(os.path.normcase(one["path"]) == os.path.normcase(path) for one in self.rule("own")):
            return "That one is there already."
        language, name = language_of_file(path)
        self.change_rule("own", [*self.rule("own"), {"path": path, "name": name, "language": language or "en"}])
        return ""

    def remove_voice(self, vid):
        """A downloaded voice (its files go), or a file of your own (it stays where it is)."""
        if vid.startswith("piper:"):
            self.voices.piper.remove(vid[6:])
            self.change_rule("piper", {key: about for key, about in self.rule("piper").items() if key != vid[6:]})
        elif vid.startswith("file:"):
            self.voices.piper.close()
            self.change_rule("own", [one for one in self.rule("own") if one["path"] != vid[5:]])
        if self.rule("voice") == vid:
            self.change_rule("voice", "")

    # ------------------------------------------------------------ the action
    def act(self, action, run, done):
        """Add… › Read aloud. done(why it can't, or "")."""
        log = self.plugin.chat_log
        message = run.values.get("text") if isinstance(run.values.get("text"), str) else ""
        said = fill(action.get("text") or "{text}", run.values)
        if "{text}" in (action.get("text") or "{text}") and not message.strip() and run.who and not run.test:
            done(NO_TEXT)
            return
        if not self.rule("check") or run.test or not run.who or getattr(run, "in_chat", False):
            self._add(action, run, said, message, done)
            return
        known = log.look_of(run.who)
        roles = set(run.roles or ()) | set(known.get("roles") or ())

        def checked(why):
            if why:
                done(NOT_ALLOWED if why == "no" else NOT_NOW)
            else:
                self._add(action, run, said, message, done)
        log.allowed(" ".join(said.split())[:500], run.who, roles, checked)

    def _add(self, action, run, said, message, done):
        log = self.plugin.chat_log
        if run.who and not run.test and self.rule("check") and self.plugin.moderation.rule_against(said, run.who, set(run.roles or ())):
            done(NOT_ALLOWED)
            return
        mid = getattr(run, "mid", "")
        row = log.find(mid) if mid else None
        emotes = {piece["text"] for piece in row["pieces"] if piece.get("type") != "text"} if row is not None else set()
        text = self.clean(said, emotes)
        if not text:
            done(NO_TEXT if run.who else "")
            return
        if len(self.waiting) >= MOST:
            done(NOT_NOW)
            return
        known = log.look_of(run.who) if run.who else {}
        self._number += 1
        item = {"n": self._number, "user": run.who, "login": (run.who or "").casefold(), "user_id": getattr(run, "user_id", "") or known.get("user_id", ""),
                "mid": mid, "text": text, "message": message.strip() or text, "voice": action.get("voice") or "", "file": "", "test": run.test, "row": row}
        self.waiting.append(item)
        run.told("It's read aloud now." if self.now is None else f"It waits its turn: {len(self.waiting)} before it.")
        done("")
        self._changed()
        self._go()

    def listen(self, voice, rate=None):
        """The button Listen: a sample, before anything else."""
        self._number += 1
        self.waiting.insert(0, {"n": self._number, "user": "", "login": "", "user_id": "", "mid": "", "text": SAMPLE, "message": SAMPLE,
                                "voice": voice, "rate": rate, "file": "", "test": True, "row": None})
        self._changed()
        self._go()

    # ------------------------------------------------------------ one at a time
    def _go(self):
        if self.now is not None or not self.waiting or time.time() < self._next_at:
            self._tick_on()
            return
        if not self.voices.ready:
            if self.voices.problem:
                self.api.log(self.voices.problem)
                self.stop_all()
                return
            self.when_ready(self._go)
            return
        item = self.now = self.waiting.pop(0)
        voice = self.voice_for(item["text"], item["login"], item["voice"])
        folder = self.voices.folder
        item["file"] = os.path.join(folder, f"{item['n']}.wav")
        rate = item.get("rate") or self.rule("rate")
        self.voices.make(voice, item["text"], rate, item["file"], lambda file, why, item=item: self._made(item, file, why))
        self._changed()
        self._tick_on()

    def _made(self, item, file, why):
        if self.now is not item:        # (skipped meanwhile)
            self._forget(item)
            return
        if file is None:
            self.api.log(f"read aloud: {why}")
            self._over(item)
            return
        if not self.play(item):
            self._over(item)
            return
        item["played"] = True
        if self.rule("softer") and not self._softer:
            self._softer = True
            self.plugin.soften("read", SOFTER, 0.4)
        if self.rule("obs") and item["user"] and not item["test"]:
            self._on_stream(item)

    def _play(self, item):
        if self.rule("output"):
            return self._play_on(item, self.rule("output"))
        try:
            import pygame
            if not pygame.mixer.get_init():
                self.api.log("read aloud: the sound isn't ready")
                return False
            self._sound = pygame.mixer.Sound(item["file"])
            self._sound.set_volume(max(0, min(100, self.rule("volume"))) / 100)
            self._channel = self._sound.play()
            return self._channel is not None
        except Exception as error:      # (pygame can raise its own errors)
            self.api.log(f"read aloud can't play it: {error}")
            return False

    def _play_on(self, item, device):
        """On an output of its own (if that isn't there: where the music plays)."""
        try:
            data = _wav(item["file"])
            if self._output is None:
                from .output import Output
                self._output = Output(self.api.log)
            self._voice = self._output.play(data, max(0, min(100, self.rule("volume"))) / 100, 0, device, self.api.output)
            return True
        except Exception as error:      # (SDL and numpy can raise their own errors)
            self.api.log(f"read aloud can't play it on {device}: {error}")
            return False

    def let_go(self):
        """The player changes its output (see output.py)."""
        if self._output is not None:
            self._output.let_go()

    def playing(self):
        if self._voice is not None:
            return not self._voice.over
        try:
            return self._channel is not None and self._channel.get_busy() and self._channel.get_sound() is self._sound
        except Exception:
            return False

    def _silence(self):
        voice, self._voice = self._voice, None
        if voice is not None:
            voice.stop()
        try:
            if self.playing():
                self._channel.stop()
        except Exception:
            pass
        self._channel = self._sound = None

    def _over(self, item):
        """It's done (or skipped): the next one after the wait."""
        if self.now is item:
            self.now = None
            self._silence()
            self._next_at = time.time() + (0 if item["test"] else self.rule("wait"))
        self._off_stream(item)
        self._forget(item)
        if self._softer and not (self.waiting and self.rule("wait") <= 2):
            self._softer = False
            self.plugin.soften("read", 1, 1.0)
        self._changed()
        self._go()

    def _forget(self, item):
        if item["file"]:
            try:
                os.remove(item["file"])
            except OSError:
                pass

    def _tick_on(self):
        if not self._ticking:
            self._ticking = True
            self.api.after(TICK, self._tick)

    def _tick(self):
        self._ticking = False
        busy = self.voices.poll()
        if self._ready_then and (self.voices.ready or self.voices.problem):
            waiting, self._ready_then = self._ready_then, []
            for then in waiting:
                then()
        now = self.now
        if now is not None and now.get("played") and not self.playing():
            self._over(now)
        elif now is None and self.waiting:
            self._go()
        if busy or self.now is not None or self.waiting or self._ready_then:
            self._tick_on()

    # ------------------------------------------------------------ OBS
    def _on_stream(self, item):
        log = self.plugin.chat_log
        row = item["row"]
        if row is None or row["text"] != item["message"]:          # (a command: only what came after it)
            row = log._made(item["user"], item["message"])
        item["shown"] = row
        log.show_one(row)

    def _off_stream(self, item):
        log = self.plugin.chat_log
        if item.get("shown") is not None and log.one is item["shown"]:
            log.show_one(None)

    # ------------------------------------------------------------ to stop it
    def skip(self):
        if self.now is not None:
            self._over(self.now)

    def stop_all(self):
        waiting, self.waiting = self.waiting, []
        for item in waiting:
            self._forget(item)
        if self.now is not None:
            self._over(self.now)
        self._changed()

    def take_away(self, mid="", user_id="", everything=False):
        """Messages aren't in the chat any more (see ChatLog.take_away): what's from them isn't read."""
        def gone(item):
            return item["user"] and (everything or mid and item["mid"] == mid or user_id and item["user_id"] == user_id)
        before = len(self.waiting)
        self.waiting = [item for item in self.waiting if not gone(item)]
        if self.now is not None and gone(self.now):
            self._over(self.now)
        elif before != len(self.waiting):
            self._changed()

    def _changed(self):
        for one in list(self.shows):
            one.reading_changed()

    def close(self):
        self.stop_all()
        if self._softer:
            self._softer = False
            self.plugin.soften("read", 1, 0.2)
        self.voices.close()
        self.voices.piper.stop_downloads()
        if self._output is not None:
            self._output.close()
