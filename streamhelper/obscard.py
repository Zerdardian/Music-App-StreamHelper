"""The actions in OBS on a card of the editor (see editor.Card, which has these as a part). OBS overlay does them: see its
effects.py."""

import tkinter as tk
from tkinter import ttk


OBS = ("effect", "source", "filter", "scene", "media", "text", "mute", "replay", "marker", "picture", "place", "strength", "screenshot")
PICTURE_KINDS = ("image_source",)
PICTURE_TO = {"file": "One picture…", "folder": "One at random from a folder…", "just": "The screenshot just taken",
              "last": "The last screenshot", "random": "A random screenshot of this stream"}
SPOTS = {"middle": "The middle", "tl": "Top left", "tr": "Top right", "bl": "Bottom left", "br": "Bottom right", "own": "Where I put it"}
SIZES = {0.5: "Half as big", 0.75: "A bit smaller", 1.0: "As it is", 1.5: "1.5 times as big", 2.0: "Twice as big", 3.0: "Three times as big"}
OVER = {0: "At once", 1: "Over 1 second", 2: "Over 2 seconds", 3: "Over 3 seconds", 5: "Over 5 seconds", 10: "Over 10 seconds"}
MAP = (192, 108)                    # pixels of the little canvas of “move a source”
BOX = 0.25                          # how wide a source is drawn there (of the canvas), at “As it is”
MARGIN = 0.03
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
    if action["do"] in ("effect", "source", "filter", "media", "text", "mute", "picture", "place", "strength") and not action["source"]:
        return "Choose what in OBS it's about, or take that out with ✕."
    if action["do"] in ("filter", "strength") and not action["filter"]:
        return "Choose the filter, or take that out with ✕."
    if action["do"] == "strength" and not action["setting"]:
        return "Choose which number of the filter changes, or take that out with ✕."
    if action["do"] == "picture" and action["to"] in ("file", "folder") and not action[action["to"]]:
        return "Choose the picture (or the folder), or take that out with ✕."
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

    def _pick(self, parent, text, choices, now, width, changed=None, unknown=None):
        from .editor import Choice
        if text:
            self._label(parent, text).pack(side="left", padx=(0, 6))
        choice = Choice(parent, choices, now, width, changed, unknown=unknown or (lambda value: value or "Choose…"))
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

    def _where(self, row, kinds=None):
        """In which scene, and which source in it."""
        action = self.action
        scene = self._pick(row, "In", self._scenes(), action["scene"], 22)
        source = self._pick(self._row(), "Source", self._sources(kinds), action["source"], 34)
        return scene, source

    # ------------------------------------------------------------ the kinds
    def _effect(self):
        look = self._top(LOOKS, self.action["look"], 18)
        scene, source = self._where(self._row())
        seconds = self._seconds(self._row(), self.action["seconds"])
        self._note("Then it goes back as it was by itself.").pack(anchor="w", pady=(4, 0))
        self._obs_note()
        self.get = lambda: {"do": "effect", "look": look.value, "scene": scene.value, "source": source.value, "seconds": seconds.value}

    def _source(self):
        show = self._top({True: "Show it", False: "Hide it", "toggle": "Toggle it"}, self.action["show"], 10)
        scene, source = self._where(self._row())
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
        scene, source = self._where(self._row(), MEDIA_KINDS)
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


    # ------------------------------------------------------------ new in 1.11.0
    def _tick(self, text, now):
        c, var = self.editor.colors, tk.BooleanVar(self.editor.win, now)
        style = "Card.TCheckbutton" if self.bg == c["PANEL"] else "TCheckbutton"
        ttk.Style(self.editor.win).configure("Card.TCheckbutton", background=c["PANEL"])
        ttk.Style(self.editor.win).map("Card.TCheckbutton", background=[("active", c["PANEL"])])
        ttk.Checkbutton(self.page, text=text, variable=var, takefocus=0, style=style).pack(anchor="w", pady=(6, 0))
        return var

    def _picture(self):
        action = dict(self.action)
        source = self._pick(self._row(), "The picture", self._sources(PICTURE_KINDS), action["source"], 30)
        row = self._row()
        to = self._pick(row, "To", PICTURE_TO, action["to"], 30, lambda: show())
        choose = ttk.Button(row, text="Choose…", takefocus=0, command=lambda: pick())
        chosen = self._label(self.page, "")
        chosen.pack(anchor="w", pady=(4, 0))
        seconds = self._seconds(self._row(), action["seconds"], never=True)
        self._note("Then the picture from before comes back by itself.").pack(anchor="w", pady=(4, 0))
        self._obs_note()

        def show():
            way = to.value
            if way in ("file", "folder"):
                choose.pack(side="left")
                chosen.configure(text=action[way] or ("No picture chosen yet." if way == "file" else "No folder chosen yet."))
            else:
                choose.pack_forget()
                chosen.configure(text={"just": "Put “OBS: a screenshot” before this.", "last": "The newest of Screenshots (Stream helper).",
                                       "random": "One of this stream (while not live: of the last 20)."}[way])

        def pick():
            from tkinter import filedialog
            if to.value == "file":
                path = filedialog.askopenfilename(parent=self.editor.win, title="A picture",
                                                  filetypes=[("Pictures", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"), ("All files", "*.*")])
            else:
                path = filedialog.askdirectory(parent=self.editor.win, title="A folder with pictures")
            if path:
                action[to.value] = path
                show()
        show()
        self.get = lambda: {"do": "picture", "source": source.value, "to": to.value, "file": action["file"], "folder": action["folder"],
                            "seconds": seconds.value}

    def _place(self):
        from .editor import Choice as Choice_
        action, c = dict(self.action), self.editor.colors
        scene, source = self._where(self._row())
        body = tk.Frame(self.page, bg=self.bg)
        body.pack(fill="x", pady=(8, 0))
        drawing = tk.Canvas(body, width=MAP[0], height=MAP[1], bg=self.field, highlightthickness=1, highlightbackground=c["MUTED"], cursor="fleur")
        drawing.pack(side="left", anchor="n")
        right = tk.Frame(body, bg=self.bg)
        right.pack(side="left", padx=12, anchor="n")
        rows = []
        for text in ("To", "Size", "How"):
            row = tk.Frame(right, bg=self.bg)
            row.pack(anchor="w", pady=(0, 6))
            label = self._label(row, text)
            label.configure(width=5, anchor="w")
            label.pack(side="left")
            rows.append(row)
        spot = Choice_(rows[0], SPOTS, self._spot(action), 16, lambda: to_spot())
        size = Choice_(rows[1], SIZES, float(action["size"]), 16, lambda: to_spot(), unknown=lambda n: f"{float(n):g} times as big")
        glide = Choice_(rows[2], {True: "Glides there", False: "At once"}, bool(action["glide"]), 16)
        for choice in (spot, size, glide):
            choice.pack(side="left")
        tk.Label(right, text="Drag the box, or its corner for the size.", bg=self.bg, fg=c["MUTED"], font=("Segoe UI", 9),
                 wraplength=200, justify="left").pack(anchor="w")
        seconds = self._seconds(self._row(), action["seconds"], never=True)
        self._note("Then it goes back by itself (it glides back if it glided there).").pack(anchor="w", pady=(4, 0))
        self._obs_note()
        held = {}

        def draw():
            drawing.delete("all")
            w, h = MAP
            bw = BOX * action["size"] * w
            bh = bw * 9 / 16
            x, y = action["x"] * w, action["y"] * h
            drawing.create_rectangle(x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2, outline=c["ACCENT"], width=2, fill="", tags="box")
            drawing.create_text(x, y, text=source.get() if source.value else "Source", fill=c["ACCENT"], font=("Segoe UI", 8))
            drawing.create_rectangle(x + bw / 2 - 4, y + bh / 2 - 4, x + bw / 2 + 4, y + bh / 2 + 4, fill=c["ACCENT"], outline="", tags="corner")

        def to_spot():
            action["size"] = float(size.value)
            if spot.value != "own":
                action["x"], action["y"] = self._spot_xy(spot.value, action["size"])
            draw()

        def press(event):
            x, y = action["x"] * MAP[0], action["y"] * MAP[1]
            bw = BOX * action["size"] * MAP[0]
            corner = abs(event.x - (x + bw / 2)) < 8 and abs(event.y - (y + bw * 9 / 32)) < 8
            held.update(corner=corner, at=(event.x, event.y), start=(action["x"], action["y"], action["size"]))

        def drag(event):
            if not held:
                return
            x0, y0, size0 = held["start"]
            if held["corner"]:
                wide = max(8.0, 2 * (event.x - x0 * MAP[0]))
                action["size"] = round(max(0.1, min(5.0, wide / (BOX * MAP[0]))), 2)
                size.refill({**SIZES, action["size"]: f"{action['size']:g} times as big"} if action["size"] not in SIZES else SIZES)
                size.set_value(action["size"])
            else:
                action["x"] = round(max(0.0, min(1.0, x0 + (event.x - held["at"][0]) / MAP[0])), 3)
                action["y"] = round(max(0.0, min(1.0, y0 + (event.y - held["at"][1]) / MAP[1])), 3)
                spot.set_value("own")
            draw()

        drawing.bind("<ButtonPress-1>", press)
        drawing.bind("<B1-Motion>", drag)
        drawing.bind("<ButtonRelease-1>", lambda e: held.clear())
        source.bind("<<ComboboxSelected>>", lambda e: draw(), add="+")
        draw()
        self.get = lambda: {"do": "place", "scene": scene.value, "source": source.value, "x": action["x"], "y": action["y"],
                            "size": action["size"], "glide": glide.value, "seconds": seconds.value}

    @staticmethod
    def _spot_xy(spot, size):
        half_w = half_h = BOX * size / 2          # (of the canvas's width and of its height)
        x = {"tl": half_w + MARGIN, "bl": half_w + MARGIN, "tr": 1 - half_w - MARGIN, "br": 1 - half_w - MARGIN}.get(spot, 0.5)
        y = {"tl": half_h + MARGIN * 16 / 9, "tr": half_h + MARGIN * 16 / 9, "bl": 1 - half_h - MARGIN * 16 / 9, "br": 1 - half_h - MARGIN * 16 / 9}.get(spot, 0.5)
        return round(min(max(x, 0.0), 1.0), 3), round(min(max(y, 0.0), 1.0), 3)

    def _spot(self, action):
        for spot in ("middle", "tl", "tr", "bl", "br"):
            if self._spot_xy(spot, float(action["size"])) == (round(float(action["x"]), 3), round(float(action["y"]), 3)):
                return spot
        return "own"

    def _strength(self):
        action, effects = dict(self.action), self.editor.plugin.effects
        filters, row = self._known()["filters"], self._row()
        source = self._pick(row, "Filter", {name: name for name in sorted(filters, key=str.lower) if filters[name]}, action["source"], 22,
                            lambda: (filter_.refill({name: name for name in filters.get(source.value, [])}), ask()))
        filter_ = self._pick(row, "", {name: name for name in filters.get(action["source"], [])}, action["filter"], 18, lambda: ask())
        row = self._row()
        setting = self._pick(row, "Its", {action["setting"]: action["setting"]} if action["setting"] else {}, action["setting"], 16,
                             lambda: now_text())
        self._label(row, "to").pack(side="left", padx=(0, 6))
        value = self._entry(row, f"{action['value']:g}" if isinstance(action["value"], (int, float)) else str(action["value"]), 8, words=False)
        value.pack(side="left", ipady=3)
        now = self._label(row, "")
        now.pack(side="left", padx=8)
        over = self._pick(self._row(), "Getting there", OVER, action["over"], 16, unknown=lambda n: f"Over {n} seconds")
        seconds = self._seconds(self._row(), action["seconds"], never=True)
        self._note("Then it goes back to how it was, the same way. The list shows the numbers OBS gives for that filter.").pack(anchor="w", pady=(4, 0))
        self._obs_note()
        numbers = {}

        def now_text():
            known = numbers.get(setting.value)
            now.configure(text=f"now {known:g}" if isinstance(known, (int, float)) else "")

        def ask():
            if effects is None or not hasattr(effects, "numbers") or not source.value or not filter_.value:
                return

            def got(found):
                if not now.winfo_exists():
                    return
                numbers.clear()
                numbers.update(found)
                setting.refill({key: key for key in found} if found else {})
                now_text()
            effects.numbers(source.value, filter_.value, got)
        ask()

        def get():
            try:
                number = float(value.get().replace(",", "."))
            except ValueError:
                number = action["value"]
            return {"do": "strength", "source": source.value, "filter": filter_.value, "setting": setting.value, "value": number,
                    "over": over.value, "seconds": seconds.value}
        self.get = get

    def _screenshot(self):
        action = self.action
        everything = {"": "The scene that's on", **{name: name for name in self._known()["scenes"]}, **self._sources()}
        source = self._pick(self._row(), "Of", everything, action["source"], 30)
        discord = self._tick("Also post it on Discord, with", action["discord"])
        row = self._row()
        discord_text = self._entry(row, action["discord_text"])
        discord_text.pack(side="left", fill="x", expand=True, ipady=3)
        say = self._tick("Say in chat when it's taken", action["say"])
        row = self._row()
        say_text = self._entry(row, action["say_text"])
        say_text.pack(side="left", fill="x", expand=True, ipady=3)
        self._note("Kept in Screenshots (Stream helper), with who took it and with what. What comes after this can use it: "
                   "“OBS: change a picture” to the screenshot just taken, or an alert with it.").pack(anchor="w", pady=(6, 0))
        self._obs_note()
        self.box = say_text
        self.get = lambda: {"do": "screenshot", "source": source.value, "discord": discord.get(), "discord_text": discord_text.get().strip(),
                            "say": say.get(), "say_text": say_text.get().strip()}
        self.get = lambda: {"do": "screenshot", "source": source.value, "discord": discord.get(), "discord_text": discord_text.get().strip(),
                            "say": say.get(), "say_text": say_text.get().strip()}
