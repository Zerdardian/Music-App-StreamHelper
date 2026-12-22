"""The actions about the chat on stream on a card of the editor (see editor.Card, which has these as a part). chatlog.py does them."""

from .chatlog import MARKS

MESSAGES = {"text": "What they typed", "next": "Their next message in chat", "reply": "The message they reply to"}
STAYS = {10: "10 seconds", 20: "20 seconds", 30: "30 seconds", 60: "60 seconds", 120: "2 minutes", 300: "5 minutes", 600: "10 minutes"}
SHOWS = {"toggle": "The other way round", True: "Show it", False: "Hide it"}


class ChatCard:
    """(A part of editor.Card.)"""

    def _chat_note(self, text=""):
        if self.editor.plugin.chat_log.obs is None:
            text = "Turn on the plugin OBS overlay (1.6.0 or newer) to have the chat on stream."
        if text:
            self._note(text).pack(anchor="w", pady=(6, 0))

    def _chat_message(self, colors):
        action, kind = self.action, self.action["do"]
        message = self._mod_choice("Message", MESSAGES, action["message"])
        color = self._mod_choice("Colour", MARKS, action["color"]) if colors else None
        stays = self._mod_choice("Stays", STAYS, action["seconds"])
        say = self._mod_tick("Also in Twitch's chat, said by my bot", action["say"])
        allow = self._mod_tick("Wait until I allow it", action["allow"])
        self._chat_note("What they typed is what comes after a command, or what they type with a reward. AutoMod and your own rules look at it first: if it isn't "
                        "allowed, it isn't shown and points go back. With “The message they reply to”, a mod can reply to a message in chat with the "
                        "command to show that message.")
        self.get = lambda: {"do": kind, "message": message.value, **({"color": color.value} if color is not None else {}), "seconds": stays.value,
                            "say": bool(say.get()), "allow": bool(allow.get())}

    def _chat_mark(self):
        self._chat_message(True)

    def _chat_one(self):
        self._chat_message(False)

    def _chat_ask(self):
        self._note("What they typed after the command or with the reward goes in the tool Questions. AutoMod and your own rules look at it first. If it isn't allowed, or "
                   "questions are closed, points go back.").pack(anchor="w", pady=(6, 0))
        self.get = lambda: {"do": "chat_ask"}

    def _chat_show(self):
        show = self._mod_choice("The chat on stream", SHOWS, self.action["show"])
        seconds = self._mod_choice("Goes back after", {0: "It stays so", **STAYS}, self.action["seconds"])
        self._chat_note()
        self.get = lambda: {"do": "chat_show", "show": show.value, "seconds": seconds.value}

    def _read(self):
        from .editor import Choice
        reader, action = self.editor.plugin.read_aloud, self.action
        voices = {"": "The usual voice", **{one["id"]: one["name"] for one in reader.voices.voices}}
        voice = Choice(self.head, voices, action["voice"], 18, unknown=lambda v: "A voice that's gone")
        voice.pack(side="right", padx=8)
        row = self._row()
        box = self._entry(row, action["text"])
        box.pack(side="left", fill="x", expand=True, ipady=3)
        self._note("What's read: {text} is what they typed after the command, or with the reward; {message} what they said with Bits or a resub. "
                   "Refused by AutoMod or your rules? Then nothing is read, and channel points go back. The voices and rules are on the page Chat, "
                   "under Read aloud.").pack(anchor="w", pady=(6, 0))
        if not reader.voices.ready:
            reader.when_ready(lambda: voice.winfo_exists() and voice.refill({"": "The usual voice", **{one["id"]: one["name"] for one in reader.voices.voices}}))
        self.box, self.get = box, lambda: {"do": "read", "text": " ".join(box.get().split()) or "{text}", "voice": voice.value}

