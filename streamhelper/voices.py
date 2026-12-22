"""The voices of Windows, through one PowerShell that keeps running while it's needed.

It answers each line {"voice", "text", "rate", "file"} with "done<tab>file" or "failed<tab>why", and the file is a WAV."""

import json
import os
import queue
import subprocess
import threading

SCRIPT = r"""$ErrorActionPreference = "Stop"
[Console]::InputEncoding = [Text.Encoding]::UTF8
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait-Op($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $null = $t.Wait(-1); $t.Result }
$synth = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
foreach ($v in [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices) { "voice`t$($v.Id)`t$($v.DisplayName)`t$($v.Language)`t$($v.Gender)" }
"ready"
while ($true) {
  $line = [Console]::In.ReadLine()
  if ($null -eq $line) { break }
  try {
    $job = $line | ConvertFrom-Json
    $voice = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.Id -eq $job.voice } | Select-Object -First 1
    if ($voice) { $synth.Voice = $voice }
    $synth.Options.SpeakingRate = [double]$job.rate
    $stream = Wait-Op ($synth.SynthesizeTextToStreamAsync([string]$job.text)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
    $reader = New-Object Windows.Storage.Streams.DataReader($stream.GetInputStreamAt(0))
    $null = Wait-Op ($reader.LoadAsync([uint32]$stream.Size)) ([uint32])
    $bytes = New-Object byte[] ([int]$stream.Size)
    $reader.ReadBytes($bytes)
    [IO.File]::WriteAllBytes([string]$job.file, $bytes)
    "done`t$($job.file)"
  } catch { "failed`t$($_.Exception.Message -replace '\s+', ' ')" }
}
"""
HIDDEN = 0x08000000             # no window


class Voices:
    """voices: [{"id", "name", "language" ("en-GB"), "gender"}] once it's ready. Everything it tells comes through poll()."""

    def __init__(self, folder):
        self.folder = folder
        self.voices, self.ready, self.problem = [], False, ""
        self._process, self._said = None, queue.Queue()
        self._waiting = []              # [done(file or None, why)] in the order they were asked

    @property
    def started(self):
        return self._process is not None

    def start(self):
        if self._process is not None:
            return
        try:
            os.makedirs(self.folder, exist_ok=True)
            script = os.path.join(self.folder, "voices.ps1")
            with open(script, "w", encoding="utf-8-sig") as f:
                f.write(SCRIPT)
            self._process = subprocess.Popen(
                ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", script],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                errors="replace", creationflags=HIDDEN, bufsize=1)
        except (OSError, ValueError) as error:
            self.problem = f"The voices of Windows can't start: {error}"
            return
        threading.Thread(target=self._read, args=(self._process,), daemon=True, name="streamhelper-voices").start()

    def _read(self, process):
        for line in process.stdout:
            self._said.put(line.rstrip("\r\n"))
        self._said.put(None)

    def poll(self):
        """On the app's thread: handle what it said. True while it's still busy."""
        while True:
            try:
                line = self._said.get_nowait()
            except queue.Empty:
                break
            if line is None:
                self._ended()
                continue
            kind, _, rest = line.partition("\t")
            if kind == "voice":
                parts = rest.split("\t")
                if len(parts) >= 4:
                    self.voices.append({"id": parts[0], "name": parts[1].replace("Microsoft ", "").split(" - ")[0], "language": parts[2], "gender": parts[3]})
            elif kind == "ready":
                self.ready = True
            elif kind in ("done", "failed") and self._waiting:
                done = self._waiting.pop(0)
                done(rest if kind == "done" else None, "" if kind == "done" else rest)
        return bool(self._waiting) or self._process is not None and not self.ready

    def _ended(self):
        if not self.ready:
            self.problem = "The voices of Windows didn't start."
        self._process = None
        self.ready = False
        for done in self._waiting:
            done(None, "The voices stopped.")
        self._waiting = []

    def make(self, voice, text, rate, file, done):
        """done(file, "") or done(None, why), from poll."""
        if self._process is None:
            self.start()
        if self._process is None:
            done(None, self.problem)
            return
        try:
            self._process.stdin.write(json.dumps({"voice": voice, "text": text, "rate": rate, "file": file}) + "\n")
            self._process.stdin.flush()
        except (OSError, ValueError):
            done(None, "The voices stopped.")
            return
        self._waiting.append(done)

    def find(self, vid):
        return next((one for one in self.voices if one["id"] == vid), None)

    def close(self):
        process, self._process = self._process, None
        if process is not None:
            try:
                process.stdin.close()
                process.wait(2)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                process.kill()
