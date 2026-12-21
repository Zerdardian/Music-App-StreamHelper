"""The questions that viewers ask, with !ask (see ours.py for its texts) or a command or reward of the user's own (the action chat_ask). They
wait in the tool Questions (questiontool.py), and one can be large in OBS: the source "One message, large" of the chat (see chatlog.py).

A question is {"id", "at" (time.time()), "user", "user_id", "login", "color", "badges", "roles" (a list), "pieces", "text", "mid" (Twitch's id of the message, or
""), "done" (when it was answered; 0: it waits)}, in the settings ("questions", the oldest first).
"""

import random
import time
import uuid

RULES = {"open": True, "each": 1, "order": "oldest", "close": True, "keep": True, "again": False}      # again: the end of the stream closed them
EACH = {1: "1 waiting", 2: "2 waiting", 3: "3 waiting", 5: "5 waiting", 0: "As many as they like"}
ORDERS = {"oldest": "Oldest first", "newest": "Newest first"}
MOST, MOST_DONE, LONGEST = 200, 200, 400
LABEL = "Question"
CLOSED, ALREADY, FULL, NO_TEXT = "Questions are closed now.", "You have a question in the list already.", "The list with questions is full now.", "Type a question with it."


def without_command(pieces, text):
    """The pieces of a message, without the "!ask " in front."""
    left = sum(len(piece["text"]) for piece in pieces) - len(text)
    found = []
    for piece in pieces:
        cut = min(left, len(piece["text"])) if piece["type"] == "text" else 0
        left -= cut
        if piece["text"][cut:]:
            found.append({**piece, "text": piece["text"][cut:]})
    return found if "".join(piece["text"] for piece in found) == text else [{"type": "text", "text": text}]


class Questions:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self.tool = None                # what shows them, while it's there

    def rule(self, name):
        return self.plugin.settings["question_rules"].get(name, RULES[name])

    def change_rule(self, name, value):
        self.plugin.settings["question_rules"][name] = value
        if name == "open":
            self.plugin.settings["question_rules"]["again"] = False
        self._changed()

    @property
    def all(self):
        return self.plugin.settings["questions"]

    @property
    def waiting(self):
        """In the order that the user chose."""
        them = [one for one in self.all if not one["done"]]
        return them if self.rule("order") == "oldest" else them[::-1]

    @property
    def answered(self):
        """The newest first."""
        return sorted((one for one in self.all if one["done"]), key=lambda one: one["done"], reverse=True)

    def _changed(self):
        self.plugin.save_soon()
        self.changed()

    def changed(self):
        """(Also when something else is large on stream.)"""
        host = self.api.tool("questions")
        if host is not None:
            host.set_count(len(self.waiting))
        if self.tool is not None:
            self.tool.refresh()

    # ------------------------------------------------------------ asking
    def ask(self, text, who, message, done):
        """done(why it can't: "how", "closed", "already", "full", "no", "allow" or "failed", or "", the question)."""
        text, chat = " ".join(text.split())[:LONGEST], self.plugin.chat_log
        known = chat.look_of(who)
        uid = message.get("user_id") or known.get("user_id", "")

        def problem():
            mine = [one for one in self.waiting if one["user"].casefold() == who.casefold()]
            return "closed" if not self.rule("open") else "how" if not text else "already" if self.rule("each") and len(mine) >= self.rule("each") else \
                "full" if len(self.waiting) >= MOST else ""

        def checked(why):
            why = why or problem()              # (they can have asked two at once)
            if why:
                done(why, None)
                return
            row = chat.find(message.get("id"))
            if row is not None and row["gone"]:
                done("no", None)
                return
            one = {"id": uuid.uuid4().hex[:12], "at": time.time(), "user": who, "user_id": uid, "login": known.get("login") or who.casefold(),
                   "color": known.get("color", ""), "badges": list(known.get("badges", ())), "roles": sorted(known.get("roles", ())), "text": text, "mid": message.get("id") or "", "done": 0,
                   "pieces": without_command(row["pieces"], text) if row is not None else [{"type": "text", "text": text}]}
            self.all.append(one)
            self._changed()
            chat.asked(one)
            done("", one)
        why = problem()
        if why:
            done(why, None)
        else:
            chat.allowed(text, who, set(message.get("roles") or ()) | set(known.get("roles", ())), checked)

    def typed(self, rest, message, reply):
        """!ask"""
        def done(why, one):
            if why:
                reply(why)
            else:
                reply("done", True, number=len([q for q in self.all if not q["done"]]), text=one["text"])
        self.ask(rest, message["user"], message, done)

    def act(self, run, done):
        """The action chat_ask of a Run. done(why it can't, or "")."""
        if run.test:
            run.told("It would be in your list of questions.")
            done("")
        elif not run.who:
            run.told("Nobody asked something: this is for a command or a reward.")
            done("")
        else:
            self.ask(run.values["text"], run.who, {"roles": run.roles}, lambda why, one: done({
                "": "", "closed": CLOSED, "how": NO_TEXT, "already": ALREADY, "full": FULL, "no": "That question can't be in the list."}.get(why, "That can't be done right now.")))

    # ------------------------------------------------------------ what the user does with them
    def is_on(self, one):
        """Is it on stream now?"""
        now = self.plugin.chat_log.one
        return now is not None and now.get("question") == one["id"]

    @property
    def on_stream(self):
        return next((one for one in self.all if self.is_on(one)), None)

    def show(self, one):
        """On stream, or None: take it off."""
        chat = self.plugin.chat_log
        if one is None:
            if self.on_stream is not None:
                chat.show_one(None)
            return
        chat.show_one(chat._row({**one, "id": "", "roles": set(one["roles"])}, question=one["id"], label=LABEL))

    def next(self):
        """Another one at random; the one that's on now was answered."""
        now = self.on_stream
        them = [one for one in self.waiting if one is not now]
        if now is not None:
            self.answer(now)
        if them:
            self.show(random.choice(them))

    def answer(self, one, done=True):
        if done and self.is_on(one):
            self.show(None)
        one["done"] = time.time() if done else 0
        for old in self.answered[MOST_DONE:]:
            self.all.remove(old)
        self._changed()

    def remove(self, one):
        if self.is_on(one):
            self.show(None)
        if one in self.all:
            self.all.remove(one)
        self._changed()

    def empty(self):
        self.show(None)
        self.all.clear()
        self._changed()

    # ------------------------------------------------------------ what happens
    def gone(self, mid="", user_id=""):
        """A message was deleted, or somebody got a timeout: what they asked and still waits is gone too."""
        them = [one for one in self.waiting if mid and one["mid"] == mid or user_id and one["user_id"] == user_id]
        for one in them:
            self.remove(one)

    def live_changed(self, live, new):
        """new: it isn't the same stream going on again."""
        rules = self.plugin.settings["question_rules"]
        if live and new and not self.rule("keep"):
            self.empty()
        if live and self.rule("again"):
            rules.update(open=True, again=False)
            self._changed()
        elif not live and self.rule("close") and self.rule("open"):
            rules.update(open=False, again=True)
            self._changed()
