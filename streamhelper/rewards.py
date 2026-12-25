"""All rewards on the channel in one list: the user's own, for channel points or Bits, and those that other plugins make: the Twitch
plugin (a song request, skipping) and Sound effects. Also the Power-ups that the user made on Twitch itself.

An own reward is an item (see actions.py) with "name", "bits" (is it for Bits?), "price", "cooldown" (seconds), "most" (times per
stream, 0: no limit), "about" (what viewers read with it), "asks" (do they type something?), "waits" (it's done when the user says
so) and "changed" (it still has to go to Twitch). Those of the other plugins are kept there (see standard_rewards() of both); only
what else happens after them is ours: settings["after_rewards"], {"twitch:reward:song": an item}. "linked:" and Twitch's id is the
one for a Power-up that was made there.

Twitch has no way to give Bits back. So one for Bits is paused while something that it needs isn't there, and it's always done.
"""

import time

from .actions import Run, every, new_item
from .moderation import SCOPES
from .obscard import needs_obs
from .rising import Rising

FROM = {"twitch": "Songs", "soundeffects": "Sounds", "linked": "From Twitch"}
LONGEST_NAME, LONGEST_ABOUT = 45, 200           # what Twitch allows
MOST_POINTS, LEAST_BITS, MOST_BITS = 1_000_000, 10, 10_000
TYPE = "Type something"         # what Twitch shows above the box, if the user has no text for it
MOST_WAITING = 200
RULES = {"points_live": True, "points_break": True, "points_blocked": True, "bits_live": True, "bits_break": True}


def new_reward(name="", *actions, **values):
    return new_item(**{"name": name, "bits": False, "price": 500, "cooldown": 0, "most": 0, "about": "", "asks": False, "waits": False,
                       "changed": True, "do": list(actions), **values})


def ago(seconds):
    minutes = int(seconds // 60)
    return "just now" if minutes < 1 else f"{minutes} min ago" if minutes < 60 else f"{minutes // 60} hour{'s' * (minutes >= 120)} ago" \
        if minutes < 1440 else f"{minutes // 1440} day{'s' * (minutes >= 2880)} ago"


class Rewards:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self.rising = Rising(self)
        self._closed = None             # which are paused, the last time we looked

    # ------------------------------------------------------------ the list
    @property
    def own(self):
        return self.plugin.settings["rewards"]

    @property
    def after(self):
        return self.plugin.settings["after_rewards"]

    def owner(self, name):
        """The object that a plugin shares, or None while it's off."""
        shared = self.plugin.twitch if name == "twitch" else self.plugin.player
        return shared if hasattr(shared, "standard_rewards") else None

    @property
    def standard(self):
        """Those of the other plugins, as they are now: what standard_rewards() gives, with "id", "owner", "do" and "counter"s."""
        found, twitch = [], self.owner("twitch")
        for name in ("twitch", "soundeffects") if twitch is not None else ():
            owner = self.owner(name)
            for one in owner.standard_rewards() if owner is not None else ():
                found.append(self._with(f"{name}:{one['key']}", {**one, "owner": name}))
        linked = self.player.linked() if self.player is not None else {}
        for one in twitch.others_bits() if twitch is not None else ():
            plays = linked.get(one["id"], "")
            found.append(self._with("linked:" + one["id"], {
                "key": one["id"], "owner": "linked", "name": one["title"], "on": one["on"], "price": one["bits"], "bits": True, "cooldown": None,
                "most": 0, "plays": plays, "title": "Play a sound", "problem": "",
                "about": f"Plays {self.player.plays().get(plays, 'a sound')}" if plays else ""}))
        return found

    def _with(self, iid, one):
        kept = self.after.get(iid) or {}
        return {**new_item(), **{key: kept[key] for key in ("count",) if key in kept}, **one, "id": iid, "do": kept.get("do", [])}

    @property
    def player(self):
        """Sound effects, or None."""
        return self.owner("soundeffects")

    def get(self, iid):
        return self.plugin.item(iid) or next((one for one in self.standard if one["id"] == iid), None)

    # ------------------------------------------------------------ changing them
    def sync(self, *changed):
        """Tell the Twitch plugin."""
        twitch = self.plugin.twitch
        if hasattr(twitch, "standard_rewards"):
            twitch.sync(self.api.id, changed)
            twitch.sync_bits(self.api.id, changed)

    def turn(self, one, on):
        if "owner" in one:
            self.owner(one["owner"]).change_reward(one["key"], on=on)
        else:
            one.update(on=on, changed=True)
            self.sync(one["id"])
        self.plugin.changed()

    def change(self, one, now):
        """One of another plugin, or made on Twitch. now: what was chosen in its window."""
        do, plays, shown = now.pop("do"), now.get("plays"), one        # shown: as it was when its window opened
        if one["owner"] != "linked":
            one = self.get(one["id"]) or one        # (it can have become more expensive while the window was open)
            now["price"] = self.rising.choose(one, now["price"], now.pop("rise", None))
        if one["owner"] == "linked":
            if self.player is not None and plays is not None and plays != one["plays"]:
                self.player.link(one["key"], plays)
        else:
            now = {key: value for key, value in now.items() if value != one.get(key) and (key == "price" or value != shown.get(key))}
            # (only what was changed in the window: what Sound effects changed while it was open stays)
            if now:
                self.owner(one["owner"]).change_reward(one["key"], **now)
        if do or one["id"] in self.after:
            self.after[one["id"]] = {**new_item(id=one["id"]), **self.after.get(one["id"], {}), "do": do}
        if one["owner"] == "linked":
            self.sync()
        self.plugin.changed()

    def keep(self, item):
        """A new one of the user's own, or a changed one. rise: see Rising.choose()."""
        item = {**item, "changed": True}
        if "rise" in item:
            rise = item.pop("rise")
            item["price"] = self.rising.choose(self.plugin.item(item["id"]) or item, item["price"], rise)
        self.plugin.keep("rewards", item)
        self.sync(item["id"])

    def reset(self, one):
        """One of the Twitch plugin, as it was when it was new."""
        owner = self.owner("twitch")
        self.after.pop(one["id"], None)
        self.rising.forget(one["id"])
        owner.change_reward(one["key"], **owner.standard_reward(one["key"]))
        for _, them in owner.text_groups(one["key"]):
            for tid, _ in them:
                owner.change_text(tid, owner.text(tid)["standard"], "", False)
        self.plugin.changed()

    def remove(self, one):
        self.rising.forget(one["id"])
        if "owner" in one:
            self.after.pop(one["id"], None)
            self.owner(one["owner"]).remove_reward(one["key"])
            self.plugin.changed()
        else:
            self.plugin.remove(one)
            self.sync()

    def problem(self, one, name, bits):
        """Why this can't be its name, or "". (Twitch wants them all to be different.)"""
        if not name:
            return "Type a name: it's what viewers see on Twitch."
        twitch = self.owner("twitch")
        full = one.get("full", one["key"]) if "owner" in one else f"{self.api.id}:{one['id']}"
        names = twitch.other_names(full, bits) if twitch is not None else {
            r["name"].casefold() for r in self.own if r["id"] != one["id"] and r["bits"] == bits}
        return f"There's another {'Power-up' if bits else 'reward'} called “{name}”. Choose a different name." if name.casefold() in names else ""

    # ------------------------------------------------------------ for all of them
    def rule(self, name):
        """One of RULES. Sound effects has the same ones for its rewards: they stay the same."""
        player = self.player
        if player is not None and self.plugin.settings["reward_rules"].get(name) != player.rule(name):
            self.plugin.settings["reward_rules"][name] = player.rule(name)
        return self.plugin.settings["reward_rules"].get(name, RULES[name])

    def change_rule(self, name, value):
        self.plugin.settings["reward_rules"][name] = value
        if self.player is not None:
            self.player.change_rules(**{name: value})
        self.plugin.save()
        self.look_again()

    def why_paused(self, bits):
        """Why viewers can't use any of the user's own rewards now, or ""."""
        kind = "bits" if bits else "points"
        if self.plugin.settings["paused"]:
            return "everything is paused"
        if self.rule(kind + "_live") and not self.plugin.live:
            return "you aren't streaming"
        if self.rule(kind + "_break") and self.api.starting_soon is not None:
            return "“Starting soon…” is on"
        if self.rule(kind + "_break") and self.api.on_break is not None:
            return "you're on a break"
        return ""

    def missing(self, item, now=True):
        """What it needs that isn't there, or "". now: also if there's no room for the sound at this moment."""
        for action in every(item["do"]):
            if action["do"] == "sound":
                player = self.player
                why = "the plugin Sound effects is off" if player is None else player.problem(action["what"])
                if why and (now or not why.startswith("too many")):
                    return why
            if action["do"] == "alert" and self.plugin.obs_alerts is None:
                return "the plugin OBS overlay is off"
            if action["do"] in SCOPES and not self.plugin.moderation.can(SCOPES[action["do"]]):
                return "Twitch has to allow moderating first"
            if action["do"].startswith("chat_") and self.plugin.chat_log.missing(action):
                return self.plugin.chat_log.missing(action)
            if needs_obs(action):
                effects = self.plugin.effects
                if effects is None:
                    return "the plugin OBS overlay is off"
                if not effects.connected:
                    return "OBS isn't connected"
                why = effects.problem(action)
                if why:
                    return why
        return ""

    def _is_closed(self, item, why):
        return bool(why[item["bits"]] or item["bits"] and self.missing(item, now=False))

    def closed(self):
        why = {bits: self.why_paused(bits) for bits in (False, True)}
        return {item["id"]: self._is_closed(item, why) for item in self.own}

    def look_again(self):
        """Do some have to be paused, or opened again? (Every second.)"""
        self.rising.look_again()
        closed = self.closed()
        if closed != self._closed:
            before, self._closed = self._closed, closed
            if before is not None:          # (also for a new one: it can have changed right after it was made)
                self.sync()
            if self.plugin.page is not None:
                self.plugin.page.refresh()

    def status(self):
        """(what's needed, text, is it for Bits?), about the points and the Bits that are used."""
        twitch, them = self.owner("twitch"), self.own + self.standard
        if twitch is None:
            return "", "", False
        told = []
        for bits in (False, True):
            if not any(one["on"] and one["bits"] == bits for one in them) and (bits or any(one["on"] for one in them)):
                continue
            need, text = twitch.bits_status() if bits else twitch.status()
            name = "Bits" if bits else "Channel points"
            if need:
                return need, f"{name}: {text}", bits
            sounds = self.player is not None and self.player.paused(bits)
            why = self.why_paused(bits) if any(one["on"] and one["bits"] == bits for one in self.own) else sounds
            told.append(f"{name}: on your channel" + (f", but paused now: {why}" if why else "") if text.startswith("●") else f"{name}: {text}")
        return "", "\n".join(told), False

    def problems(self):
        """[(name, why it isn't right on Twitch)]"""
        twitch, found = self.owner("twitch"), [(one["name"], one["problem"]) for one in self.standard if one["problem"]]
        for one in self.own if twitch is not None else ():
            why = (twitch.bits_problem if one["bits"] else twitch.problem)(self.api.id, one["id"]) if one["on"] else ""
            if why:
                found.append((one["name"], why))
            elif one["on"] and one["bits"] and self.missing(one, now=False):
                found.append((one["name"], f"Paused, as {self.missing(one, now=False)}."))
        return found

    # ------------------------------------------------------------ what the Twitch plugin asks and tells (see its extras.py)
    def for_twitch(self, bits):
        closed = self.closed()
        return {one["id"]: {"on": one["on"], "title": one["name"], "cooldown": one["cooldown"], "most": one["most"], "closed": closed[one["id"]],
                            "changed": one["changed"], **(
                                {"bits": one["price"], "asks": (one["about"] or TYPE) if one["asks"] else "", "asked": True} if bits else
                                {"cost": one["price"], "prompt": one["about"], "asks": one["asks"], "waits": one["waits"]})}
                for one in self.own if one["bits"] == bits}

    def synced(self, iid, values):
        """It's on Twitch like this now: the streamer can change it there too."""
        item = self.plugin.item(iid)
        if item is None:
            return
        names = {"title": "name", "cost": "price", "bits": "price", "prompt": "about", "asks": "about"}
        now = {names.get(key, key): value for key, value in values.items()}
        if item["bits"] and now.get("about") == TYPE:
            del now["about"]
        before = dict(item)
        item.update(now, changed=False)
        if item != before:
            self.plugin.save_soon()

    def used(self, iid, use, bits=0):
        """One of the user's own."""
        item, answer = self.plugin.item(iid), use["answer"]
        if item is None:
            return
        if not bits:
            why = "That reward is turned off." if not item["on"] else "You can't use that here." if use["blocked"] and self.rule("points_blocked") \
                else "That can't be done right now." if self.missing(item) else ""
            if item["waits"] and any(one["id"] == use["id"] for one in self.waiting):
                return                          # (it came by before, and still waits)
            if not why and not use.get("late"):
                why, tell = self.plugin.moderation.refuses(item["do"], self._made(item, use["user"], use.get("typed", ""), item["name"], item["price"], 0).values)
                why = why if tell or not why else " "
            if why:
                self.give_back(item["id"], use, why.strip()) if item["waits"] else answer(why.strip(), False)
                return
        typed = use.get("typed", "")
        if not bits and not item["waits"] and not use.get("late") and any(action["do"].startswith(("mod_", "chat_")) or action["do"] == "read" for action in every(item["do"])):
            def settled(ok, why):               # (Twitch can still say no: then the points go back)
                answer(why, ok)
                if ok:
                    self.rising.used(iid)
            self._made(item, use["user"], typed, item["name"], item["price"], 0, settle=settled).start()
            return
        if item["waits"]:
            self.waiting.append({"id": use.get("id", "") or f"bits{time.time()}", "reward": iid, "name": item["name"], "user": use["user"],
                                 "typed": typed[:300], "at": time.time(), "bits": bits})
            del self.waiting[:-MOST_WAITING]
            self.api.flash(f"{use['user']} used “{item['name']}”: it waits for you")
            self.plugin.changed()
        if not use.get("late"):
            self._run(item, use["user"], typed, item["name"], bits or item["price"], bits)
        if not bits and not item["waits"]:
            answer("", True)
        if not use.get("late"):
            more = self.rising.used(iid)
            if item["waits"]:
                self.waiting[-1]["more"] = more         # (for if the points are given back)

    def linked_used(self, twitch_id, use):
        item = self.after.get("linked:" + twitch_id)
        if item is not None:
            self._run(item, use["user"], use["typed"], use["title"], use["bits"], use["bits"])

    def worked(self, owner, key, use, values):
        """One of another plugin did what it does."""
        item = self.after.get(f"{owner}:{key}")
        one = self.get(f"{owner}:{key}") if item and item["do"] else None
        if one is not None:
            self._run(item, use["user"], use.get("typed", use.get("text", "")), one["name"], one["price"], one["bits"], values)
        self.rising.used(f"{owner}:{key}")

    def _run(self, *about):
        self._made(*about).start()

    def _made(self, item, user, typed, name, price, bits, values=None, settle=None):
        points = self.plugin.twitch.points_name() if self.plugin.twitch is not None else ""
        return Run(self.plugin, item, user, typed, values={
            **(values or {}), "reward": name, "price": f"{price} " + ("Bits" if bits else points or "points")}, paid=bool(bits), settle=settle)

    # ------------------------------------------------------------ those that wait for the user
    @property
    def waiting(self):
        """[{"id" (Twitch's, of this use), "reward", "name", "user", "typed", "at", "bits"}], the oldest first."""
        return self.plugin.settings["waiting"]

    def give_back(self, iid, use, why=""):
        twitch = self.owner("twitch")
        if twitch is not None:
            twitch.finish(self.api.id, iid, use, why, False)

    def finish(self, one, ok=True):
        """Done, or the points back. Returns False if that can't now."""
        if not one["bits"]:
            if self.plugin.item(one["reward"]) is not None:
                if not self.plugin.connected or self.owner("twitch") is None:
                    return False
                self.plugin.twitch.finish(self.api.id, one["reward"], one, "", ok)
                if not ok:
                    self.rising.undo(one["reward"], one.get("more", 0))
        self.plugin.settings["waiting"] = [other for other in self.waiting if other is not one]
        self.plugin.changed()
        return True
