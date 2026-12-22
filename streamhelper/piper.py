"""More voices for read aloud: Piper (https://github.com/rhasspy/piper, MIT), a small program that reads with voice files.

The program (22 MB) and each voice (one .onnx file of 20 to 120 MB and its .onnx.json) are downloaded once, into the
plugin's own folder. A voice file of your own works the same. One Piper keeps running for the voice that's used; it takes a
line {"text", "output_file"} and says the file when it's written."""

import hashlib
import json
import os
import queue
import shutil
import subprocess
import threading
import time
import urllib.request
import zipfile

ENGINE = "https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_windows_amd64.zip"
CATALOGUE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/voices.json"
FILES = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
FRESH = 7 * 24 * 3600           # seconds that the list of voices is kept
HIDDEN = 0x08000000
PIECE = 1 << 16
QUALITY = {"x_low": "Very low", "low": "Low", "medium": "Medium", "high": "High"}
AGENT = "MusicPlayer-StreamHelper"


def get(link, path, progress=lambda done, size: None, stop=lambda: False, md5=""):
    """(On another thread.) Download link to path. Returns "" or why it failed."""
    part = path + ".part"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        request = urllib.request.Request(link, headers={"User-Agent": AGENT})
        with urllib.request.urlopen(request, timeout=30) as answer, open(part, "wb") as f:
            size, done, digest = int(answer.headers.get("Content-Length") or 0), 0, hashlib.md5()
            while True:
                if stop():
                    raise InterruptedError
                piece = answer.read(PIECE)
                if not piece:
                    break
                f.write(piece)
                digest.update(piece)
                done += len(piece)
                progress(done, size)
        if md5 and digest.hexdigest() != md5:
            os.remove(part)
            return "The download wasn't complete."
        os.replace(part, path)
        return ""
    except InterruptedError:
        why = "Stopped."
    except (OSError, ValueError) as error:
        why = f"It couldn't be downloaded: {error}"
    try:
        os.remove(part)
    except OSError:
        pass
    return why


def language_of_file(onnx):
    """("nl-BE", its name) of a voice file, from the .onnx.json next to it."""
    name = os.path.splitext(os.path.basename(onnx))[0]
    try:
        with open(onnx + ".json", encoding="utf-8") as f:
            about = json.load(f)
    except (OSError, ValueError):
        return "", name
    code = (about.get("language") or {}).get("code") or (about.get("espeak") or {}).get("voice") or ""
    return code.replace("_", "-"), (about.get("dataset") or name)


class Piper:
    """Everything it tells comes through poll(), on the app's thread."""

    def __init__(self, folder):
        self.folder = folder
        self.exe = os.path.join(folder, "engine", "piper", "piper.exe")
        self._told = queue.Queue()
        self._process, self._key, self._waiting = None, None, []
        self.jobs = {}                  # what's downloaded now: name -> {"done", "size", "stop"}
        self._asking = 0                # lists of voices that are still on their way

    # ------------------------------------------------------------ files
    @property
    def has_engine(self):
        return os.path.isfile(self.exe)

    def voice_path(self, key):
        return os.path.join(self.folder, "voices", key, key + ".onnx")

    def catalogue(self, done):
        """done(voices of the list, or None, why). The list is kept for a week."""
        path = os.path.join(self.folder, "voices.json")
        self._asking += 1

        def got(*answer):
            self._asking -= 1
            done(*answer)

        def work():
            fresh = os.path.isfile(path) and time.time() - os.path.getmtime(path) < FRESH
            why = "" if fresh else get(CATALOGUE, path)
            try:
                with open(path, encoding="utf-8") as f:
                    found = json.load(f)
                self._told.put((got, (list(found.values()), "")))
            except (OSError, ValueError, AttributeError):
                self._told.put((got, (None, why or "The list of voices couldn't be read.")))
        threading.Thread(target=work, daemon=True, name="streamhelper-piper").start()

    def download(self, voice, done):
        """A voice of the list (and the program first, if it isn't there yet). done(why or "")."""
        key, job = voice["key"], {"done": 0, "size": 0, "stop": False, "what": "the voice"}
        self.jobs[key] = job
        files = voice.get("files") or {}
        onnx = next((path for path in files if path.endswith(".onnx")), None)

        def progress(got, size):
            job["done"], job["size"] = got, size

        def work():
            why = "" if self.has_engine else self._engine(job, progress)
            if not why and onnx is None:
                why = "That voice has no file."
            for path in (onnx, onnx + ".json") if not why else ():
                job["what"] = "the voice"
                target = self.voice_path(key) + (".json" if path.endswith(".json") else "")
                why = get(FILES + path, target, progress, lambda: job["stop"], (files[path] or {}).get("md5_digest", ""))
                if why:
                    break
            if why:
                shutil.rmtree(os.path.dirname(self.voice_path(key)), ignore_errors=True)
            self._told.put((self._finished, (key, done, why)))
        threading.Thread(target=work, daemon=True, name="streamhelper-piper").start()

    def get_engine(self, done):
        """Only the program (for a voice file of your own). done(why or "")."""
        job = self.jobs["piper"] = {"done": 0, "size": 0, "stop": False, "what": "Piper"}

        def progress(got, size):
            job["done"], job["size"] = got, size
        threading.Thread(target=lambda: self._told.put((self._finished, ("piper", done, self._engine(job, progress)))), daemon=True,
                         name="streamhelper-piper").start()

    def _finished(self, key, done, why):
        self.jobs.pop(key, None)
        done(why)

    def _engine(self, job, progress):
        job["what"] = "Piper"
        zipped = os.path.join(self.folder, "piper.zip")
        why = get(ENGINE, zipped, progress, lambda: job["stop"])
        if why:
            return why
        try:
            target = os.path.join(self.folder, "engine")
            with zipfile.ZipFile(zipped) as z:
                for name in z.namelist():           # (only inside the folder)
                    if name.startswith(("/", "\\")) or ".." in name.replace("\\", "/").split("/"):
                        return "That download isn't right."
                z.extractall(target)
            os.remove(zipped)
        except (OSError, zipfile.BadZipFile) as error:
            return f"Piper couldn't be unpacked: {error}"
        return "" if self.has_engine else "Piper wasn't in the download."

    def remove(self, key):
        if self._key and self._key[0] == self.voice_path(key):
            self.close()
        shutil.rmtree(os.path.dirname(self.voice_path(key)), ignore_errors=True)

    # ------------------------------------------------------------ reading
    def make(self, onnx, text, rate, file, done):
        """done(file, "") or done(None, why), from poll."""
        if not self.has_engine:
            done(None, "Piper isn't downloaded.")
            return
        if not os.path.isfile(onnx):
            done(None, "That voice file isn't there.")
            return
        key = (onnx, round(1 / max(0.5, rate), 2))
        if self._process is None or self._key != key or self._process.poll() is not None:
            self.close()
            try:
                self._process = subprocess.Popen(
                    [self.exe, "--model", onnx, "--json-input", "--length_scale", str(key[1])], cwd=os.path.dirname(self.exe),
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                    errors="replace", creationflags=HIDDEN, bufsize=1)
            except OSError as error:
                done(None, f"Piper can't start: {error}")
                return
            self._key = key
            threading.Thread(target=self._read, args=(self._process,), daemon=True, name="streamhelper-piper").start()
        try:
            self._process.stdin.write(json.dumps({"text": text, "output_file": file}) + "\n")
            self._process.stdin.flush()
        except (OSError, ValueError):
            done(None, "Piper stopped.")
            return
        self._waiting.append((self._process, file, done))

    def _read(self, process):
        for line in process.stdout:
            self._told.put((self._said, (process, line.strip())))
        self._told.put((self._said, (process, None)))

    def _said(self, process, line):
        if line is None:                # (it stopped: what waited won't come)
            for one in [one for one in self._waiting if one[0] is process]:
                self._waiting.remove(one)
                one[2](None, "Piper stopped.")
            return
        one = next((one for one in self._waiting if one[0] is process and os.path.normcase(line).endswith(os.path.normcase(os.path.basename(one[1])))), None)
        if one is not None:
            self._waiting.remove(one)
            one[2](one[1], "")

    def poll(self):
        """True while it's still busy."""
        while True:
            try:
                call, args = self._told.get_nowait()
            except queue.Empty:
                break
            call(*args)
        return bool(self._waiting or self.jobs or self._asking)

    def close(self):
        process, self._process, self._key = self._process, None, None
        if process is not None:
            try:
                process.stdin.close()
                process.wait(2)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                process.kill()

    def stop_downloads(self):
        for job in self.jobs.values():
            job["stop"] = True
