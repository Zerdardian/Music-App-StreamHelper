"""Giveaways (board 194): viewers join with a word in chat (!join) or a reward, a winner is drawn (names roll by in Stream helper's
alert source first) and has to answer in chat. One at a time. Its page is giveawaypage.py; the dock in OBS has a tab Giveaway
(helperdock.py), and the Stream Deck and the Quick buttons have “Giveaway: the next step” (deck.py).

In the settings, "giveaway": {"rules": RULES, "texts": TEXTS, "now": the one that runs, or None, "past": [{"prize", "at", "winners"
([name]), "given"}]}. now: {"prize", "winners" (how many), "state" (STATES), "opened" (time.time()), "closes" (time.time(), 0: by
hand), "people": {login: {"name", "id", "chances"}}, "won" ([login]), "tried" ([login]: drawn, didn't answer), "winner" (login, or ""),
"until" (time.time() they have to answer by), "names" ({login: name} of those who won), "rules" (what's different this time, see
OWN_RULES: only for this one), "drawn" ({login: when they were drawn})}.
"""

import random
import time

from .words import fill

STATES = {"open": "Open", "closed": "Closed: draw a winner", "waiting": "Waiting for an answer", "decide": "No answer: you decide"}
WHO = {"all": "Everyone", "followers": "Followers", "subs": "Subs"}
WHO_WORD = {"all": "everyone", "followers": "followers", "subs": "subs"}
CLOSES = {"hand": "By hand", "minutes": "After … minutes", "people": "At … people"}
NO_ANSWER = {"again": "Draw someone else", "you": "I decide"}
ANSWER = {0: "No need to answer", 30: "30 seconds", 60: "60 seconds", 120: "2 minutes", 300: "5 minutes"}
TIMES = {1: "×1", 2: "×2", 3: "×3", 4: "×4", 5: "×5"}
RULES = {"prize": "", "winners": 1, "word": "!join", "reward": "", "who": "all", "follow_days": 0, "not_last": False,
         "sub_times": 2, "vip_times": 1, "chatted": False, "closes": "hand", "minutes": 5, "people": 50, "answer": 60,
         "no_answer": "again", "roll": True, "alerts": True}
TEXTS = {"start": ("🎁 GIVEAWAY: {giveaway.prize}! Type {giveaway.word} to join ({giveaway.who}).", True),
         "joined": ("@{user} you're in! ({giveaway.chances})", True),
         "cant": ("@{user} you can't join this one: {giveaway.why}.", True),
         "reminder": ("⏰ The giveaway is still open: {giveaway.count} joined. Type {giveaway.word}!", True),
         "closed": ("🔒 Joining is closed: {giveaway.count} joined. Drawing…", True),
         "won": ("🏆 @{user} won {giveaway.prize}! Say something in chat within {giveaway.seconds} seconds.", True),
         "won_now": ("🏆 @{user} won {giveaway.prize}! 🎉", True),
         "answered": ("✓ Congratulations @{user}! 🎉", True),
         "no_answer": ("⌛ @{user} didn't answer in time.", True)}
TEXT_NAMES = {"start": "It opens", "joined": "Someone joined", "cant": "Someone can't join", "reminder": "A reminder, while it's open",
              "closed": "Joining closes", "won": "A winner (has to answer)", "won_now": "A winner (no need to answer)",
              "answered": "The winner answered", "no_answer": "No answer in time"}
WORDS = (("giveaway.prize", "what they can win"), ("giveaway.word", "the word to join"), ("giveaway.count", "how many joined"),
         ("giveaway.who", "who can join"), ("giveaway.chances", "their chances, such as “2 chances”"),
         ("giveaway.why", "why they can't join"), ("giveaway.seconds", "seconds to answer"), ("user", "who it's about"))
REMINDERS = {0: "Never", 2: "Every 2 minutes", 3: "Every 3 minutes", 5: "Every 5 minutes", 10: "Every 10 minutes"}
OWN_RULES = ("who", "closes", "minutes", "people")       # what the Giveaway dock can change for one giveaway
MOST_PAST = 100
MOST_WINNERS = 5


def chances_word(n):
    return f"{n} chance{'s' * (n != 1)}"


class Giveaways:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        kept = plugin.settings.get("giveaway") or {}
        texts = kept.get("texts") or {}
        self.data = plugin.settings["giveaway"] = {
            "rules": {**RULES, **(kept.get("rules") or {})},
            "texts": {key: list(texts[key]) if isinstance(texts.get(key), list) and len(texts[key]) == 2 else list(standard)
                      for key, standard in TEXTS.items()},
            "now": kept.get("now"), "past": list(kept.get("past") or []), "reminder": int(kept.get("reminder", 5))}
        self.told = ("", 0.0)           # (what just happened, when): for the page and the dock
        self._ticking = False
        self.listeners = []             # called after each change (the page)
        if self.now is not None:
            self._tick()

    # ------------------------------------------------------------ what's there
    @property
    def rules(self):
        return self.data["rules"]

    @property
    def now(self):
        return self.data["now"]

    @property
    def use(self):
        """The rules of the one that runs: the standard ones, with what's different this time."""
        own = (self.now or {}).get("rules") or {}
        return {**self.rules, **{key: own[key] for key in OWN_RULES if key in own}}

    @staticmethod
    def own_rules(asked):
        """What's different this time, from what the dock sends ({name: text}): (rules, what's wrong or "")."""
        own = {}
        if asked.get("who"):
            if asked["who"] not in WHO:
                return {}, "Who can join?"
            own["who"] = asked["who"]
        if asked.get("closes"):
            if asked["closes"] not in CLOSES:
                return {}, "When does joining close?"
            own["closes"] = asked["closes"]
        for key, low, high in (("minutes", 1, 180), ("people", 2, 10000)):
            if asked.get(key):
                try:
                    own[key] = max(low, min(high, int(asked[key])))
                except ValueError:
                    return {}, "That isn't a number."
        return own, ""

    @property
    def past(self):
        return self.data["past"]

    def _changed(self):
        self.plugin.save_soon()
        for listener in list(self.listeners):
            try:
                listener()
            except Exception:           # (a page that's gone)
                self.listeners.remove(listener)

    def _tell(self, text):
        self.told = (text, time.time())
        self._changed()

    def _values(self, user="", **more):
        now, rules = self.now or {}, self.use
        people = (now.get("people") or {})
        values = {"user": user, "giveaway.prize": now.get("prize") or rules["prize"] or "a prize", "giveaway.word": rules["word"],
                  "giveaway.count": str(len(people)), "giveaway.who": WHO_WORD.get(rules["who"], "everyone"),
                  "giveaway.seconds": str(rules["answer"]), "giveaway.chances": "", "giveaway.why": ""}
        values.update(more)
        return values

    def word(self, name):
        """{giveaway.…} in other texts."""
        return self._values().get(name.lower(), "")

    def _say(self, key, user="", **more):
        text, on = self.data["texts"][key]
        twitch = self.plugin.twitch
        if not on or not text.strip() or twitch is None or not twitch.connected():
            return
        twitch.say(fill(text, self._values(user, **more)), user or self.plugin.streamer, "message")

    @property
    def _obs(self):
        alerts = getattr(self.plugin, "alert_list", None)
        return alerts.obs if alerts is not None and self.rules["alerts"] else None

    def _never(self, login):
        """The streamer and the bots (Chat › “Never these names”) are never in it."""
        never = {name.casefold().lstrip("@") for name in self.plugin.chat_log.rule("never")}
        return login == self.plugin.streamer.casefold() or login in never

    # ------------------------------------------------------------ the steps
    def start(self, prize="", winners=None, own=None):
        """Open a new one; own: rules that are different this time (see own_rules). Returns what's wrong, or ""."""
        if self.now is not None:
            return "A giveaway is running already."
        rules = {**self.rules, **(own or {})}
        prize = " ".join(str(prize or rules["prize"]).split())[:100]
        if not prize:
            return "Type what they can win first."
        self.rules["prize"] = prize
        winners = max(1, min(MOST_WINNERS, int(winners or rules["winners"])))
        closes = time.time() + rules["minutes"] * 60 if rules["closes"] == "minutes" else 0
        self.data["now"] = {"prize": prize, "winners": winners, "state": "open", "opened": time.time(), "closes": closes,
                            "people": {}, "won": [], "tried": [], "winner": "", "until": 0, "names": {}, "reminded": time.time(),
                            "rules": dict(own or {}), "drawn": {}}
        self._say("start")
        obs = self._obs
        if obs is not None:
            obs.show("🎁 Giveaway", f"{prize} · Type {rules['word']}", "", "🎁", seconds=6, variation="card", kind="giveaway")
        self._tell(f"The giveaway is open: {prize}.")
        self._tick()
        return ""

    def close(self):
        now = self.now
        if now is None or now["state"] != "open":
            return "Joining isn't open."
        now["state"] = "closed"
        self._say("closed")
        self._tell(f"Joining is closed: {len(now['people'])} joined.")
        return ""

    def draw(self):
        """Draw a winner (also again, after one didn't answer). Returns what's wrong, or ""."""
        now = self.now
        if now is None:
            return "There's no giveaway."
        if now["state"] == "open":
            self.close()
        if now["state"] in ("waiting", "decide"):
            return self.draw_again()
        if now["state"] != "closed":
            return "Close joining first."
        out = set(now["won"]) | set(now["tried"])
        left = {login: one for login, one in now["people"].items() if login not in out and not self._never(login)}
        if not left:
            now["state"], now["winner"] = "closed", ""
            self._tell("Nobody is left to draw.")
            return "Nobody is left to draw."
        logins = list(left)
        login = random.choices(logins, weights=[max(1, left[one]["chances"]) for one in logins])[0]
        one = left[login]
        now["winner"] = login
        now.setdefault("drawn", {})[login] = time.time()
        answer = int(self.rules["answer"])
        self._show_winner(one["name"], answer)
        if answer:
            now["state"], now["until"] = "waiting", time.time() + answer
            self._say("won", one["name"])
            self._tell(f"{one['name']} won: waiting for an answer in chat.")
        else:
            self._say("won_now", one["name"])
            self._won(login)
        self._tick()
        return ""

    def _show_winner(self, name, answer=0):
        now, obs = self.now, self._obs
        if obs is not None:
            names = [person["name"] for person in now["people"].values()] if self.rules["roll"] else []
            random.shuffle(names)
            obs.show("🏆 Winner", "{user} wins " + now["prize"] + (" · say something in chat!" if answer else ""), name, "🏆",
                     seconds=8, variation="card", kind="giveaway", roll=names[:30] + [name] if names else ())

    def roll_again(self):
        """The names roll by and the winner shows on stream once more (the one drawn now, or who won last)."""
        now = self.now
        login = now and (now["winner"] or (now["won"][-1] if now["won"] else ""))
        if not login:
            return "Nobody was drawn yet."
        if self._obs is None:
            return "Alerts on stream are off (Giveaways › Rules)." if not self.rules["alerts"] else "The alert source isn't there."
        self._show_winner(now["people"].get(login, {}).get("name", now["names"].get(login, login)))
        return ""

    def draw_again(self):
        """The winner didn't answer (or can't have it): someone else."""
        now = self.now
        if now is None or now["state"] not in ("waiting", "decide") or not now["winner"]:
            return "Nobody was drawn."
        now["tried"].append(now["winner"])
        now["state"], now["winner"], now["until"] = "closed", "", 0
        return self.draw()

    def _won(self, login):
        now = self.now
        now["won"].append(login)
        now["names"][login] = now["people"].get(login, {}).get("name", login)
        now["winner"], now["until"] = "", 0
        if len(now["won"]) >= now["winners"]:
            self.done()
        else:
            now["state"] = "closed"
            self._tell(f"{now['names'][login]} won. Draw the next winner.")

    def answered(self):
        """The winner answered (in chat, or the streamer says so)."""
        now = self.now
        if now is None or now["state"] not in ("waiting", "decide") or not now["winner"]:
            return "Nobody has to answer now."
        login = now["winner"]
        self._say("answered", now["people"].get(login, {}).get("name", login))
        self._won(login)
        return ""

    def done(self):
        """It's over: kept in Past giveaways."""
        now = self.now
        if now is None:
            return "There's no giveaway."
        if now["state"] in ("waiting", "decide") and now["winner"]:
            return "Say first whether the winner answered (They answered, or Draw again)."
        self.past.insert(0, {"prize": now["prize"], "at": now["opened"], "winners": [now["names"].get(login, login) for login in now["won"]],
                             "logins": list(now["won"]), "given": False})
        del self.past[MOST_PAST:]
        self.data["now"] = None
        names = ", ".join(self.past[0]["winners"])
        self._tell(f"Done: {names} won {self.past[0]['prize']}." if names else "Done: nobody won.")
        return ""

    def stop(self):
        """Stop it: nobody (more) wins. Who won already stays."""
        now = self.now
        if now is None:
            return "There's no giveaway."
        now["state"], now["winner"] = "closed", ""
        return self.done()

    def remove(self, login):
        now = self.now
        if now is not None and now["people"].pop(login, None) is not None:
            self._changed()
            return ""
        return "They aren't in it."

    def next_step(self):
        """One button (the Stream Deck, a Quick button): open, close, draw, they answered, done."""
        now = self.now
        if now is None:
            return self.start()
        if now["state"] == "open":
            return self.close()
        if now["state"] == "closed":
            return self.draw()
        if now["state"] in ("waiting", "decide"):
            return self.answered()
        return ""

    def given(self, index, on=True):
        if 0 <= index < len(self.past):
            self.past[index]["given"] = bool(on)
            self._changed()

    # ------------------------------------------------------------ joining
    def heard(self, message):
        """Each message in chat: the word to join, or the winner's answer."""
        now = self.now
        if now is None or message.get("from"):
            return
        login = (message.get("login") or message.get("user", "")).casefold()
        if now["state"] == "waiting" and login == now["winner"]:
            self.answered()
            return
        if now["state"] == "open" and self.rules["word"] and message.get("text", "").split()[:1] and \
                message["text"].split()[0].casefold() == self.rules["word"].casefold():
            self.join(message.get("user") or login, message.get("user_id", ""), set(message.get("roles") or ()))

    def reward(self, key, use):
        """A reward was used: the one to join?"""
        if self.rules["reward"] and key == self.rules["reward"] and self.now is not None and self.now["state"] == "open":
            self.join(use.get("user", ""), use.get("user_id", ""), set(use.get("roles") or ()))

    def join(self, name, user_id="", roles=frozenset()):
        now, rules = self.now, self.use
        login = str(name).casefold().lstrip("@")
        if now is None or now["state"] != "open" or not login or login in now["people"] or self._never(login):
            return
        if rules["not_last"] and self.past and login in [one.casefold() for one in self.past[0].get("logins") or self.past[0]["winners"]]:
            self._cant(name, "you won the last giveaway")
            return
        if rules["who"] == "subs" and not roles & {"subscriber", "broadcaster"}:
            self._cant(name, "it's for subs")
            return
        if rules["who"] == "followers":
            channel = getattr(self.plugin.twitch, "channel", None)
            if channel is None or not hasattr(channel, "viewer"):
                self._add(name, login, user_id, roles)
                return

            def found(answer, problem):
                if problem == "permission" or answer is None and problem:
                    self._add(name, login, user_id, roles)      # (Twitch doesn't tell: they're in)
                    return
                followed = answer and (answer.get("own") or answer.get("followed"))
                if not followed:
                    self._cant(name, "it's for followers")
                elif rules["follow_days"] and answer.get("followed") and time.time() - answer["followed"] < rules["follow_days"] * 86400:
                    self._cant(name, f"you have to follow for {rules['follow_days']} days")
                else:
                    self._add(name, login, user_id, roles)
            channel.viewer(name, found, follows=True, user_id=user_id)
            return
        self._add(name, login, user_id, roles)

    def _cant(self, name, why):
        self._say("cant", name, **{"giveaway.why": why})

    def _add(self, name, login, user_id, roles):
        now, rules = self.now, self.use
        if now is None or now["state"] != "open" or login in now["people"]:
            return
        chances = 1
        if "subscriber" in roles:
            chances = max(chances, int(rules["sub_times"]))
        if "vip" in roles:
            chances = max(chances, int(rules["vip_times"]))
        if rules["chatted"] and any(row.get("login") == login and row.get("at", 0) < now["opened"] and not row.get("event")
                                    for row in self.plugin.chat_log.rows):
            chances += 1
        now["people"][login] = {"name": str(name).lstrip("@"), "id": str(user_id), "chances": chances}
        self._say("joined", str(name).lstrip("@"), **{"giveaway.chances": chances_word(chances)})
        if rules["closes"] == "people" and len(now["people"]) >= rules["people"]:
            self.close()
        else:
            self._changed()

    # ------------------------------------------------------------ the clock
    def _tick(self):
        if self._ticking:
            return
        self._ticking = True
        self.api.after(1000, self._each_second)

    def _each_second(self):
        self._ticking = False
        now = self.now
        if now is None:
            return
        if now["state"] == "open" and now["closes"] and time.time() >= now["closes"]:
            self.close()
        elif now["state"] == "open" and self.data["reminder"] and time.time() - now.get("reminded", now["opened"]) >= self.data["reminder"] * 60:
            now["reminded"] = time.time()
            self._say("reminder")
        if now["state"] == "waiting" and time.time() >= now["until"]:
            login = now["winner"]
            self._say("no_answer", now["people"].get(login, {}).get("name", login))
            if self.rules["no_answer"] == "again":
                self._tell(f"{now['people'].get(login, {}).get('name', login)} didn't answer: drawing again.")
                self.draw_again()
            else:
                now["state"] = "decide"
                self._tell("The winner didn't answer in time: They answered, or Draw again.")
        if self.now is not None:
            self._tick()

    # ------------------------------------------------------------ for the page and the dock
    def summary(self):
        """{"state", "prize", "people" ([{login, name, chances}], newest first), "count", "chances", "left" (seconds, open with a time,
        or to answer), "winner" (name), "won" ([name]), "winners", "told"} or None."""
        now = self.now
        if now is None:
            return None
        people = [{"login": login, "name": one["name"], "chances": one["chances"]} for login, one in now["people"].items()][::-1]
        left = (now["closes"] - time.time() if now["state"] == "open" and now["closes"] else
                now["until"] - time.time() if now["state"] == "waiting" else None)
        return {"state": now["state"], "prize": now["prize"], "people": people, "count": len(people),
                "chances": sum(one["chances"] for one in people), "left": max(0, int(left)) if left is not None else None,
                "open_for": int(time.time() - now["opened"]),
                "winner": now["people"].get(now["winner"], {}).get("name", now["winner"]) if now["winner"] else "",
                "won": [now["names"].get(login, login) for login in now["won"]], "winners": now["winners"]}
