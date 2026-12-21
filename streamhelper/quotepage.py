"""The tab Quotes on the page Commands (see quotes.py)."""

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from .commands import WHO
from .editor import Choice
from .streamcommands import day
from .table import Table

COLOR = "#e0b040"
BIGGEST = 2_000_000             # bytes of a file with quotes


class QuotesPart:
    """The parts that settings.py shows while that tab is chosen: buttons (above the list), table and low (below it)."""

    def __init__(self, pages, page, buttons, low):
        self.pages, self.plugin, self.quotes, self.win = pages, pages.plugin, pages.plugin.quotes, pages.win
        self.buttons = ttk.Frame(buttons)
        ttk.Button(self.buttons, text="Add a quote", style="Accent.TButton", takefocus=0, command=self._add).pack(side="left")
        ttk.Button(self.buttons, text="Import…", takefocus=0, command=self._import).pack(side="left", padx=8)
        self.table = Table(pages.colors, page, [("", 52), ("", 0)], 120, lambda n: None, self._open, self._remove,
                           "No quotes yet. Add one here, or type !quote add and what was said in chat.", high=46)
        self.low = ttk.Frame(low)
        for column in (0, 1):
            self.low.columnconfigure(column, weight=1, uniform="half")
        left, right = ttk.Frame(self.low), ttk.Frame(self.low)
        left.grid(row=0, column=0, sticky="nw")
        right.grid(row=0, column=1, sticky="new")
        pages._head(left, "IN CHAT")
        self.how = pages._note(left, "", width=290)
        pages._head(right, "WHO CAN ADD THEM")
        self.whos = {}
        for what in ("adds", "deletes"):
            row = ttk.Frame(right)
            row.pack(fill="x", pady=(0, 6))
            label = ttk.Label(row)
            label.pack(side="left")
            box = Choice(row, WHO, self.quotes.who(what), 16, lambda what=what: self.quotes.change_who(what, self.whos[what][1].value))
            box.pack(side="right")
            self.whos[what] = label, box
        pages._note(right, "The game and the day are added by themselves.", 2, width=290)

    def fill(self, typed):
        name = self.plugin.ours.name("quote")
        self.how.configure(text=f"{name} says one of them, {name} 12 that one, and {name} mouse one with that word.\n\n"
                                "Also as the word {quote}, so a timer or a text in OBS can say one of them.")
        for (label, box), text in zip(self.whos.values(), (f"Add with {name} add", f"Take one away with {name} delete")):
            label.configure(text=text)
            now = self.quotes.who("adds" if box is self.whos["adds"][1] else "deletes")
            if box.value != now and now in box.choices:
                box.current(box.choices.index(now))
        self.table.fill([{"id": one["n"], "on": True, "tick": False, "color": COLOR, "cells": [
            f"#{one['n']}", (f"“{one['text']}”", " · ".join(filter(None, (
                one["game"], day(one["at"]) if one["at"] else "", f"added by {one['by']}" if one["by"] else "from a file"))))]}
            for one in reversed(self.quotes.all) if typed in f"#{one['n']} {one['text']} {one['game']} {one['by']}".casefold()])

    def _add(self):
        text = simpledialog.askstring("Add a quote", "What was said:" + " " * 60, parent=self.win)
        if text and text.strip() and self.quotes.add(text, "you") is None:
            messagebox.showinfo("Add a quote", "There are too many quotes.", parent=self.win)

    def _open(self, n):
        one = self.quotes.get(n)
        text = one and simpledialog.askstring("Change a quote", f"What was said (#{n}):" + " " * 50, parent=self.win, initialvalue=one["text"])
        if text:
            self.quotes.change(n, text)

    def _remove(self, n):
        one = self.quotes.get(n)
        if one is not None and messagebox.askyesno("Remove", f"Remove quote #{n}?\n\n“{one['text']}”", parent=self.win):
            self.quotes.remove(n)

    def _import(self):
        file = filedialog.askopenfilename(parent=self.win, title="A text file with a quote on each line", filetypes=[("Text or CSV", "*.txt *.csv *.tsv"), ("All files", "*.*")])
        if file:
            self.import_file(file)

    def import_file(self, file):
        try:
            with open(file, "rb") as f:
                data = f.read(BIGGEST)
        except OSError as exc:
            messagebox.showinfo("Import", f"That file can't be read: {exc.strerror}", parent=self.win)
            return
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", "replace")
        n = self.quotes.import_lines(text)
        messagebox.showinfo("Import", f"{n} quote{'s' * (n != 1)} added." if n else "There are no new quotes in that file.", parent=self.win)
