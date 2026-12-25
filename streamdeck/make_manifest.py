"""Write com.musicplayer.streamhelper.sdPlugin/manifest.json (run again after changing an action here)."""

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
VERSION = "1.4.0.0"
PREFIX = "com.musicplayer.streamhelper."
KEYS = [
    ("command", "Command", "Runs one of your commands, as if you typed it in chat (such as !clip or !so)."),
    ("shield", "Shield", "Closes your Twitch chat the way you set it up on Twitch, and opens it again. Red while on."),
    ("pause", "Pause Everything", "Pauses Stream helper's commands, timers and rewards, and starts them again. Red while paused."),
    ("skipread", "Skip What Is Read", "Skips the message that's read aloud now. Hold the key: stop all reading."),
    ("ads", "Ads", "Shows when the next ad comes. Press: snooze it, or run an ad (choose in the settings)."),
    ("marker", "Stream Marker", "Puts a marker in the recording of your stream, to find this moment later."),
    ("reward", "Reward On/Off", "Turns one of your rewards on or off on Twitch."),
    ("timer", "Timer On/Off", "Turns one of your timers on or off, and shows when it's sent next."),
    ("replay", "Replay Alert", "Plays the last alert again in OBS: the last one, or the last of one kind."),
    ("chatobs", "Chat in OBS", "Shows or hides your chat on stream."),
    ("break", "Break", "Starts a break with a countdown in OBS, and ends it again. Shows the time left."),
    ("soon", "Starting Soon", "Starts “Starting soon” with the music you chose last, and ends it again. Shows the time left."),
    ("requests", "Song Requests", "Pauses song requests (!sr) and opens them again. Red while paused."),
    ("credits", "Roll the Credits", "Rolls the credits of your stream in OBS: the songs, and who followed, subbed and raided."),
    ("screenshot", "Screenshot", "Takes a screenshot of the scene that's on in OBS. Kept in Stream helper › Screenshots."),
    ("vcam", "Virtual Camera", "Turns the virtual camera of OBS on or off. Green while it's on."),
    ("ready", "Ready?", "Checks if everything is ready to go live. Green: ready; yellow: something to look at; red: a problem. Press: open the check."),
    ("nextclip", "Next Clip", "During a break or Starting soon: skips to the next clip of your channel in OBS. Shows the clip that plays."),
]
DIALS = [
    ("chatdial", "Chat Dial", "Turn through the latest chat messages. Press: show that one on stream. Hold the screen: take it off.",
     {"Rotate": "Scroll through chat", "Push": "Show it on stream", "Touch": "Show it on stream", "LongTouch": "Take it off"}),
    ("eventsdial", "Events Dial", "Turn through follows, subs, Bits and raids. Press: play that alert again. Tap: thank them in chat.",
     {"Rotate": "Scroll through events", "Push": "Play the alert again", "Touch": "Thank them in chat", "LongTouch": "Thank them in chat"}),
    ("readdial", "Read Aloud Dial", "Turn: the volume of what's read aloud. Press: skip it. Hold the screen: stop all reading.",
     {"Rotate": "Volume", "Push": "Skip it", "Touch": "Skip it", "LongTouch": "Stop all reading"}),
]


def main():
    actions = [{"UUID": PREFIX + kind, "Name": name, "Tooltip": tip, "Icon": f"imgs/action-{kind}", "Controllers": ["Keypad"],
                "States": [{"Image": f"imgs/key-{kind}", "ShowTitle": False}]} for kind, name, tip in KEYS]
    actions += [{"UUID": PREFIX + kind, "Name": name, "Tooltip": tip, "Icon": f"imgs/action-{kind}", "Controllers": ["Encoder"],
                 "Encoder": {"layout": "layouts/strip.json", "TriggerDescription": what},
                 "States": [{"Image": f"imgs/key-{kind}", "ShowTitle": False}]} for kind, name, tip, what in DIALS]
    manifest = {
        "SDKVersion": 2, "UUID": PREFIX.rstrip("."), "Name": "Stream helper", "Version": VERSION, "Author": "Music Player",
        "Description": "Keys and dials for your stream, with the plugin Stream helper of the Music Player app: your commands, Shield, "
                       "ads, stream markers, rewards and timers on or off, alerts again, your chat on stream, Break, Starting soon, song requests and the credits. "
                       "Needs the app to be running with Settings › Allow Stream Deck control turned on.",
        "Icon": "imgs/plugin-icon", "Category": "Stream helper", "CategoryIcon": "imgs/category-icon",
        "CodePath": "plugin/index.html", "PropertyInspectorPath": "pi/index.html",
        "OS": [{"Platform": "windows", "MinimumVersion": "10"}], "Software": {"MinimumVersion": "6.4"}, "Actions": actions,
    }
    with open(os.path.join(HERE, "com.musicplayer.streamhelper.sdPlugin", "manifest.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
        f.write("\n")


if __name__ == "__main__":
    main()
