"""The emote wall: the emotes of chat over the whole screen, in the OBS overlay's own source for it (its wall.py, at /chat/wall). A burst:
when many viewers use the same emote within a few seconds, a combo shows how many: in a corner (or the middle), counting up while more
join, until nobody joined for those seconds (see _count). It's also an action, "Emotes over the screen"
(see actions.py), such as for a reward “Emote rain”.

The settings are in "wall": what's different from RULES. The page is wallpage.py.
"""

import random
import time
from collections import deque

from .emotes import TWITCH
from .words import fill

RULES = {"on": True, "how": "float", "size": "mixed", "stays": 6, "most": 40, "where": "all",
         "burst": True, "burst_from": 6, "burst_within": 10, "combo_where": "bottomleft", "combo_count": True, "once": True, "whose": "everyone", "per_message": 5,
         "scenes_on": False, "scenes": [], "on_break": False}
HOWS = {"float": "Float up", "rain": "Rain", "pile": "Pile up"}
SIZES = {"mixed": "Different ones", "small": "Small", "medium": "Medium", "large": "Large"}
WHERE = {"all": "The whole screen", "left": "The left side", "right": "The right side", "bottom": "The lower half", "top": "The upper half"}
STAYS = {n: f"{n} seconds" for n in (3, 4, 5, 6, 8, 10, 15)}
MOST = {n: str(n) for n in (10, 20, 30, 40, 60)}
FROM = {n: f"{n} viewers" for n in (3, 4, 5, 6, 8, 10, 15, 20)}
WITHIN = {n: f"{n} seconds" for n in (5, 10, 15, 20, 30)}
COMBO_WHERE = {"bottomleft": "Bottom left", "bottomright": "Bottom right", "topleft": "Top left", "topright": "Top right",
               "middle": "In the middle"}
WHOSE = {"everyone": "Everyone", "subs": "Subs, VIPs and mods", "mods": "Mods and VIPs"}
PER_MESSAGE = {n: str(n) for n in (1, 2, 3, 5, 10)}
COUNTS = {n: str(n) for n in (5, 10, 20, 40, 60)}           # of the action
ROLES = {"subs": {"subscriber", "vip", "moderator", "broadcaster"}, "mods": {"vip", "moderator", "broadcaster"}}
WAIT = 1200                     # ms before a message counts: the moderation may take it away first
SPREAD = 2.0                    # seconds over which the emotes of the action come
MOST_KNOWN = 300                # Twitch's emotes that were seen in chat, by name (to find them by name for the action)
SAMPLES = {"Kappa": "25", "LUL": "425618", "HeyGuys": "30259", "VoHiYo": "81274", "SeemsGood": "64138", "<3": "555555584",
           "PogChamp": "305954156", "CoolCat": "58127"}      # Twitch's own: for Try it, and when nothing else is known


def sample(name):
    return {"e": TWITCH.format(SAMPLES[name], "default", "3.0"), "n": name}


class Wall:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self.uses = {}                  # emote name -> deque of (when, who), for a burst
        self._burst_at = {}             # emote name -> when its last burst was
        self.combos = {}                # emote name -> the combo that's going on: {"key", "last", "who", "count"}
        self._number = 0
        self.known = {}                 # emote name -> its picture, of those seen lately (the newest last)
        self._sent = None               # what the source got last: (on, look)

    # ------------------------------------------------------------ the settings
    def rule(self, name):
        return self.plugin.settings["wall"].get(name, RULES[name])

    def change_rule(self, name, value):
        self.plugin.settings["wall"][name] = value
        self.plugin.changed()
        self.to_obs()

    @property
    def obs(self):
        found = self.api.shared("obs", "wall")
        return found if hasattr(found, "throw") else None

    def why_hidden(self):
        """Why the emotes of chat don't come on stream now, or ""."""
        return "it's turned off" if not self.rule("on") else self.hidden()

    def hidden(self):
        """Why nothing is seen now, also of the action, or ""."""
        if not self.rule("on_break") and self.api.on_break is not None:
            return "“Break…” is on"
        now = self.plugin.chat_log.scenes[1]
        if self.rule("scenes_on") and self.rule("scenes") and now and now not in self.rule("scenes"):
            return f"not in the scene {now}"
        return ""

    def scene_hides(self):
        """Is it hidden now only because of the scene? Then only combos are shown (no other emotes)."""
        return self.rule("on") and self.hidden().startswith("not in the scene")

    def to_obs(self):
        """(Every second, and when something changed.)"""
        obs = self.obs
        if obs is None:
            return
        only = self.scene_hides()
        now = (not self.hidden() or only, {**{key: self.rule(key) for key in ("how", "size", "stays", "most", "where")},
                                           "combo": self.rule("combo_where"), "only": "combos" if only else ""})
        if now != self._sent:
            self._sent = now
            obs.set(*now)

    # ------------------------------------------------------------ chat
    def seen(self, row):
        """A message in chat (chatlog.py): a moment later its emotes come, if it's still there."""
        if row["ours"] or row["from"] or row["event"] or not any(piece["type"] == "emote" for piece in row["pieces"]) and not self.plugin.chat_log.emotes.all:
            return
        self.api.after(WAIT, lambda: self._came(row))

    def _came(self, row):
        log = self.plugin.chat_log
        emotes = [part for part in log.emotes.parts(row["pieces"], large=True, moves=True, pictures=True)[0] if "e" in part]
        for one in emotes:
            self._learn(one)
        whose = ROLES.get(self.rule("whose"))
        names = {name.strip().lstrip("@").casefold() for name in log.rule("names")}
        if not emotes or row["gone"] or row["login"].casefold() in names or whose is not None and not row["roles"] & whose:
            return
        obs = self.obs
        hidden = self.why_hidden()
        if obs is None or hidden and not self.scene_hides():
            return
        if not hidden:
            obs.throw(emotes[:self.rule("per_message")])
        if self.rule("burst"):
            self._count(emotes, row["login"])

    def _count(self, emotes, who):
        now, within, least = time.monotonic(), self.rule("burst_within"), self.rule("burst_from")
        once = self.rule("once")
        counting = self.rule("combo_count")
        for one in ({one["n"]: one for one in emotes}.values() if once else emotes):
            going = self.combos.get(one["n"])
            if going is not None and now - going["last"] > within:
                del self.combos[one["n"]]           # (it ended on stream by itself)
                going = None
            if going is not None:                   # one more joins: the number goes up, and it lasts longer
                if once and who in going["who"]:
                    continue
                going["who"].add(who)
                going["count"] += 1
                going["last"] = self._burst_at[one["n"]] = now
                self._combo(one, going)
                continue
            uses = self.uses.setdefault(one["n"], deque(maxlen=200))
            uses.append((now, who))
            while uses and now - uses[0][0] > within:
                uses.popleft()
            count = len({who for _, who in uses}) if once else len(uses)
            if count >= least and now - self._burst_at.get(one["n"], -1e9) > within:
                self._burst_at[one["n"]] = now
                whose = {who for _, who in uses}
                uses.clear()
                if counting:
                    self._number += 1
                    going = self.combos[one["n"]] = {"key": f"c{self._number}", "last": now, "who": whose, "count": count}
                    self._combo(one, going, first=True)
                else:
                    self.obs.throw([one], burst=count)
        if len(self.uses) > 500:
            self.uses = {name: uses for name, uses in self.uses.items() if uses and now - uses[-1][0] <= within}

    def _combo(self, one, going, first=False):
        """To the source: a combo that starts, or its new number (the same key). The OBS overlay before 1.8.0 can't count up: it gets
        only the first."""
        obs = self.obs
        if obs is None:
            return
        try:
            obs.throw([one], burst=going["count"], combo=going["key"], within=self.rule("burst_within"))
        except TypeError:
            if first:
                obs.throw([one], burst=going["count"])

    def _learn(self, one):
        self.known.pop(one["n"], None)
        self.known[one["n"]] = one["e"]
        while len(self.known) > MOST_KNOWN:
            del self.known[next(iter(self.known))]

    # ------------------------------------------------------------ by hand
    def try_it(self):
        """Some of Twitch's own, and a burst. Returns why it can't be seen, or ""."""
        obs = self.obs
        if obs is None:
            return "Turn on the plugin OBS overlay (1.7.0 or newer) first."
        names = list(SAMPLES)
        for n in range(14):
            self.api.after(n * 120, lambda: self.obs is not None and self.obs.throw([sample(random.choice(names))]))
        self._number += 1
        going = {"key": f"c{self._number}", "count": 6}
        for n in range(9):                  # (a combo from 6 to 14, as viewers join)
            self.api.after(2200 + n * 450, lambda n=n: self.obs is not None and self._combo(sample("PogChamp"), {**going, "count": 6 + n}, n == 0))
        why = self.hidden()
        if why and self.scene_hides():
            return f"Only the combo is seen now: {why}."
        if why:
            return f"It isn't seen now: {why}."
        return "" if obs.watched else "Its source isn't in the scene that's open in OBS."

    def find(self, text, pieces=None):
        """The emotes for the action: those named in text, or else those in the message, or else those used lately."""
        log = self.plugin.chat_log
        if text.strip():
            found = []
            for name in text.split():
                if name in self.known:
                    found.append({"e": self.known[name], "n": name})
                elif name in SAMPLES:
                    found.append(sample(name))
                else:
                    found += [part for part in log.emotes.parts([{"type": "text", "text": name}], large=True, moves=True, pictures=True)[0] if "e" in part]
            return found
        if pieces:
            found = [part for part in log.emotes.parts(pieces, large=True, moves=True, pictures=True)[0] if "e" in part]
            if found:
                return found
        lately = list(self.known.items())[-12:]
        return [{"e": link, "n": name} for name, link in lately] or [sample(name) for name in SAMPLES]

    def act(self, action, run):
        """The action "Emotes over the screen"."""
        obs = self.obs
        if obs is None:
            run.told("No emotes: the plugin OBS overlay isn't on, or it's older than 1.7.0.")
            return
        row = self.plugin.chat_log.find(getattr(run, "mid", ""))
        emotes = self.find(fill(action["emotes"], run.values), row["pieces"] if row is not None else None)
        if not emotes:
            run.told("No emotes: none of those names is known.")
            return
        count, how = int(action["count"]), action["how"]
        steps = max(1, min(count, 12))
        for step in range(steps):
            many = count // steps + (step < count % steps)
            self.api.after(int(step * SPREAD * 1000 / steps), lambda many=many: self.obs is not None and self.obs.throw(
                [random.choice(emotes) for _ in range(many)], how=how))
        why = self.hidden()
        run.told(f"{count} emotes over the screen." + (f" Not seen now: {why}." if why else "" if obs.watched else
                                                         " Its source isn't in the scene that's open in OBS."))
