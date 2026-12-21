"""The actions that start a poll or prediction, on a card of the editor (see editor.Card, which has these as a part). polls.py does them."""


class PollCard:
    """(A part of editor.Card.)"""

    def _poll(self, kind):
        action = self.action
        them = {one["id"]: one["title"] for one in self.editor.plugin.polls.of(kind)}
        which = self._mod_choice("Which one", them or {"": "None saved yet"}, action["saved"] or next(iter(them), ""), lambda iid: action["name"] or f"A {kind} that's gone")
        self._note(f"One that you saved in the tool Polls. If there's a {kind} already, or Twitch doesn't allow it, nothing after this happens and points go back.").pack(
            anchor="w", pady=(6, 0))
        self.get = lambda: {"do": action["do"], "saved": which.value, "name": which.get() if which.value else ""}

    def _poll_start(self):
        self._poll("poll")

    def _predict_start(self):
        self._poll("prediction")
