"""Patch notes on Discord: what's new, gone or changed in the sounds (of Sound effects), the chat commands and the rewards, collected
in a list that the user looks over and posts in one go (Settings › Patch notes, patchnotespage.py), with a webhook of its own.

Nothing is kept per change. At the last post (or the first time) a picture is taken of how everything was ("base"); the list is what's
different from that now. So a sound that's added and removed again before posting isn't in it, two renames are one line, and what's
changed back isn't there any more. The user can change the words of a line or leave it out ("edits": {key: {"was": the words it had
then, "text" or "off"}}: forgotten when that line's words aren't the same any more) and add lines of their own ("own").
A line can have a note ("notes": {key: words}), and lines can go in other sections, also of the user's own ("sections", see
sections()); both are forgotten when the line goes away, and kept when it gets other words. In a forum channel, a post starts a
thread (_send).

The settings are in "patch_notes": base ({part: {id: what it was}}, a part only once it could be read), since (when that was), edits,
own ([{"id", "text"}]), notes, sections, made (ids given out), title (the standard one), once (this time's title, "" for the
standard: back to that after posting), ping (one of PING), role (its id, for "role"), collect ({group: True/False}), last ({"at", "count",
"thread"} of the last post), name (put on the webhook), picture (on the first card: one of PICTURES), preview (Post opens the preview
first), intro and outro (the standard intro above the cards and sign-off under them, with {words}: see WORDS) and intro_once and
outro_once (this time's: "" for the standard, back to that after posting, like the title), plan (a planned post, or None: see
plan_post()).
The picture put on the webhook is kept as patchnotes_picture.png, only to show it; the user's own picture for the first card as
patchnotes_banner.png.

Since 1.18.0 also the channel's emotes (Twitch's own for subs, followers and Bits, with Twitch 1.14.0, and those of 7TV, BetterTTV and
FrankerFaceZ when they're on in Chat: of the channel only, not those for everybody), the goals (new ones, and reached) and the stream
schedule (stream days added, moved or taken off; a stream that's skipped once isn't a change). The new emotes go in one picture, side by
side with their names under them (Discord can't show emotes in the words of a webhook), on the card with the emotes. A post is made of
messages(): one message for each card, each with its embeds and files; Preview… (patchnotespreview.py) shows them as Discord would.
"""

import hashlib
import io
import json
import os
import re
import time
import urllib.request
from datetime import datetime

from . import outlet, secret, webhook
from .actions import texts
from .words import fill

PARTS = {"emotes": ("emotes_twitch", "emotes_7tv", "emotes_bttv", "emotes_ffz"), "goals": ("goals",), "schedule": ("schedule",),
         "sounds": ("sounds",), "commands": ("own_commands", "commands"), "rewards": ("own_rewards", "rewards")}
HEADS = {"emotes": "😺 Emotes", "goals": "🎯 Goals", "schedule": "📅 Schedule", "sounds": "🔊 Sound effects", "commands": "💬 Chat commands",
         "rewards": "🎁 Rewards & Power-ups", "own": "📝 Also"}
ORDER = (*PARTS, "own")
SITE_NAMES = {"twitch": "Twitch", "7tv": "7TV", "bttv": "BetterTTV", "ffz": "FrankerFaceZ"}
PICTURES = {"": "No picture", "own": "My own picture…", "emotes": "The new emotes, side by side", "sound": "The picture of the newest sound"}
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
EMOTES_EVERY = 300              # seconds between asking Twitch for the channel's emotes
MOST_EMOTES = 18                # in the picture
BIGGEST = 8_000_000             # bytes of a picture
TITLE = "Patch notes · {date}"
PING = {"": "Nobody", "everyone": "@everyone", "here": "@here", "role": "A role…"}       # who a post pings (only its first message)
ROLE = re.compile(r"\d{5,25}")
PURPLE = 0x9B7FE0
LONGEST = 3900                  # characters in one card (Discord takes 4096)
NOT_YET = "Paste the link of a Discord webhook first."
MOST_POSTED = 20                # posts kept to change or remove later
WORDS = [("date", "the day it's posted, such as “27 Dec”"), ("channel", "your channel's name"),
         ("schedule.next", "your next stream, such as “Wednesday 20:00 – League of Legends”"), ("schedule.when", "when your next stream is, such as “in 2 days”"),
         ("schedule.week", "your streams of the coming 7 days"), ("goal.1.left", "how many goal 1 still needs (goal.2 is the 2nd, and so on)"),
         ("goal.1.now", "how far goal 1 is"), ("goal.1.target", "what goal 1 is at"), ("goal.1.text", "the text of goal 1"),
         ("quote", "one of your quotes"), ("random", "1 to 100, or {random:1-6}, {random:yes|no}")]      # in the intro and the sign-off
TEXTS = {"intro": 1500, "outro": 1000}  # characters: the intro shares the first message with the ping (Discord takes 2000)
LATE = 12 * 3600                # seconds a planned post may still go late, when the player wasn't running at its time
GRACE = 180                     # seconds late that still count as on time (not "the player wasn't running")
TRIES, TRY_AGAIN = 3, 300       # a planned post that can't go: tried this often, so many seconds apart
AWAKE = 40                      # seconds after starting before a planned post goes (Sound effects and Twitch are there by then)
WEEK = 7 * 86400
MARKS = re.compile(r"([\\*_~`|])")
CHANNEL = re.compile(r"(<#\d+>)")      # a link to a channel: Discord shows it as #name, and nobody is called


def _print(link):
    """A fingerprint of a webhook's link (the link itself is a secret: it stays in its encrypted file)."""
    import hashlib
    return hashlib.sha256(link.partition("?")[0].encode()).hexdigest()[:16] if link else ""


def md(text):
    """A name as it is, not as Discord's bold or strikethrough or a quote, and not calling anybody. <#channel> stays a link."""
    text = "".join(part if CHANNEL.fullmatch(part) else MARKS.sub(r"\\\1", part) for part in CHANNEL.split(str(text)))
    return webhook.plain(re.sub(r"(?m)^(\s*)>", r"\1\\>", text))


def price_of(one):
    return f"{one['price']} {'Bits' if one['bits'] else 'points'}"


def percent(part):
    """As Sound effects says it: "5%", "2.5%", "<0.1%"."""
    value = part * 100
    return f"{value:.0f}%" if value >= 10 else f"{value:.1f}%" if value >= 0.1 else "<0.1%"


def fetch(link):
    """(In the background.) The bytes of a picture on the internet."""
    with urllib.request.urlopen(urllib.request.Request(link, headers={"User-Agent": "music-player"}), timeout=15) as answer:
        data = answer.read(BIGGEST + 1)
    if len(data) > BIGGEST:
        raise ValueError("too big")
    return data


def twitch_kind(one):
    if one["type"] == "subscriptions":
        return f"Tier {one['tier'] or 1} sub"
    return {"follower": "Follower", "bitstier": "Bits"}.get(one["type"], "Twitch")


def emote_picture(found):
    """PNG bytes: [(name, picture bytes or None)] side by side, their names under them, on a dark card (also fine in Discord's light look)."""
    from PIL import Image, ImageDraw, ImageFont
    found = found[:MOST_EMOTES]
    side, cell, gap, edge = 84, 120, 8, 16
    across = min(6, len(found))
    rows = (len(found) + across - 1) // across
    width, height = edge * 2 + across * cell + (across - 1) * gap, edge * 2 + rows * (side + 34) + (rows - 1) * gap
    card = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(card)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), 14, fill=(30, 31, 34, 255))
    try:
        font = ImageFont.truetype("segoeui.ttf", 15)
    except OSError:
        font = ImageFont.load_default()
    for n, (name, data) in enumerate(found):
        x, y = edge + (n % across) * (cell + gap), edge + (n // across) * (side + 34 + gap)
        face = None
        if data:
            try:
                with Image.open(io.BytesIO(data)) as image:
                    image.seek(0)               # (a moving one: its first picture)
                    face = image.convert("RGBA")
                face.thumbnail((side, side), Image.LANCZOS)
            except Exception:
                face = None
        if face is None:
            draw.rounded_rectangle((x + (cell - side) // 2, y, x + (cell + side) // 2, y + side), 12, fill=(64, 66, 73, 255))
        else:
            card.alpha_composite(face, (x + (cell - face.width) // 2, y + (side - face.height) // 2))
        text = name
        if draw.textlength(text, font=font) > cell:
            while len(text) > 1 and draw.textlength(text + "…", font=font) > cell:
                text = text[:-1]
            text += "…"
        draw.text((x + cell / 2, y + side + 8), text, fill=(219, 222, 225, 255), font=font, anchor="ma")
    out = io.BytesIO()
    card.save(out, "PNG")
    return out.getvalue()


def as_png(data, widest=1600):
    """Any picture as PNG bytes (its first picture, no wider than widest), or None."""
    try:
        from PIL import Image, ImageOps
        with Image.open(io.BytesIO(data)) as image:
            image.seek(0)
            image = ImageOps.exif_transpose(image).convert("RGBA")
        if image.width > widest:
            image = image.resize((widest, round(image.height * widest / image.width)), Image.LANCZOS)
        out = io.BytesIO()
        image.save(out, "PNG")
        return out.getvalue()
    except Exception:
        return None


def _clock(moment):
    return f"{datetime.fromtimestamp(moment):%H:%M}"


class PatchNotes:
    def __init__(self, plugin):
        self.plugin, self.api = plugin, plugin.api
        self._file = os.path.join(self.api.data_dir, "patchnotes_webhook.bin")
        self._link = None
        self.problem = ""
        self._twitch_emotes = None      # the channel's own emotes ([…] as channel.emotes() of Twitch gives them), once Twitch told
        self._emotes_asked = -1e9       # (time.monotonic())
        self._born = time.monotonic()
        self._planned_going = False     # a planned post is being sent
        self.told = None                # told(text, problem?) of the page, while it's shown: a planned post went or didn't

    @property
    def saved(self):
        notes = self.plugin.settings.setdefault("patch_notes", {})
        for key, value in (("base", {}), ("since", 0), ("edits", {}), ("own", []), ("notes", {}), ("sections", []), ("title", TITLE), ("once", ""), ("ping", ""), ("role", ""),
                           ("collect", {}), ("last", {}), ("picture", ""), ("preview", True), ("posted", []),
                           ("intro", ""), ("outro", ""), ("intro_once", ""), ("outro_once", ""), ("plan", None)):
            notes.setdefault(key, value)
        for group in PARTS:
            notes["collect"].setdefault(group, True)
        return notes

    # ------------------------------------------------------------ the webhook (its own)
    @property
    def link(self):
        if self._link is None:
            self._link = secret.load(self._file)
        return self._link

    def set_link(self, link):
        """Returns why it can't be this one, or ""."""
        link = link.strip()
        if link and not webhook.DISCORD.fullmatch(link):
            return webhook.problem(link) or "That's not the link of a Discord webhook. Copy it there with “Copy Webhook URL”."
        if link != self.link:
            self._link = link
            secret.save(self._file, link, self.api.log)
        return ""

    def where(self):
        """Its webhook, or the Discord bot's channel for the patch notes (see outlet.py)."""
        return outlet.target(self.plugin, "patchnotes", self.link)

    # ------------------------------------------------------------ the webhook's own name and picture (Discord shows them with every post)
    @property
    def picture(self):
        path = os.path.join(self.api.data_dir, "patchnotes_picture.png")
        return path if os.path.exists(path) else ""

    def set_look(self, name, picture, told):
        """A name and (a file) a picture of its own. told(problem or "")."""
        from .discord import _square_png
        name = " ".join(name.split())[:80]
        try:
            png = _square_png(picture) if picture else b""
        except OSError:
            told("That picture can't be read.")
            return
        self._look(name, png, told)

    def same_look(self, told):
        """The name and picture of the live message (Settings › Discord)."""
        discord = self.plugin.discord
        png = b""
        if discord.picture:
            try:
                with open(discord.picture, "rb") as f:
                    png = f.read()
            except OSError:
                pass
        name = discord.rule("name")
        if not name and not png:
            told("The live message has no name or picture of its own yet (Settings › Discord).")
            return
        self._look(name, png, told)

    def _look(self, name, png, told):
        link = self.link
        if not link:
            told(NOT_YET)
            return
        if not name and not png:
            told("Type a name or choose a picture first.")
            return

        def work():
            webhook.look(link, name, png)
            if png:
                os.makedirs(self.api.data_dir, exist_ok=True)
                with open(os.path.join(self.api.data_dir, "patchnotes_picture.png"), "wb") as f:
                    f.write(png)

        def over(answer, error):
            if error is None and name:
                self.saved["name"] = name
                self.plugin.save()
            told(str(error) if error else "")
        self.api.run_in_background(work, over)

    # ------------------------------------------------------------ how everything is now
    def now(self):
        """{part: {id: what it is}} of the parts that can be read now (Sound effects or Twitch may be off)."""
        plugin, found = self.plugin, {}
        player = plugin.rewards_list.player
        commands = {}
        if player is not None and hasattr(player, "sounds"):
            commands = {one["key"][6:]: one["name"] for one in player.standard() if one["key"].startswith("sound:")}
            chances = self._sound_chances(player)
            found["sounds"] = {one["id"]: {"name": one["name"], "command": commands.get(one["id"], ""), "chance": chances.get(one["id"], "")}
                               for one in player.sounds()}
        found["own_commands"] = {one["id"]: {"name": one["name"], "on": bool(one["on"]),
                                             "text": hashlib.sha1(json.dumps(texts(one)).encode()).hexdigest()[:10]}
                                 for one in plugin.settings["commands"] if one.get("name")}
        if plugin.twitch is not None:
            found["commands"] = {one["id"]: {"name": one["name"], "on": bool(one["on"])}
                                 for one in plugin.standard.list if not one["key"].startswith("sound:") and one.get("name")}
        found["own_rewards"] = {one["id"]: {"name": one["name"], "on": bool(one["on"]), "price": one.get("price", 0), "bits": bool(one.get("bits"))}
                                for one in plugin.rewards_list.own if one.get("name")}
        if plugin.twitch is not None:
            found["rewards"] = {one["id"]: {"name": one["name"], "on": bool(one["on"]), "price": one.get("price") or 0, "bits": bool(one.get("bits"))}
                                for one in plugin.rewards_list.standard if one.get("name")}
        found.update(self._emotes_now())
        goals = getattr(plugin, "goals", None)
        if goals is not None:
            from .goals import kind_name
            found["goals"] = {str(goal["id"]): {"name": goal["text"].strip() or f"{goal['target']:,} {kind_name(goal)}", "now": goals.now(goal),
                                                "won": int(goal.get("won") or 0)} for goal in goals.all if goal["on"]}
        schedule = getattr(plugin, "schedule", None)
        if schedule is not None and schedule.read_at:
            found["schedule"] = self._schedule_now(schedule.segments)
        return found

    @staticmethod
    def _sound_chances(player):
        """{id of a sound: "5% from the reward “Door” ★ rare"}: how likely it is when viewers play a random one (a reward, a Power-up,
        the chat command). A sound that's only played as itself has no chance, and isn't in it."""
        sounds = getattr(getattr(player, "plugin", None), "sounds", None)
        if not hasattr(sounds, "chances"):
            return {}
        sources = []
        try:
            for one in player.standard_rewards():
                if one.get("on") and (one["plays"] == "all" or one["plays"].startswith("group:")):
                    sources.append((one["plays"], f"the {'Power-up' if one.get('bits') else 'reward'} “{md(one['name'])}”"))
            for one in player.standard():
                if one["key"] == "random" and one.get("on") and one.get("name"):
                    sources.append(("all", f"{md(one['name'])} in chat"))
        except (AttributeError, KeyError, TypeError):
            return {}
        tables, found = {}, {}
        for plays, name in sources:
            if plays not in tables:
                try:
                    tables[plays] = sounds.chances(None if plays == "all" else plays[6:])
                except Exception:
                    tables[plays] = {}
            for sid, part in tables[plays].items():
                if part > 0:
                    found.setdefault(sid, []).append(f"{percent(part)} from {name}")
        out = {}
        for sid, said in found.items():
            sound = sounds.get(sid) if hasattr(sounds, "get") else None
            rare = isinstance(sound, dict) and sound.get("often") == "rare"
            out[sid] = ", ".join(said[:3]) + (f" and {len(said) - 3} more" if len(said) > 3 else "") + (" ★ rare" if rare else "")
        return out

    # ------------------------------------------------------------ the channel's emotes
    def _emotes_now(self):
        """{"emotes_<site>": {id: {"name", "kind", "moves", "links" (FrankerFaceZ)}}} of the ones that can be read now."""
        found, twitch = {}, self.plugin.twitch
        channel = getattr(getattr(twitch, "channel", None), "emotes", None)
        if channel is not None and self.saved["collect"].get("emotes", True) and time.monotonic() - self._emotes_asked > EMOTES_EVERY:
            self._emotes_asked = time.monotonic()

            def got(answer, problem):
                if answer is not None:
                    self._twitch_emotes = answer
            channel(got)
        if twitch is not None and self._twitch_emotes is not None:
            found["emotes_twitch"] = {one["id"]: {"name": one["name"], "kind": twitch_kind(one), "moves": bool(one["moves"])}
                                      for one in self._twitch_emotes if one.get("name")}
        log = getattr(self.plugin, "chat_log", None)
        emotes = getattr(log, "emotes", None)
        channel_id = getattr(twitch, "channel_id", "")
        if emotes is not None and channel_id:
            from .emotes import SITES
            for site in SITES:
                kept = emotes.sites.get(site) or {}
                if emotes.on(site) and kept.get("channel") == channel_id and isinstance(kept.get("mine"), dict):
                    found[f"emotes_{site}"] = {one["id"]: {"name": name, "kind": SITE_NAMES[site], "moves": bool(one.get("moves")),
                                                           **({"links": one["links"]} if "links" in one else {})}
                                               for name, one in kept["mine"].items() if one.get("id")}
        return found

    def _emote_changes(self, now):
        """(new [(site, id, emote)], gone [(site, emote)], renamed [(site, was, emote)]) of the sites that can be read now."""
        base, new, gone, renamed = self.saved["base"], [], [], []
        for part in PARTS["emotes"]:
            if part not in now or part not in base:
                continue
            site, before, after = part[7:], base[part], now[part]
            new += [(site, iid, one) for iid, one in after.items() if iid not in before]
            gone += [(site, one) for iid, one in before.items() if iid not in after]
            renamed += [(site, before[iid], one) for iid, one in after.items() if iid in before and before[iid]["name"] != one["name"]]
        return new, gone, renamed

    def _emote_rows(self, now):
        new, gone, renamed = self._emote_changes(now)
        name = lambda one: f"**{md(one['name'])}** ({one['kind']})"
        rows = []
        if new:
            rows.append(("new", "+", "New: " + " · ".join(name(one) for _, _, one in new)))
        if gone:
            rows.append(("gone", "-", "Gone: " + " · ".join(name(one) for _, one in gone)))
        if renamed:
            rows.append(("renamed", "~", "Renamed: " + " · ".join(f"{md(was['name'])} → **{md(one['name'])}** ({one['kind']})"
                                                                    for _, was, one in renamed)))
        return rows

    def new_emotes(self, now=None):
        """The new emotes as they go in the picture: [(name, link of a still picture)] (not when their line is left out)."""
        from .emotes import picture
        now = self.now() if now is None else now
        if not self.saved["collect"].get("emotes", True) or self.saved["edits"].get("emotes:new", {}).get("off"):
            return []
        found = []
        for site, iid, one in self._emote_changes(now)[0]:
            try:
                link = picture(site, {"id": iid, "moves": one["moves"], **({"links": one["links"]} if "links" in one else {})}, True, False)
            except (KeyError, IndexError, TypeError):
                link = ""
            found.append((one["name"], link if str(link).startswith("https://") else ""))
        return found

    # ------------------------------------------------------------ the schedule
    @staticmethod
    def _schedule_now(segments):
        """{key: one}: a weekly stream once ("w:" its series), a stream that isn't weekly ("o:" its id) while it's still to come."""
        found, now = {}, time.time()
        for one in sorted(segments, key=lambda one: one["start"]):
            start = datetime.fromtimestamp(one["start"])
            about = {"day": start.weekday(), "at": f"{start:%H:%M}", "end": _clock(one["end"]) if one.get("end") else "",
                     "title": one.get("title") or "", "game": one.get("game") or "", "weekly": bool(one.get("weekly"))}
            if one.get("weekly"):
                found.setdefault(f"w:{one.get('series') or one['id']}", about)
            elif (one.get("end") or one["start"]) > now:
                found[f"o:{one['id']}"] = {**about, "start": one["start"], "date": f"{start.day} {MONTHS[start.month - 1]}"}
        return found

    @staticmethod
    def _when(one, day=True):
        """"**Sunday** 14:00 – 17:00" (with the date if it isn't weekly)."""
        name = DAYS[one["day"]] + (f" {one['date']}" if not one["weekly"] and one.get("date") else "")
        return (f"**{name}** " if day else "") + one["at"] + (f" – {one['end']}" if one["end"] else "")

    def _schedule_rows(self, before, after):
        rows, now = [], time.time()
        what = lambda one: f" · {md(one['title'] or one['game'])}" if one["title"] or one["game"] else ""
        added = [key for key in after if key not in before]
        removed = [key for key in before if key not in after and not (not before[key]["weekly"] and before[key].get("start", 0) <= now)]
        moved = []
        for key in list(added):                 # (a weekly stream that moves is taken off and put back: the same title is moved)
            same = next((old for old in removed if before[old]["weekly"] == after[key]["weekly"]
                         and (before[old]["title"], before[old]["game"]) == (after[key]["title"], after[key]["game"])), None)
            if same is not None:
                added.remove(key)
                removed.remove(same)
                moved.append((key, before[same], after[key]))
        for key in after:
            if key in before and (before[key]["day"], before[key]["at"], before[key].get("date")) != (after[key]["day"], after[key]["at"], after[key].get("date")):
                moved.append((key, before[key], after[key]))
            elif key in before and (before[key]["title"], before[key]["game"], before[key]["end"]) != (after[key]["title"], after[key]["game"], after[key]["end"]):
                rows.append((key, "~", f"{self._when(after[key])}{what(after[key])}"))
        for key, was, one in moved:
            same_day = (was["day"], was.get("date")) == (one["day"], one.get("date"))
            rows.append((key, "~", f"Moved: {self._when(was)} → " + (self._when(one, False) if same_day else self._when(one))))
        rows += [(key, "+", f"New: {self._when(after[key])}{what(after[key])}") for key in added]
        rows += [(key, "-", f"Taken off: {self._when(before[key])}{what(before[key])}") for key in removed]
        return rows

    # ------------------------------------------------------------ goals
    @staticmethod
    def _goal_rows(before, after):
        rows = []
        for iid, one in after.items():
            was = before.get(iid)
            name = f"**{md(one['name'])}**"
            if was is None:
                rows.append((iid, "+", f"New: {name} ({one['now']:,} now)" + (", reached already 🎉" if one["won"] else "")))
            elif one["won"] > was.get("won", 0):
                times = one["won"] - was.get("won", 0)
                rows.append((iid, "+", f"Reached: {name} 🎉" + (f" ({times}×)" if times > 1 else "")))
        return rows

    def check(self):
        """A part that could be read for the first time: how it is now is where the list starts."""
        notes, now = self.saved, self.now()
        new = {part: value for part, value in now.items() if part not in notes["base"]}
        if new:
            notes["base"].update(new)
            notes["since"] = notes["since"] or time.time()
            self.plugin.save()
        return now

    # ------------------------------------------------------------ the list
    def lines(self, now=None):
        """[(group, key, sign, words)] of what's different now: sign "+", "-" or "~". The user's own words aren't in it yet."""
        now = self.check() if now is None else now
        notes, found = self.saved, []
        for group, parts in PARTS.items():
            if not notes["collect"].get(group, True):
                continue
            if group == "emotes":
                found += [(group, f"emotes:{key}", sign, words) for key, sign, words in self._emote_rows(now)]
                continue
            for part in parts:
                if part in now and part in notes["base"]:
                    found += [(group, f"{part}:{iid}", sign, words) for iid, sign, words in self._different(part, notes["base"][part], now[part])]
        return found

    def _different(self, part, before, after):
        if part == "goals":
            return self._goal_rows(before, after)
        if part == "schedule":
            return self._schedule_rows(before, after)
        rows = []
        for iid, one in after.items():
            was = before.get(iid)
            if was is None:
                if one.get("on", True):
                    rows.append((iid, "+", self._new(part, one)))
                continue
            words = self._changed(part, was, one)
            if words:
                rows.append((iid, "~" if one.get("on", True) or not was.get("on", True) else "-", words))
        for iid, was in before.items():
            if iid not in after and was.get("on", True):
                rows.append((iid, "-", f"Removed: **{md(was['name'])}**"))
        return rows

    @staticmethod
    def _new(part, one):
        name = f"**{md(one['name'])}**"
        if part == "sounds":
            return f"New sound: {name}" + (f" ({md(one['command'])})" if one["command"] else "") + (f" · {one['chance']}" if one.get("chance") else "")
        if part in ("own_rewards", "rewards"):
            return f"New {'Power-up' if one['bits'] else 'reward'}: {name} ({price_of(one)})"
        return f"New: {name}"

    @staticmethod
    def _changed(part, was, one):
        """The words for what's different about one that was there already, or ""."""
        old, name = f"**{md(was['name'])}**", f"**{md(one['name'])}**"
        if was.get("on", True) and not one.get("on", True):
            return f"{old} is off for now"
        parts = []
        if was["name"] != one["name"]:
            parts.append(f"{old} is now {name}")
        if part == "sounds" and was["command"] != one["command"]:
            parts.append(f"command {md(one['command'])}" if one["command"] else "no command any more")
        if part == "own_commands" and was["text"] != one["text"]:
            parts.append("a new text")
        if part in ("own_rewards", "rewards") and (was["price"], was["bits"]) != (one["price"], one["bits"]):
            parts.append(f"{price_of(was)} → {price_of(one)}")
        if not was.get("on", True) and one.get("on", True):
            parts.append("back again")
        if not parts:
            return ""
        if was["name"] == one["name"]:
            return f"{name}: " + ", ".join(parts)
        return ", ".join(parts)

    def shown(self, now=None):
        """[(group, key, sign, words, off, own words)] as the list shows them: with the user's own words, and those left out.
        Edits of a line whose words changed since are forgotten (only of parts that can be read now: Twitch may be off)."""
        now = self.check() if now is None else now
        notes, rows = self.saved, []
        lines = self.lines(now)
        edits, readable = notes["edits"], self._readable(now)
        for key in [key for key, edit in edits.items() if key.split(":")[0] in readable
                    and not any(k == key and words == edit["was"] for _, k, _, words in lines)]:
            del edits[key]
        for group, key, sign, words in lines:
            edit = edits.get(key, {})
            rows.append((group, key, sign, edit.get("text") or words, bool(edit.get("off")), bool(edit.get("text"))))
        return rows

    def _readable(self, now):
        """The parts whose lines are all known now: what's not among them is really gone."""
        notes = self.saved
        found = {part for group, parts in PARTS.items() if notes["collect"].get(group, True)
                 for part in parts if part in now and part in notes["base"]}
        return found | ({"emotes"} if found & set(PARTS["emotes"]) else set())

    def edit(self, key, text=None, off=None):
        """Other words for a line (""/None: its own again), or leave it out (off)."""
        notes = self.saved
        words = next((words for _, k, _, words in self.lines() if k == key), None)
        if words is None:
            return
        edit = {**notes["edits"].get(key, {}), "was": words}
        if text is not None:
            text = " ".join(text.split())[:300]
            edit.pop("text", None) if not text or text == words else edit.update(text=text)
        if off is not None:
            edit.pop("off", None) if not off else edit.update(off=True)
        if set(edit) == {"was"}:
            notes["edits"].pop(key, None)
        else:
            notes["edits"][key] = edit
        self.plugin.save()

    # ------------------------------------------------------------ lines of the user's own
    def _own(self):
        """[{"id", "text"}] (it was a list of words before 1.10.0)."""
        own = self.saved["own"]
        for n, one in enumerate(own):
            if isinstance(one, str):
                own[n] = {"id": self._new_id("o"), "text": one}
        return own

    def _new_id(self, start):
        notes = self.saved
        notes["made"] = notes.get("made", 0) + 1
        return f"{start}{notes['made']}"

    def add_own(self, text):
        text = " ".join(text.split())[:300]
        if text:
            self._own().append({"id": self._new_id("o"), "text": text})
            self.plugin.save()

    def change_own(self, key, text):
        """key: "own:<id>". Empty text: remove it (and its note)."""
        own = self._own()
        one = next((one for one in own if f"own:{one['id']}" == key), None)
        if one is None:
            return
        text = " ".join(text.split())[:300]
        if text:
            one["text"] = text
        else:
            own.remove(one)
            self.saved["notes"].pop(key, None)
        self.plugin.save()

    # ------------------------------------------------------------ notes under lines
    def note(self, key, text):
        """A note under a line ("": none). It goes when its line goes, and stays when the line gets other words."""
        text = " ".join(text.split())[:300]
        notes = self.saved["notes"]
        if text:
            notes[key] = text
        elif key in notes:
            del notes[key]
        else:
            return
        self.plugin.save()

    # ------------------------------------------------------------ sections, and where the lines are
    def sections(self):
        """[{"id", "name" (only if it has another), "keys", "mine" (a section of the user's own)}] in their order."""
        sections = self.saved["sections"]
        for n, group in enumerate(ORDER):
            if not any(one["id"] == group for one in sections):
                later = next((i for i, one in enumerate(sections) if one["id"] in ORDER[n + 1:]), len(sections))
                sections.insert(later, {"id": group, "keys": []})
        return sections

    @staticmethod
    def name_of(section):
        return section.get("name") or HEADS.get(section["id"], "")

    def layout(self, now=None):
        """[(section, [line])] as it's posted, in order; line: {"key", "group", "sign", "words", "off", "mine", "note"}.
        A line goes where the user put it, or else at the bottom of its own section. Where and notes of lines that are gone
        are forgotten."""
        now = self.check() if now is None else now
        notes = self.saved
        found = {key: {"key": key, "group": group, "sign": sign, "words": words, "off": off, "mine": mine}
                 for group, key, sign, words, off, mine in self.shown(now)}
        for one in self._own():
            key = f"own:{one['id']}"
            found[key] = {"key": key, "group": "own", "sign": "own", "words": one["text"], "off": False, "mine": False}
        readable = self._readable(now) | {"own"}
        gone = lambda key: key not in found and key.split(":")[0] in readable
        sections, changed, placed, out = self.sections(), False, set(), []
        for section in sections:
            keep = [key for key in section["keys"] if not gone(key)]
            if keep != section["keys"]:
                section["keys"], changed = keep, True
            shown = [key for key in keep if key in found and key not in placed]
            placed.update(shown)
            out.append((section, shown))
        own = {section["id"]: shown for section, shown in out}
        for key, line in found.items():
            if key not in placed:
                own[line["group"]].append(key)
        for key in [key for key in notes["notes"] if gone(key)]:
            del notes["notes"][key]
            changed = True
        if changed:
            self.plugin.save()
        return [(section, [{**found[key], "note": notes["notes"].get(key, "")} for key in shown]) for section, shown in out]

    def add_section(self, name):
        name = " ".join(name.split())[:60]
        if not name:
            return None
        section = {"id": self._new_id("s"), "name": name, "keys": [], "mine": True}
        self.sections().insert(0, section)
        self.plugin.save()
        return section["id"]

    def rename_section(self, sid, name):
        """Another name; empty: a section of the user's own keeps its name, one of the standard ones gets its own back."""
        section = next((one for one in self.sections() if one["id"] == sid), None)
        name = " ".join(name.split())[:60]
        if section is None or (not name and section.get("mine")):
            return
        section.pop("name", None) if not name or name == HEADS.get(sid) else section.update(name=name)
        self.plugin.save()

    def remove_section(self, sid):
        """Only one of the user's own: its lines go back to their own sections."""
        sections = self.sections()
        section = next((one for one in sections if one["id"] == sid and one.get("mine")), None)
        if section is not None:
            sections.remove(section)
            self.plugin.save()

    def move(self, key, sid, index):
        """Put a line in a section, as the index-th line there (as it's shown, without the line itself)."""
        layout = self.layout()
        if not any(line["key"] == key for _, lines in layout for line in lines):
            return
        for section, lines in layout:
            keys = [line["key"] for line in lines if line["key"] != key]
            if section["id"] == sid:
                keys.insert(max(0, min(index, len(keys))), key)
            section["keys"] = keys
        self.plugin.save()

    def move_section(self, sid, index):
        sections = self.sections()
        section = next((one for one in sections if one["id"] == sid), None)
        if section is not None:
            sections.remove(section)
            sections.insert(max(0, min(index, len(sections))), section)
            self.plugin.save()

    def standard_order(self):
        """Every line back in its own section, and those in their order; the user's own sections stay (empty), at the end."""
        sections = self.sections()
        for section in sections:
            section["keys"] = []
        standard = {one["id"]: one for one in sections if not one.get("mine")}
        sections[:] = [standard[group] for group in ORDER] + [one for one in sections if one.get("mine")]
        self.plugin.save()

    def count(self, layout=None):
        """How many lines would be posted now."""
        return sum(not line["off"] for _, lines in (layout or self.layout()) for line in lines)

    def clear(self, now=None):
        """Start again from how everything is now (also after posting). The sections stay, empty."""
        notes, now = self.saved, self.now() if now is None else now
        notes["base"].update(now)
        notes.update(since=time.time(), edits={}, own=[], notes={})
        for section in self.sections():
            section["keys"] = []
        self.plugin.save()

    # ------------------------------------------------------------ posting
    def standard_title(self):
        return self._fill_title(self.saved["title"])

    def title(self):
        """This time's title (see set_once), else the standard one."""
        return self._fill_title(self.saved["once"]) if self.saved["once"].strip() else self.standard_title()

    def set_once(self, text):
        """The title of the next post only ("", or the standard one: the standard)."""
        text = " ".join(str(text).split())[:250]
        once = "" if not text or text == self.standard_title() else text
        if once != self.saved["once"]:
            self.saved["once"] = once
            self.plugin.save()

    # ------------------------------------------------------------ an intro and a sign-off (221)
    def words_of(self, which):
        """The intro or the sign-off ("intro" or "outro") of the next post as typed, with its {words}: this time's, else the standard."""
        notes = self.saved
        return notes[which + "_once"] if notes[which + "_once"].strip() else notes[which]

    def text(self, which):
        """The same, with the {words} filled in ("": none)."""
        return self.fill_words(self.words_of(which))[:TEXTS[which]]

    def set_text(self, which, text, once=False):
        """The standard one, or this time's (once: "" or the standard one is the standard)."""
        text = str(text).strip()[:TEXTS[which] * 2]
        if once:
            key, text = which + "_once", "" if text == self.saved[which] else text
        else:
            key = which
        if text != self.saved[key]:
            self.saved[key] = text
            self.plugin.save()

    def fill_words(self, text):
        """{date}, {channel}, {schedule.next}, {goal.1.left}, {quote}… in what the user typed."""
        if not text.strip():
            return ""
        day, plugin = time.localtime(), self.plugin
        text = re.sub(r"\{date\}", f"{day.tm_mday} {time.strftime('%b', day)}", text, flags=re.I)
        part = lambda name: getattr(plugin, name, None)
        values = {"channel": webhook.plain(plugin.streamer or ""),
                  **{f"schedule.{key}": (lambda key=key: webhook.plain(part("schedule").word("schedule." + key)) if part("schedule") else "")
                     for key in ("next", "when", "week", "back")},
                  "goal.*": lambda name: webhook.plain(part("goals").word(name)) if part("goals") else "",
                  "quote": lambda: webhook.plain(part("quotes").word()) if part("quotes") else ""}
        return "\n".join(fill(line, values) for line in text.splitlines()).strip()

    # ------------------------------------------------------------ who a post pings
    def ping(self):
        """(What goes before it in the message, allowed_mentions): only what was chosen can ping."""
        notes = self.saved
        if notes["ping"] in ("everyone", "here"):
            return "@" + notes["ping"], {"parse": ["everyone"]}
        if notes["ping"] == "role" and ROLE.fullmatch(notes["role"]):
            return f"<@&{notes['role']}>", {"parse": [], "roles": [notes["role"]]}
        return "", {"parse": []}

    def ping_name(self):
        """Who gets pinged, for the question before posting."""
        notes = self.saved
        if notes["ping"] in ("everyone", "here"):
            return "@" + notes["ping"] + " gets pinged."
        if notes["ping"] == "role" and ROLE.fullmatch(notes["role"]):
            return f"The role with the id {notes['role']} gets pinged."
        return "Nobody gets pinged."

    def set_ping(self, ping, role=""):
        """Returns why it can't be this, or ""."""
        role = str(role).strip().lstrip("<@&").rstrip(">")
        if ping == "role" and not ROLE.fullmatch(role):
            return "Paste the id of the role: only digits (in Discord: Server Settings › Roles, right-click the role › Copy Role ID)."
        self.saved.update(ping=ping if ping in PING else "", role=role if ping == "role" else self.saved["role"])
        self.plugin.save()
        return ""

    def _fill_title(self, title):
        day = time.localtime()
        return title.replace("{date}", f"{day.tm_mday} {time.strftime('%b', day)}").replace(
            "{channel}", self.plugin.streamer or "")[:250] or "Patch notes"

    def picture_lines(self, layout):
        """What the pictures are made of, read now (on the app's thread): {"emotes": [(name, link)], "first": the picture for the first
        card as ("own", path) / ("emotes", None) / ("sound", (bytes, kind)) or None}."""
        emotes = self.new_emotes() if any(line["key"] == "emotes:new" and not line["off"] for _, lines in layout for line in lines) else []
        choice, first = self.saved["picture"], None
        if choice == "own" and os.path.exists(self.banner):
            first = ("own", self.banner)
        elif choice == "emotes" and emotes:
            first = ("emotes", None)
        elif choice == "sound":
            player = self.plugin.rewards_list.player
            newest = [line["key"][7:] for _, lines in layout for line in lines if line["key"].startswith("sounds:") and line["sign"] == "+" and not line["off"]]
            for sid in reversed(newest):
                try:
                    found = player.picture(sid) if player is not None and hasattr(player, "picture") else None
                except Exception:
                    found = None
                if found:
                    first = ("sound", found)
                    break
        return {"emotes": emotes, "first": first}

    @staticmethod
    def make_pictures(wanted):
        """(In the background.) {"emotes.png": bytes, "first.png": bytes} of what picture_lines() gave (what can't be made is left out)."""
        made = {}
        if wanted["emotes"]:
            faces = []
            for name, link in wanted["emotes"][:MOST_EMOTES]:
                try:
                    faces.append((name, fetch(link) if link else None))
                except (OSError, ValueError):
                    faces.append((name, None))
            try:
                made["emotes.png"] = emote_picture(faces)
            except Exception:
                pass
        first = wanted["first"]
        if first is not None:
            kind, what = first
            data = None
            if kind == "own":
                try:
                    with open(what, "rb") as f:
                        data = as_png(f.read(BIGGEST + 1))
                except OSError:
                    data = None
            elif kind == "sound":
                data = as_png(what[0])
            elif kind == "emotes":
                data = made.pop("emotes.png", None)
            if data:
                made["first.png"] = data
        return made

    @property
    def banner(self):
        return os.path.join(self.api.data_dir, "patchnotes_banner.png")

    def set_banner(self, path):
        """The user's own picture for the first card (as PNG). Returns why it can't be, or ""."""
        try:
            with open(path, "rb") as f:
                data = as_png(f.read(BIGGEST + 1))
        except OSError:
            data = None
        if not data:
            return "That picture can't be read."
        os.makedirs(self.api.data_dir, exist_ok=True)
        with open(self.banner, "wb") as f:
            f.write(data)
        self.saved["picture"] = "own"
        self.plugin.save()
        return ""

    def set_picture(self, choice):
        self.saved["picture"] = choice if choice in PICTURES else ""
        self.plugin.save()

    def messages(self, layout, pictures=None, title=None, call=None, since=None, intro=None, outro=None):
        """[(body, files)] to post: one message for each card, the first with the title (more if it's too long for one). files:
        [(name, bytes)]. A picture for the first card is an embed of its own, with the title, above the words; the new emotes are
        a picture under the section of the emotes (the embed ends there, and the words after it are in the next one). The intro goes
        in the first message, after the ping; the sign-off at the end of the last card (intro, outro: None for the next post's)."""
        pictures = pictures or {}
        intro = self.text("intro") if intro is None else intro
        outro = self.text("outro") if outro is None else outro
        blocks, count = [], 0
        for section, lines in layout:
            said = []
            for line in lines:
                if line["off"]:
                    continue
                words = md(line["words"]) if line["sign"] == "own" else line["words"]
                said.append({"+": "＋ ", "-": "－ ", "~": "✎ ", "own": ""}[line["sign"]] + words +
                            (f"\n　↳ *{md(line['note'])}*" if line["note"] else ""))
            if said:
                count += len(said)
                emotes = any(line["key"] == "emotes:new" and not line["off"] for line in lines) and "emotes.png" in pictures
                blocks.append((f"**{md(self.name_of(section))}**\n" + "\n".join(said), emotes))
        if outro and blocks:
            blocks.append((outro, False))
        cards, card, size = [], [], 0
        for block, emotes in blocks:
            pieces = [block] if len(block) <= LONGEST else [block[i:i + LONGEST] for i in range(0, len(block), LONGEST)]
            for n, piece in enumerate(pieces):
                if card and size + 2 + len(piece) > LONGEST:
                    cards.append(card)
                    card, size = [], 0
                card.append((piece, emotes and n == len(pieces) - 1))
                size += len(piece) + 2
        if card:
            cards.append(card)
        since = time.localtime((self.saved["since"] if since is None else since) or time.time())
        title = self.title() if title is None else title
        if call is None:
            call, allowed = self.ping()
        else:                               # (a change of a post: nobody gets pinged again)
            allowed = {"parse": []}
        out = []
        for n, card in enumerate(cards):
            embeds, files, text = [], [], ""
            if n == 0 and "first.png" in pictures:
                embeds.append({"title": title, "image": {"url": "attachment://first.png"}, "color": PURPLE})
                files.append(("first.png", pictures["first.png"]))
            for piece, emotes in card:
                text = (text + "\n\n" + piece) if text else piece
                if emotes:
                    embeds.append({"description": text, "image": {"url": "attachment://emotes.png"}, "color": PURPLE})
                    files.append(("emotes.png", pictures["emotes.png"]))
                    text = ""
            if text:
                embeds.append({"description": text, "color": PURPLE})
            if n == 0 and "first.png" not in pictures:
                embeds[0]["title"] = title
            if n == len(cards) - 1:
                embeds[-1]["footer"] = {"text": f"{count} change{'s' * (count != 1)} since {since.tm_mday} {time.strftime('%b', since)}"}
            body = {"embeds": embeds, "allowed_mentions": {"parse": []}}
            if n == 0 and (call or intro):     # (only the first one pings; in a forum, it starts the thread)
                body.update(content=" ".join(part for part in (call, intro) if part), allowed_mentions=allowed)
            out.append((body, files))
        return out

    def plain(self, layout):
        """The patch notes as plain text (Copy as text in the preview): for somewhere else."""
        unmark = lambda text: re.sub(r"\\(.)", r"\1", text.replace("**", "")).replace("@\u200b", "@")
        out = [self.title(), ""] + ([unmark(self.text("intro")), ""] if self.text("intro") else [])
        for section, lines in layout:
            said = [line for line in lines if not line["off"]]
            if not said:
                continue
            out.append(unmark(md(self.name_of(section))))
            for line in said:
                out.append({"+": "+ ", "-": "- ", "~": "~ ", "own": "• "}[line["sign"]] + unmark(line["words"]))
                if line["note"]:
                    out.append("   ↳ " + line["note"])
            out.append("")
        if self.text("outro"):
            out.append(unmark(self.text("outro")))
        return "\n".join(out).strip() + "\n"

    @staticmethod
    def _send(link, messages, name):
        """(In the background.) Post them one after the other ([(body, files)]). In a forum channel the first starts a thread called
        name, and the others go in it. Returns {"thread": its id or "", "ids": [the messages' ids], "channel": where they are}."""
        thread, ids, channel = "", [], ""
        for body, files in messages:
            if thread:
                ids.append(outlet.post(outlet.in_thread(link, thread), body, files))
                continue
            try:
                answer = outlet.answer(link, body, files)
                channel = channel or str(answer.get("channel_id") or "")
            except webhook.Forum:
                answer = outlet.answer(link, {**body, "thread_name": name[:100]}, files)
                thread = channel = str(answer.get("channel_id") or "")
                if not thread:
                    break
            ids.append(str(answer.get("id") or ""))
        return {"thread": thread, "ids": [i for i in ids if i], "channel": channel}

    def post(self, told, plan=None):
        """Post the list, then start a new one. told(problem or "", posted count). plan: when it's the planned post (see plan_post());
        with "what" "now" it posts what was in the list when it was planned, and what came after stays in the list."""
        link = outlet.target(self.plugin, "patchnotes", self.link)
        if plan is not None and plan.get("what") == "now" and plan.get("layout") is not None:
            now, layout = plan["now"], plan["layout"]
        else:
            now = self.now()
            layout = self.layout(now)
        count = self.count(layout)
        if not link:
            told(NOT_YET, 0)
            return
        if not count:
            told("There's nothing to post yet.", 0)
            return
        wanted, name = self.picture_lines(layout), self.title()
        intro, outro = self.text("intro"), self.text("outro")
        record = self._record(link, layout, name)
        record.update(intro=intro, outro=outro)

        def work():
            pictures = self.make_pictures(wanted)
            sent = self._send(link, self.messages(layout, pictures, intro=intro, outro=outro), name)
            self._keep_pictures(record["id"], pictures)
            return sent

        def over(sent, error):
            thread = bool(sent and sent["thread"])
            if error is None:
                record.update(ids=sent["ids"], thread=sent["thread"], channel=sent["channel"], pictures=sorted(self._kept_pictures(record["id"])))
                self._remember(record)
            self.problem = "" if error is None else str(error) or "It didn't work."
            if error is None:
                self._clear_posted(now, layout) if plan is not None and plan.get("what") == "now" else self.clear(now)
                self.saved.update(once="", intro_once="", outro_once="")
                if plan is None and self.saved["plan"] and not self.saved["plan"].get("weekly"):
                    self.saved["plan"] = None           # (posted now: the plan is gone)
                self.saved["last"] = {"at": time.time(), "count": count, "thread": thread}
                self.plugin.save()
                self.api.log(f"Patch notes: posted {count} line{'s' * (count != 1)} on Discord" + (" as a new thread" if thread else ""))
            else:
                self.api.log(f"Patch notes: {self.problem}")
            told(self.problem, count if error is None else 0)
        self.api.run_in_background(work, over)

    def _clear_posted(self, now, layout):
        """After posting what was in the list when it was planned: what came after that stays."""
        notes, keys = self.saved, {line["key"] for _, lines in layout for line in lines}
        notes["base"].update(now)
        notes["own"] = [one for one in self._own() if f"own:{one['id']}" not in keys]
        for name in ("edits", "notes"):
            notes[name] = {key: value for key, value in notes[name].items() if key not in keys}
        for section in self.sections():
            section["keys"] = [key for key in section["keys"] if key not in keys]
        notes["since"] = time.time()
        self.plugin.save()

    # ------------------------------------------------------------ post later (220)
    def plan(self):
        """The planned post: {"at", "what" ("then": the list as it is then, "now": only what's in it now), "late" ("post" up to
        LATE late, or "ask"), "weekly", "tries", "next" (not before), "problem" (it gave up: shown with a red ⚠), "asked"}, or None."""
        return self.saved["plan"] or None

    def plan_post(self, at, what="then", late="post", weekly=False):
        """Plan the post for at (time.time()). Returns why it can't, or ""."""
        if at <= time.time():
            return "That time has passed already."
        plan = {"at": float(at), "what": "then" if weekly or what != "now" else "now", "late": late if late in ("post", "ask") else "post",
                "weekly": bool(weekly), "tries": 0, "next": 0, "problem": "", "asked": False}
        if plan["what"] == "now":
            now = self.now()
            layout = self.layout(now)
            if not self.count(layout):
                return "There's nothing in the list now: choose “with what's new by then”."
            plan.update(now=now, layout=json.loads(json.dumps(layout)))
        self.saved["plan"] = plan
        self.plugin.save()
        self.api.log(f"Patch notes: planned for {self.when_text(plan['at'])}" + (", every week" if weekly else ""))
        return ""

    def drop_plan(self):
        if self.saved["plan"]:
            self.saved["plan"] = None
            self.plugin.save()
            self.api.log("Patch notes: the planned post is off")

    @staticmethod
    def when_text(at):
        day, today = datetime.fromtimestamp(at), datetime.now()
        name = {0: "Today", 1: "Tomorrow"}.get((day.date() - today.date()).days, f"{DAYS[day.weekday()]} {day.day} {datetime.strftime(day, '%B')}")
        return f"{name}, {day:%H:%M}"

    def plan_text(self):
        """(The line at the top of the list, more words under it, is it a problem?) or None."""
        plan = self.plan()
        if plan is None:
            return None
        what = "with what's new by then" if plan["what"] == "then" else f"only the {self.count(plan['layout'])} lines in the list when it was planned"
        more = [what, "every week, only when there's something new" if plan["weekly"] else "",
                "if the player isn't running then: asks first" if plan["late"] == "ask" else "", self.ping_name()[:-1].replace(" gets pinged", " is pinged")]
        if plan["problem"]:
            return f"⚠ Planned for {self.when_text(plan['at'])}: not posted", plan["problem"], True
        trying = f" (trying again: {plan['tries']} of {TRIES})" if plan["tries"] else ""
        return f"🕕 Planned: {self.when_text(plan['at'])}{trying}", " · ".join(part for part in more if part), False

    def look_plan(self):
        """(Every second.) Post the planned post when it's time."""
        plan = self.plan()
        if plan is None or plan["problem"] or self._planned_going or time.monotonic() - self._born < AWAKE:
            return
        moment = time.time()
        if moment < plan["at"] or moment < plan["next"]:
            return
        late = moment - plan["at"]
        if late > LATE and not plan["tries"]:
            if plan["weekly"]:
                self._planned_done(f"The planned patch notes of {self.when_text(plan['at'])} weren't posted: the player wasn't running.", True)
            else:
                plan["problem"] = (f"The player wasn't running then, and more than {LATE // 3600} hours later is too late. Post it now, or "
                                   "plan it again.")
                self.plugin.save()
                self._say("Planned patch notes weren't posted: the player wasn't running then.", True)
            return
        if late > GRACE and plan["late"] == "ask" and not plan["asked"] and not plan["tries"]:
            plan["asked"] = True
            self.plugin.save()
            from tkinter import messagebox
            if not messagebox.askyesno("Planned patch notes", f"The patch notes were planned for {self.when_text(plan['at'])}, but the "
                                       "player wasn't running then.\n\nPost them now?", parent=self.api.root):
                self._planned_done("The planned patch notes weren't posted: you said no.", False)
                return
        self._planned_going = True

        def told(problem, count):
            self._planned_going = False
            if self.plan() is not plan:         # (taken off while it was posting)
                return
            if not problem:
                self._planned_done(f"Patch notes posted: {self.saved['posted'][0]['title'] if self.saved['posted'] else ''}", False, True)
            elif problem == "There's nothing to post yet.":
                self._planned_done("Planned patch notes: there was nothing new, so nothing was posted.", False)
            else:
                plan["tries"] += 1
                if plan["tries"] >= TRIES:
                    plan["problem"] = f"Tried {TRIES} times: {problem}"
                    self._say(f"Planned patch notes couldn't be posted: {problem}", True)
                else:
                    plan["next"] = time.time() + TRY_AGAIN
                self.plugin.save()
        self.post(told, plan)

    def _planned_done(self, said, problem, posted=False):
        """The planned post went (or won't): weekly, the same time next week; else the plan is gone."""
        plan = self.plan()
        if plan is not None and plan["weekly"]:
            at = plan["at"]
            while at <= time.time():
                at += WEEK
            plan.update(at=at, tries=0, next=0, problem="", asked=False)
        else:
            self.saved["plan"] = None
        self.plugin.save()
        self._say(said, problem, posted)

    def _say(self, said, problem, posted=False):
        self.api.log(said)
        self.api.flash(("✅ " if posted else "⚠ " if problem else "") + said)
        if posted or problem:
            self.api.notify("Stream helper", said)
        if self.told is not None:
            try:
                self.told(said, problem)
            except Exception:
                self.told = None

    # ------------------------------------------------------------ posted: change or remove afterwards (219)
    def _record(self, link, layout, title):
        """What's kept of a post, to change or remove it later (without the webhook's link: only a fingerprint of it)."""
        call, _allowed = self.ping()
        via = "bot" if outlet.via_bot(link) else "webhook"
        return {"id": self._new_id("p"), "at": time.time(), "title": title, "count": self.count(layout), "via": via,
                "hook": _print(link) if via == "webhook" else "", "bot_channel": link.channel if via == "bot" else "",
                "call": call, "since": self.saved["since"], "ids": [], "thread": "", "channel": "", "pictures": [],
                "layout": [{"name": self.name_of(section), "lines": [{"sign": line["sign"], "words": line["words"], "note": line["note"],
                                                                                **({"key": line["key"]} if line["key"] == "emotes:new" else {})}
                                                                     for line in lines if not line["off"]]}
                           for section, lines in layout if any(not line["off"] for line in lines)]}

    def _remember(self, record):
        posted = self.saved["posted"]
        posted.insert(0, record)
        for gone in posted[MOST_POSTED:]:
            self._forget_pictures(gone["id"])
        del posted[MOST_POSTED:]

    @property
    def _pictures_dir(self):
        return os.path.join(self.api.data_dir, "patchnotes_posted")

    def _keep_pictures(self, pid, pictures):
        """(In the background.) The pictures of a post, so a change can send them again."""
        if not pictures:
            return
        os.makedirs(self._pictures_dir, exist_ok=True)
        for name, data in pictures.items():
            with open(os.path.join(self._pictures_dir, f"{pid}-{name}"), "wb") as f:
                f.write(data)

    def _kept_pictures(self, pid):
        """{name: bytes} of a post's pictures."""
        found = {}
        for name in ("first.png", "emotes.png"):
            path = os.path.join(self._pictures_dir, f"{pid}-{name}")
            if os.path.exists(path):
                with open(path, "rb") as f:
                    found[name] = f.read()
        return found

    def _forget_pictures(self, pid):
        for name in ("first.png", "emotes.png"):
            try:
                os.remove(os.path.join(self._pictures_dir, f"{pid}-{name}"))
            except OSError:
                pass

    def posted(self):
        return list(self.saved["posted"])

    def why_not(self, record):
        """Why this post can't be changed or removed now, or ""."""
        if not record.get("ids"):
            return "Its messages weren't kept (posted before this version)."
        if record["via"] == "bot":
            return "" if outlet.posted_at(self.plugin, record["thread"] or record["bot_channel"]) else \
                "Posted by the Discord bot: turn it on to change this post."
        if not self.link:
            return "Its webhook isn't there any more."
        return "" if _print(self.link) == record["hook"] else "Posted with another webhook than the one now: it can't be changed."

    def where_text(self, record):
        """“#patch-notes · forum thread · 2 cards · pinged @everyone”."""
        parts = []
        if record["via"] == "bot":
            outbox = outlet.bot(self.plugin)
            name = outbox.channel_name(record["bot_channel"]) if outbox is not None else ""
            parts.append(f"#{name}" if name else "by the Discord bot")
        else:
            parts.append("by its webhook")
        if record.get("thread"):
            parts.append("forum thread")
        cards = len(record.get("ids") or ())
        parts.append(f"{cards} card{'s' * (cards != 1)}")
        if record.get("call"):
            pinged = record["call"] if record["call"].startswith("@") else "a role"
            parts.append(f"pinged {pinged}")
        return " · ".join(parts)

    def _target(self, record):
        """Where the post's messages are now (a webhook link or the bot's channel), in the thread if it's one."""
        if record["via"] == "bot":
            return outlet.posted_at(self.plugin, record["thread"] or record["bot_channel"])
        return webhook.in_thread(self.link, record["thread"]) if record.get("thread") else self.link

    def change(self, pid, title, layout, picture, told, intro=None, outro=None):
        """Change a post in place: its title, its lines (layout as kept: [{"name", "lines": [{"sign", "words", "note"}]}]), its
        picture ("keep", "none", or a file) and its intro and sign-off (None: as they were; with {words}). Nobody is pinged again.
        told(problem or "")."""
        record = next((one for one in self.saved["posted"] if one["id"] == pid), None)
        if record is None:
            told("That post isn't in the list any more.")
            return
        why = self.why_not(record)
        if why:
            told(why)
            return
        where = self._target(record)
        sections = [({"id": f"s{n}", "name": part["name"]}, [{"key": "", **line, "off": False} for line in part["lines"]])
                    for n, part in enumerate(layout)]
        pictures = self._kept_pictures(pid)
        if picture == "none":
            pictures.pop("first.png", None)
        elif picture not in ("keep", "", None):
            try:
                with open(picture, "rb") as f:
                    made = as_png(f.read(BIGGEST + 1))
            except OSError:
                made = None
            if not made:
                told("That picture can't be read.")
                return
            pictures["first.png"] = made
        title = " ".join(str(title).split())[:250] or record["title"]
        intro = record.get("intro", "") if intro is None else self.fill_words(intro)[:TEXTS["intro"]]
        outro = record.get("outro", "") if outro is None else self.fill_words(outro)[:TEXTS["outro"]]
        messages = self.messages(sections, pictures, title, record.get("call", ""), record.get("since"), intro, outro)
        if not any(lines for _, lines in sections):
            told("Nothing would be left: use Remove to take the post away.")
            return

        def work():
            ids = list(record["ids"])
            kept = []
            for n, (body, files) in enumerate(messages):
                if n < len(ids):
                    body = {"content": "", **body}        # (an intro taken away goes)
                    outlet.edit(where, ids[n], body if files else {**body, "attachments": []}, files)     # (no files: the old ones go)
                    kept.append(ids[n])
                else:
                    kept.append(outlet.post(where, body, files))
            for extra in ids[len(messages):]:
                try:
                    outlet.remove(where, extra)
                except OSError:
                    pass
            self._forget_pictures(pid)
            self._keep_pictures(pid, pictures)
            return kept

        def over(kept, error):
            if error is None:
                record.update(title=title, intro=intro, outro=outro, layout=layout, ids=[i for i in kept if i], pictures=sorted(pictures),
                              count=sum(len(part["lines"]) for part in layout))
                self.plugin.save()
                self.api.log(f"Patch notes: changed “{title}” on Discord")
            told("" if error is None else str(error) or "It didn't work.")
        self.api.run_in_background(work, over)

    def remove_post(self, pid, told):
        """Take every message of a post away. told(problem or "", it was a thread)."""
        record = next((one for one in self.saved["posted"] if one["id"] == pid), None)
        if record is None:
            told("That post isn't in the list any more.", False)
            return
        why = self.why_not(record)
        if why:
            told(why, False)
            return
        where = self._target(record)

        def work():
            for message in reversed(record["ids"]):
                try:
                    outlet.remove(where, message)
                except OSError as exc:
                    if "isn't there any more" not in str(exc):
                        raise
        def over(_answer, error):
            if error is None:
                self.saved["posted"] = [one for one in self.saved["posted"] if one["id"] != pid]
                self._forget_pictures(pid)
                self.plugin.save()
                self.api.log(f"Patch notes: removed “{record['title']}” from Discord")
            told("" if error is None else str(error) or "It didn't work.", bool(record.get("thread")))
        self.api.run_in_background(work, over)

    def look(self, done):
        """What a post would be now, for the preview: done(layout, [(body, files)]), once the pictures are made."""
        layout = self.layout()
        wanted = self.picture_lines(layout)
        self.api.run_in_background(lambda: self.make_pictures(wanted),
                                   lambda pictures, error: done(layout, self.messages(layout, pictures or {})))

    def test(self, told):
        link = outlet.target(self.plugin, "patchnotes", self.link)
        if not link:
            told(NOT_YET)
            return
        body = {"embeds": [{"title": "Patch notes", "description": "The patch notes will be posted here.", "color": PURPLE}],
                "allowed_mentions": {"parse": []}}
        self.api.run_in_background(lambda: self._send(link, [(body, [])], "Patch notes (a test)"), lambda thread, error: told(
            str(error) if error else "Sent, as a new thread: it's a forum channel." if thread else "Sent."))
