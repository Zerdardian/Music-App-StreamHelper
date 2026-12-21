"""The short sounds that tell the user that somebody needs them (see chatlog.ring). They're made here, the first time that one is needed."""

import array
import math
import os
import wave

RATE = 44100
SOUNDS = {"ding": "Soft ding", "two": "Two notes", "drop": "Drop"}
# (Hz at the start, Hz at the end, when, how long in seconds, how loud)
NOTES = {"ding": ((880, 880, 0, .9, .7), (1760, 1760, 0, .5, .2)), "two": ((659, 659, 0, .5, .6), (988, 988, .14, .8, .6)), "drop": ((1300, 520, 0, .16, .9),)}


def make(key):
    """The samples of one of them."""
    notes = NOTES[key]
    left = [0.0] * int(RATE * max(at + long for _, _, at, long, _ in notes))
    for first, last, at, long, loud in notes:
        turn, whole = 0.0, int(RATE * long)
        for n in range(whole):
            part = n / whole
            turn += (first + (last - first) * part) / RATE
            left[int(RATE * at) + n] += math.sin(turn * 2 * math.pi) * loud * min(1, n / 200) * (1 - part) ** 3
    return array.array("h", (int(max(-1, min(1, value)) * 32000) for value in left))


def sound_file(folder, key):
    """Where it is, or ""."""
    path = os.path.join(folder, f"sound_{key}.wav")
    if key not in NOTES:
        return ""
    if not os.path.isfile(path):
        try:
            os.makedirs(folder, exist_ok=True)
            with wave.open(path, "wb") as file:
                file.setnchannels(1)
                file.setsampwidth(2)
                file.setframerate(RATE)
                file.writeframes(make(key).tobytes())
        except OSError:
            return ""
    return path
