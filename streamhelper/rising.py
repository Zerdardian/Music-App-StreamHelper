"""Rewards for channel points that cost more each time they're used, and go back to their normal price later.

settings["rising"] is {the id of a reward: {"add" (how much), "percent" (is that a percentage of the price?), "top" (the most it can
cost, 0: no limit), "back" (minutes after the last use that it goes back; 0: only with a new stream)}}. While it's more expensive
there are also "base" (the normal price), "now" (what we made of it) and "at" (when it was last used, time.time(); 0: go back as soon
as that's possible). The price itself is where it always is: with the reward, also for one of the Twitch plugin or Sound effects.
Is that not "now" any more, then the user changed it, there or on Twitch: so that's the normal price then.
"""

import time

MOST = 1_000_000                # what Twitch allows
BACK = {0: "With a new stream", 5: "5 minutes after the last", 10: "10 minutes after the last", 30: "30 minutes after the last",
        60: "1 hour after the last"}


def next_price(rise, price):
    more = max(1, round(price * rise["add"] / 100)) if rise["percent"] else rise["add"]
    return max(price, min(price + more, rise["top"] or MOST, MOST))


def about(rise, price):
    """The first prices, for the window: "500, 550, 600…"."""
    them = [price]
    while len(them) < 4 and next_price(rise, them[-1]) != them[-1]:
        them.append(next_price(rise, them[-1]))
    return ", ".join(map(str, them)) + ("…" if next_price(rise, them[-1]) != them[-1] else "")


class Rising:
    def __init__(self, rewards):
        self.rewards, self.plugin = rewards, rewards.plugin

    @property
    def all(self):
        return self.plugin.settings["rising"]

    def of(self, iid):
        return self.all.get(iid)

    def is_up(self, one):
        rise = self.of(one["id"])
        return bool(rise) and "base" in rise and rise["now"] == one["price"] != rise["base"]

    def normal(self, one):
        """What it costs when nobody used it yet."""
        return self.of(one["id"])["base"] if self.is_up(one) else one["price"]

    def choose(self, one, price, rise):
        """From its window: its normal price, and add, percent, top and back, or None if it always costs the same. Returns what it has
        to cost now."""
        before = self.of(one["id"])
        if rise is None:
            self.all.pop(one["id"], None)
            return price
        keeps = self.is_up(one) and before["base"] == price and one["price"] <= (rise["top"] or MOST)
        self.all[one["id"]] = {**rise, **({key: before[key] for key in ("base", "now", "at")} if keeps else {})}
        return before["now"] if keeps else price

    def forget(self, iid):
        self.all.pop(iid, None)

    def used(self, iid):
        """It worked: the next one is more expensive. Returns by how much."""
        rise, one = self.of(iid), self.rewards.get(iid)
        if not rise or one is None or one["bits"]:
            return 0
        price, before = next_price(rise, one["price"]), one["price"]
        rise.update(base=self.normal(one), now=price, at=time.time())
        self._set(one, price)
        return price - before

    def undo(self, iid, more):
        """That use doesn't count after all: the points were given back."""
        one = self.rewards.get(iid)
        if more and one is not None and self.is_up(one):
            rise = self.of(iid)
            rise["now"] = price = max(rise["base"], one["price"] - more)
            self._set(one, price)

    def new_stream(self):
        for rise in self.all.values():
            if "base" in rise:
                rise["at"] = 0

    def look_again(self, everything=False):
        """Do some go back? (Every second. Is the plugin that has it off, then it's tried again later.)"""
        for iid, rise in list(self.all.items()):
            if "base" not in rise or not everything and rise["at"] and (not rise["back"] or time.time() - rise["at"] < rise["back"] * 60):
                continue
            one = self.rewards.get(iid)
            if one is not None:
                price = self.normal(one)
                for key in ("base", "now", "at"):
                    del rise[key]
                self._set(one, price)

    def _set(self, one, price):
        if price != one["price"]:
            if "owner" in one:
                self.rewards.owner(one["owner"]).change_reward(one["key"], price=price)
            else:
                one.update(price=price, changed=True)
                self.rewards.sync(one["id"])
        self.plugin.changed()
