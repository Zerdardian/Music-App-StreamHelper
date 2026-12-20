"""The actions in OBS on a card of the editor (see editor.Card, which has these as a part). OBS overlay does them: see its
effects.py."""

OBS = ("effect", "source", "filter", "scene", "media", "text", "mute", "replay", "marker")
LOOKS = {"shake": "Shake", "zoom": "Zoom in", "flip": "Upside down", "gray": "Black and white", "spin": "Spin", "small": "Very small"}
NOW = ""                            # the scene that's on
SECONDS = (1, 2, 3, 5, 10, 15, 20, 30, 45, 60, 120, 300, 600)
NOTHING = {"scenes": [], "items": {}, "inputs": {}, "filters": {}}
TEXT_KINDS = ("text_gdiplus", "text_ft2_source")
MEDIA_KINDS = ("ffmpeg_source", "vlc_source")


def seconds_text(n):
    return "until it's changed back" if not n else f"{n // 60} minute{'s' * (n >= 120)}" if n >= 60 and not n % 60 else \
        f"{n} second{'s' * (n != 1)}"


def needs_obs(action):
    return action["do"] in OBS


def obs_problem(action):
    """Why it can't stay like this, or ""."""
    if action["do"] in ("effect", "source", "filter", "media", "text", "mute") and not action["source"]:
        return "Choose what in OBS it's about, or take that out with ✕."
    if action["do"] == "filter" and not action["filter"]:
        return "Choose the filter, or take that out with ✕."
    if action["do"] == "scene" and not action["scene"]:
        return "Choose the scene, or take that out with ✕."
    return ""


class ObsCard:
    """(A part of editor.Card.)"""

    def _known(self):
        effects = self.editor.plugin.effects
        return effects.known if effects is not None else NOTHING

    def _obs_note(self):
        effects, label = self.editor.plugin.effects, None
        if effects is None:
            label = self._label(self.page, "Turn on the plugin OBS overlay (1.6.0 or newer) to do things in OBS.")
        elif not effects.connected:
            label = self._label(self.page, "OBS isn't connected. Open OBS: OBS overlay connects with it, with the password on its page Scenes.")
        if label is not None:
            label.configure(wraplength=470 - 45 * self.depth)
            label.pack(anchor="w", pady=(4, 0))

    def _note(self, text):
        label = self._label(self.page, text)
        label.configure(wraplength=470 - 45 * self.depth)
        return label

    def _pick(self, parent, text, choices, now, width, changed=None):
        from .editor import Choice
        if text:
            self._label(parent, text).pack(side="left", padx=(0, 6))
        choice = Choice(parent, choices, now, width, changed, unknown=lambda value: value or "Choose…")
        choice.pack(side="left", padx=(0, 14))
        return choice

    def _top(self, choices, now, width):
        """A list in the head of the card."""
        choice = self._pick(self.head, "", choices, now, width)
        choice.pack_configure(side="right", padx=8)
        return choice

    def _seconds(self, parent, now, text="For", never=False):
        choices = {n: seconds_text(n) for n in ((0,) if never else ()) + SECONDS}
        return self._pick(parent, text, choices, now, 22 if never else 16)

    def _sources(self, kinds=None):
        known, found = self._known(), {}
        for items in known["items"].values():
            for name, kind in items:
                if kinds is None or kind.startswith(kinds):
                    found[name] = name
        if kinds is not None:
            found.update({name: name for name, kind in known["inputs"].items() if kind.startswith(kinds)})
        return dict(sorted(found.items(), key=lambda pair: pair[0].lower()))

    def _scenes(self, now_too=True):
        return {**({NOW: "The scene that's on"} if now_too else {}), **{name: name for name in self._known()["scenes"]}}

    def _place(self, row, kinds=None):
        """In which scene, and which source in it."""
        action = self.action
        scene = self._pick(row, "In", self._scenes(), action["scene"], 22)
        source = self._pick(self._row(), "Source", self._sources(kinds), action["source"], 34)
        return scene, source

    # ------------------------------------------------------------ the kinds
    def _effect(self):
        look = self._top(LOOKS, self.action["look"], 18)
        scene, source = self._place(self._row())
        seconds = self._seconds(self._row(), self.action["seconds"])
        self._note("Then it goes back as it was by itself.").pack(anchor="w", pady=(4, 0))
        self._obs_note()
        self.get = lambda: {"do": "effect", "look": look.value, "scene": scene.value, "source": source.value, "seconds": seconds.value}

    def _source(self):
        show = self._top({True: "Show it", False: "Hide it", "toggle": "Toggle it"}, self.action["show"], 10)
        scene, source = self._place(self._row())
        seconds = self._seconds(self._row(), self.action["seconds"], never=True)
        self._obs_note()
        self.get = lambda: {"do": "source", "scene": scene.value, "source": source.value, "show": show.value, "seconds": seconds.value}

    def _filter(self):
        on = self._top({True: "Turn it on", False: "Turn it off"}, self.action["on"], 12)
        filters, row = self._known()["filters"], self._row()

        def source_changed():
            names = filters.get(source.value, [])
            filter_.refill({name: name for name in names})
        source = self._pick(row, "Of", {name: name for name in sorted(filters, key=str.lower) if filters[name]}, self.action["source"], 24,
                            source_changed)
        filter_ = self._pick(row, "the filter", {name: name for name in filters.get(self.action["source"], [])}, self.action["filter"], 22)
        seconds = self._seconds(self._row(), self.action["seconds"], never=True)
        self._obs_note()
        self.get = lambda: {"do": "filter", "source": source.value, "filter": filter_.value, "on": on.value, "seconds": seconds.value}

    def _scene(self):
        scene = self._pick(self._row(), "Go to", self._scenes(now_too=False), self.action["scene"], 30)
        seconds = self._seconds(self._row(), self.action["seconds"], "And back after", never=True)
        self._note("The music stays as it is, also if that scene has its own.").pack(anchor="w", pady=(4, 0))
        self._obs_note()
        self.get = lambda: {"do": "scene", "scene": scene.value, "seconds": seconds.value}

    def _media(self):
        scene, source = self._place(self._row(), MEDIA_KINDS)
        self._note("It's shown, plays from the start, and is hidden again when it's over.").pack(anchor="w", pady=(4, 0))
        self._obs_note()
        self.get = lambda: {"do": "media", "scene": scene.value, "source": source.value}

    def _text(self):
        source = self._pick(self._row(), "The text", self._sources(TEXT_KINDS), self.action["source"], 30)
        row = self._row()
        self._label(row, "becomes").pack(side="left", padx=(0, 6))
        box = self._entry(row, self.action["text"])
        box.pack(side="left", fill="x", expand=True, ipady=3)
        seconds = self._seconds(self._row(), self.action["seconds"], never=True)
        self._obs_note()
        self.box, self.get = box, lambda: {"do": "text", "source": source.value, "text": box.get().strip(), "seconds": seconds.value}

    def _mute(self):
        known = self._known()
        sounds = {name: name for name, kind in sorted(known["inputs"].items(), key=lambda pair: pair[0].lower()) if not kind.startswith(TEXT_KINDS)}
        source = self._pick(self._row(), "Mute", sounds, self.action["source"], 30)
        seconds = self._seconds(self._row(), self.action["seconds"])
        self._obs_note()
        self.get = lambda: {"do": "mute", "source": source.value, "seconds": seconds.value}

    def _replay(self):
        self._note("Saves the last seconds of your stream as a video. Turn on the Replay Buffer in OBS for this "
                               "(Settings › Output), and start it.").pack(anchor="w", pady=(7, 0))
        self._obs_note()

    def _marker(self):
        row = self._row("Its name")
        box = self._entry(row, self.action["text"])
        box.pack(side="left", fill="x", expand=True, ipady=3)
        self._note("A chapter in the video that OBS records (as Hybrid MP4, OBS 30.2 or newer), to find it back later.").pack(
            anchor="w", pady=(4, 0))
        self._obs_note()
        self.box, self.get = box, lambda: {"do": "marker", "text": box.get().strip()}
