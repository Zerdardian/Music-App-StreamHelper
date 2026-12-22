"""The window More voices…: Piper's voices to download, by language (see piper.py)."""

import tkinter as tk
import webbrowser
from tkinter import ttk

from .piper import FILES, QUALITY

COLUMNS = (("name", "Voice", 150), ("country", "Country", 150), ("quality", "Quality", 90), ("size", "Size", 80), ("state", "", 110))
TICK = 250


def size_of(voice):
    return sum((about or {}).get("size_bytes", 0) for path, about in (voice.get("files") or {}).items() if path.endswith(".onnx"))


class MoreVoices:
    def __init__(self, page, parent):
        self.page, self.reader, self.colors = page, page.reader, page.colors
        self.catalogue, self.chosen = [], None
        win = self.win = tk.Toplevel(parent)
        win.title("More voices")
        win.configure(bg=self.colors["BG"])
        win.geometry("700x520")
        win.minsize(560, 380)
        body = ttk.Frame(win, padding=18)
        body.pack(fill="both", expand=True)
        top = ttk.Frame(body)
        top.pack(fill="x")
        ttk.Label(top, text="Language").pack(side="left")
        self.language = ttk.Combobox(top, state="readonly", width=24)
        self.language.pack(side="left", padx=8)
        self.language.bind("<<ComboboxSelected>>", lambda e: self.fill())
        self.search = tk.StringVar(win)
        self.search.trace_add("write", lambda *a: self.fill())
        ttk.Entry(top, textvariable=self.search, width=20).pack(side="right")
        ttk.Label(top, text="Search").pack(side="right", padx=8)
        self.table = ttk.Treeview(body, columns=[key for key, _, _ in COLUMNS], show="headings", selectmode="browse", height=12)
        for key, text, width in COLUMNS:
            self.table.heading(key, text=text, anchor="w")
            self.table.column(key, width=width, anchor="w", stretch=key == "name")
        self.table.pack(fill="both", expand=True, pady=(12, 0))
        self.table.bind("<<TreeviewSelect>>", lambda e: self.show_buttons())
        self.table.bind("<Double-1>", lambda e: self.get())
        low = ttk.Frame(body)
        low.pack(fill="x", pady=(10, 0))
        self.get_button = ttk.Button(low, text="Download", style="Accent.TButton", takefocus=0, command=self.get)
        self.get_button.pack(side="left")
        self.listen = ttk.Button(low, text="Listen", takefocus=0, command=self._listen)
        self.listen.pack(side="left", padx=(8, 0))
        self.remove = ttk.Button(low, text="Remove", takefocus=0, command=self._remove)
        self.remove.pack(side="left", padx=(8, 0))
        self.card = ttk.Button(low, text="About the voice…", takefocus=0, command=self._card)
        self.card.pack(side="left", padx=(8, 0))
        self.stop = ttk.Button(low, text="Stop", takefocus=0, command=self.reader.voices.piper.stop_downloads)
        self.bar = ttk.Progressbar(body, maximum=1.0)
        self.told = ttk.Label(body, style="Muted.TLabel", wraplength=640, justify="left",
                              text="Looking for the voices…")
        self.told.pack(anchor="w", pady=(8, 0))
        ttk.Label(body, style="Muted.TLabel", wraplength=640, justify="left",
                  text="The voices come from Piper (made by Michael Hansen and others). Piper itself, 22 MB, comes with the first one. "
                       "Each voice has its own licence: see About the voice….").pack(anchor="w", pady=(6, 0))
        self.show_buttons()
        self.reader.catalogue(self._got)
        self._tick()

    def _got(self, voices, why):
        if not self.win.winfo_exists():
            return
        if voices is None:
            self.told.configure(text=why)
            return
        self.catalogue = voices
        names = sorted({self._language(one) for one in voices})
        self.language.configure(values=names)
        have = {one["language"].split("-")[0] for one in self.reader.voices.voices}
        first = next((self._language(one) for one in voices if one["language"].get("family") == "nl"), None) if "nl" in have else None
        self.language.set(first or ("English" if "English" in names else names[0] if names else ""))
        self.told.configure(text="")
        self.fill()

    @staticmethod
    def _language(voice):
        return (voice.get("language") or {}).get("name_english") or "?"

    def _shown(self):
        language, search = self.language.get(), self.search.get().casefold().strip()
        return [one for one in self.catalogue if (search or self._language(one) == language) and
                (not search or search in f"{one['name']} {self._language(one)} {one['language'].get('country_english', '')}".casefold())]

    def fill(self):
        table, have = self.table, self.reader.rule("piper")
        table.delete(*table.get_children())
        for one in sorted(self._shown(), key=lambda one: (one["name"], one["quality"])):
            job = self.reader.voices.piper.jobs.get(one["key"])
            state = "✓ Added" if one["key"] in have else "Downloading…" if job else ""
            table.insert("", "end", iid=one["key"], values=(one["name"].replace("_", " ").title(), one["language"].get("country_english", ""),
                                                              QUALITY.get(one["quality"], one["quality"]), f"{size_of(one) / 1e6:.0f} MB", state))
        self.show_buttons()

    def _voice(self):
        chosen = self.table.selection()
        return next((one for one in self.catalogue if chosen and one["key"] == chosen[0]), None)

    def show_buttons(self):
        voice = self._voice()
        added = voice is not None and voice["key"] in self.reader.rule("piper")
        busy = bool(self.reader.voices.piper.jobs)
        self.get_button.state(["!disabled" if voice is not None and not added and not busy else "disabled"])
        for button in (self.listen, self.remove):
            button.state(["!disabled" if added else "disabled"])
        self.card.state(["!disabled" if voice is not None else "disabled"])

    def get(self):
        voice = self._voice()
        if voice is None or voice["key"] in self.reader.rule("piper") or self.reader.voices.piper.jobs:
            return
        self.reader.download(voice, lambda why, voice=voice: self._done(voice, why))
        self.told.configure(text="")
        self.bar.pack(fill="x", pady=(10, 0), before=self.told)
        self.stop.pack(side="right")
        self.fill()

    def _done(self, voice, why):
        if not self.win.winfo_exists():
            return
        self.bar.pack_forget()
        self.stop.pack_forget()
        self.told.configure(text=why or f"{voice['name'].replace('_', ' ').title()} is added: it's in the list on the tab Read aloud.")
        self.fill()
        self.page.voices_changed()

    def _tick(self):
        if not self.win.winfo_exists():
            return
        job = next(iter(self.reader.voices.piper.jobs.values()), None)
        if job is not None:
            self.bar.configure(value=job["done"] / job["size"] if job["size"] else 0)
            self.told.configure(text=f"Downloading {job['what']}: {job['done'] / 1e6:.0f} of {job['size'] / 1e6:.0f} MB")
        self.win.after(TICK, self._tick)

    def _listen(self):
        voice = self._voice()
        if voice is not None:
            self.reader.listen("piper:" + voice["key"])

    def _remove(self):
        voice = self._voice()
        if voice is not None:
            self.reader.remove_voice("piper:" + voice["key"])
            self.fill()
            self.page.voices_changed()

    def _card(self):
        voice = self._voice()
        card = next((path for path in (voice or {}).get("files") or {} if path.endswith("MODEL_CARD")), None)
        if card:
            webbrowser.open(FILES.replace("/resolve/", "/blob/") + card)
