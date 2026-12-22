"""Record your own voice: about 150 sentences, each saved by itself as a WAV with metadata.csv next to them (the way Piper's
training reads them, "LJSpeech": wavs/0001.wav and "0001|the sentence"). Learning the voice from them is a separate program;
its result is a voice file for “Choose a voice file…”."""

import os
import tkinter as tk
import wave
from tkinter import ttk

import numpy as np

from .voicetexts import SETS

RATE = 22050                    # what Piper's training wants
QUIET = 0.02                    # of the loudest: what's quieter at the start and end is cut off…
MARGIN = 0.25                   # … but this many seconds stay
TICK = 80
SHORTEST = 0.6                  # seconds: shorter isn't kept


def microphones():
    try:
        from pygame._sdl2.audio import get_audio_device_names
        return list(get_audio_device_names(True))
    except Exception:
        return []


def trimmed(samples):
    """The int16 samples without the silence before and after."""
    if not len(samples):
        return samples
    loud = np.abs(samples.astype(np.float32))
    edge = max(loud.max() * QUIET, 200)
    found = np.nonzero(loud > edge)[0]
    if not len(found):
        return samples[:0]
    margin = int(MARGIN * RATE)
    return samples[max(0, found[0] - margin):found[-1] + margin]


class Recorder:
    """From a microphone, through SDL (as pygame plays). level: 0 to 1, while it records."""

    def __init__(self):
        self._device, self._pieces, self.level = None, [], 0.0

    def start(self, name):
        from pygame._sdl2 import audio
        self._pieces, self.level = [], 0.0
        self._device = audio.AudioDevice(devicename=name or None, iscapture=True, frequency=RATE, audioformat=audio.AUDIO_S16,
                                         numchannels=1, chunksize=1024, allowed_changes=0, callback=self._heard)
        self._device.pause(0)

    def _heard(self, device, memory):
        piece = bytes(memory)
        self._pieces.append(piece)
        samples = np.frombuffer(piece, np.int16)
        self.level = float(np.abs(samples).max()) / 32768 if len(samples) else 0.0

    def stop(self):
        """The int16 samples that were heard."""
        device, self._device = self._device, None
        if device is not None:
            device.pause(1)
            try:
                device.close()
            except Exception:
                pass
        self.level = 0.0
        return np.frombuffer(b"".join(self._pieces), np.int16)

    @property
    def recording(self):
        return self._device is not None


class Studio:
    def __init__(self, page, parent):
        self.page, self.reader, self.plugin = page, page.reader, page.reader.plugin
        self.recorder, self.n, self._sound = Recorder(), 0, None
        self.problem = ""
        win = self.win = tk.Toplevel(parent)
        win.title("Record your own voice")
        win.configure(bg=page.colors["BG"])
        win.geometry("640x520")
        win.minsize(540, 460)
        win.protocol("WM_DELETE_WINDOW", self.close)
        win.bind("<Destroy>", lambda e: e.widget is win and self.recorder.recording and self.recorder.stop(), add="+")
        body = ttk.Frame(win, padding=18)
        body.pack(fill="both", expand=True)
        top = ttk.Frame(body)
        top.pack(fill="x")
        ttk.Label(top, text="Language").pack(side="left")
        self.sets = list(SETS)
        self.language = ttk.Combobox(top, state="readonly", width=10, values=[SETS[key][0] for key in self.sets])
        self.language.current(self.sets.index(self.rule("language")) if self.rule("language") in self.sets else 0)
        self.language.bind("<<ComboboxSelected>>", lambda e: self._language())
        self.language.pack(side="left", padx=8)
        names = microphones()
        self.mics = ["", *names]
        self.mic = ttk.Combobox(top, state="readonly", width=30, values=["The standard microphone", *names])
        self.mic.current(self.mics.index(self.rule("mic")) if self.rule("mic") in self.mics else 0)
        self.mic.bind("<<ComboboxSelected>>", lambda e: self._keep("mic", self.mics[self.mic.current()]))
        self.mic.pack(side="right")
        ttk.Label(top, text="Microphone").pack(side="right", padx=8)

        row = ttk.Frame(body)
        row.pack(fill="x", pady=(22, 0))
        self.which = ttk.Label(row, style="Section.TLabel")
        self.which.pack(side="left")
        self.saved = ttk.Label(row, style="Muted.TLabel")
        self.saved.pack(side="right")
        self.sentence = ttk.Label(body, font=("Segoe UI", 16), wraplength=590, justify="left")
        self.sentence.pack(anchor="w", fill="x", pady=(12, 0), ipady=18)
        self.level = ttk.Progressbar(body, maximum=1.0)
        self.level.pack(fill="x", pady=(4, 0))
        buttons = ttk.Frame(body)
        buttons.pack(fill="x", pady=(14, 0))
        self.record = ttk.Button(buttons, text="●  Record", style="Accent.TButton", takefocus=0, command=self.toggle)
        self.record.pack(side="left")
        self.listen = ttk.Button(buttons, text="Listen", takefocus=0, command=self.play)
        self.listen.pack(side="left", padx=(8, 0))
        self.again = ttk.Button(buttons, text="Again", takefocus=0, command=self.redo)
        self.again.pack(side="left", padx=(8, 0))
        self.next = ttk.Button(buttons, text="Next", takefocus=0, command=lambda: self.go(1))
        self.next.pack(side="right")
        self.back = ttk.Button(buttons, text="Back", takefocus=0, command=lambda: self.go(-1))
        self.back.pack(side="right", padx=(0, 8))
        self.told = ttk.Label(body, style="Muted.TLabel", wraplength=590, justify="left")
        self.told.pack(anchor="w", pady=(10, 0))
        low = ttk.Frame(body)
        low.pack(fill="x", side="bottom")
        ttk.Label(low, style="Muted.TLabel", wraplength=590, justify="left",
                  text="Read each one as you talk on stream, in a quiet room, always with the same microphone. All of them take about half an "
                       "hour; you can stop and go on later. Then a separate program, Piper's training, learns your voice from the folder: that "
                       "takes hours and a good graphics card, and gives a voice file for “Choose a voice file…”.").pack(anchor="w")
        ttk.Label(low, style="Muted.TLabel", text="Only make a voice of somebody else if they say yes.").pack(anchor="w", pady=(6, 0))
        foot = ttk.Frame(low)
        foot.pack(fill="x", pady=(10, 0))
        self.count = ttk.Label(foot)
        self.count.pack(side="left")
        ttk.Button(foot, text="Open the folder", takefocus=0, command=self.open_folder).pack(side="right")
        win.bind("<space>", lambda e: self.toggle())
        win.bind("<Right>", lambda e: self.go(1))
        win.bind("<Left>", lambda e: self.go(-1))
        self._language(first=True)
        self._tick()

    # ------------------------------------------------------------ where it's kept
    def rule(self, name):
        return self.plugin.settings.setdefault("read_aloud", {}).get("studio", {}).get(name, "")

    def _keep(self, name, value):
        studio = self.plugin.settings.setdefault("read_aloud", {}).setdefault("studio", {})
        studio[name] = value
        self.plugin.save_soon()

    @property
    def key(self):
        return self.sets[self.language.current()]

    @property
    def sentences(self):
        return SETS[self.key][1]

    @property
    def folder(self):
        return os.path.join(self.plugin.api.data_dir, "my voice", self.key)

    def file(self, n):
        return os.path.join(self.folder, "wavs", f"{n + 1:04d}.wav")

    def done(self):
        return [n for n in range(len(self.sentences)) if os.path.isfile(self.file(n))]

    # ------------------------------------------------------------ the buttons
    def _language(self, first=False):
        if self.recorder.recording:
            self.recorder.stop()
        if not first:
            self._keep("language", self.key)
        done = set(self.done())
        self.n = next((n for n in range(len(self.sentences)) if n not in done), len(self.sentences) - 1)
        self.show()

    def show(self):
        n, recording = self.n, self.recorder.recording
        have = os.path.isfile(self.file(n))
        self.which.configure(text=f"SENTENCE {n + 1} OF {len(self.sentences)}")
        self.saved.configure(text="saved by itself" if have else "")
        self.sentence.configure(text=self.sentences[n])
        self.record.configure(text="■  Stop" if recording else "●  Record")
        self.record.state(["disabled" if have and not recording else "!disabled"])
        for button in (self.listen, self.again):
            button.state(["!disabled" if have and not recording else "disabled"])
        self.back.state(["!disabled" if n > 0 and not recording else "disabled"])
        self.next.state(["!disabled" if n < len(self.sentences) - 1 and not recording else "disabled"])
        done = len(self.done())
        self.count.configure(text=f"Recorded: {done} of {len(self.sentences)}" + ("  ✓ All done" if done == len(self.sentences) else ""))

    def toggle(self):
        if self.recorder.recording:
            self._stop()
        elif not os.path.isfile(self.file(self.n)):
            self._start()

    def _start(self):
        self._quiet()
        try:
            self.recorder.start(self.mics[self.mic.current()])
            self.told.configure(text="Recording… press Stop (or space) when you're done.")
        except Exception as error:      # (SDL says why, in its own way)
            self.told.configure(text=f"The microphone can't be used: {error}")
        self.show()

    def _stop(self):
        samples = trimmed(self.recorder.stop())
        if len(samples) < SHORTEST * RATE:
            self.told.configure(text="Nothing was heard: is the microphone on, and the right one chosen?")
        else:
            self._save(self.n, samples)
            self.told.configure(text="")
            if self.n < len(self.sentences) - 1:
                self.n += 1
        self.show()

    def _save(self, n, samples):
        path = self.file(n)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with wave.open(path, "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(RATE)
            f.writeframes(samples.astype(np.int16).tobytes())
        self._list()

    def _list(self):
        """metadata.csv: what's recorded."""
        lines = [f"{n + 1:04d}|{self.sentences[n]}" for n in self.done()]
        os.makedirs(self.folder, exist_ok=True)
        with open(os.path.join(self.folder, "metadata.csv"), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + ("\n" if lines else ""))

    def redo(self):
        try:
            os.remove(self.file(self.n))
        except OSError:
            pass
        self._list()
        self._start()

    def go(self, step):
        if not self.recorder.recording:
            self.n = max(0, min(len(self.sentences) - 1, self.n + step))
            self.show()

    def play(self):
        self._quiet()
        try:
            import pygame
            self._sound = pygame.mixer.Sound(self.file(self.n))
            self._sound.play()
        except Exception as error:
            self.told.configure(text=f"It can't be played: {error}")

    def _quiet(self):
        if self._sound is not None:
            try:
                self._sound.stop()
            except Exception:
                pass
            self._sound = None

    def open_folder(self):
        os.makedirs(self.folder, exist_ok=True)
        os.startfile(self.folder)

    def _tick(self):
        if not self.win.winfo_exists():
            return
        self.level.configure(value=self.recorder.level if self.recorder.recording else 0)
        self.win.after(TICK, self._tick)

    def close(self):
        if self.recorder.recording:
            self.recorder.stop()
        self._quiet()
        self.win.destroy()
