"""The ready-made reward “Say cheese!” (Rewards › Add a reward › Say cheese!): it takes a screenshot, flashes white, and shows that
screenshot on stream for a while as a photo in a white frame, a bit tilted. It needs three sources in OBS, which it can add to the scene
that's on: a white flash, the photo (an image source) and its frame (a PNG that's made here)."""

import math
import os

from .actions import new_action, say
from .rewards import new_reward

FLASH, PHOTO, FRAME = "Say cheese: flash", "Say cheese: photo", "Say cheese: frame"
WIDE = 0.5                      # of the canvas: how wide the photo is
TILT = -4.0                     # degrees
EDGE, BOTTOM = 0.035, 0.12      # the white edge around it, and under it (of the photo's width)
SECONDS = 10


def reward(plugin):
    """The reward, with what it does."""
    player = plugin.player
    click = next((one for one in (player.sounds() if player is not None else ())
                  if any(word in one["name"].casefold() for word in ("camera", "shutter", "click", "cheese", "photo"))), None)
    actions = [{**new_action("screenshot"), "say": False}]
    if click is not None:
        actions.append({"do": "sound", "what": "sound:" + click["id"], "name": click["name"]})
    actions += [
        {**new_action("source"), "source": FLASH, "show": True, "seconds": 1},
        {**new_action("picture"), "source": PHOTO, "to": "just", "seconds": SECONDS + 1},
        {**new_action("source"), "source": PHOTO, "show": True, "seconds": SECONDS},
        {**new_action("source"), "source": FRAME, "show": True, "seconds": SECONDS},
        say("📸 Say cheese, {user}! Screenshot #{shot.number}"),
    ]
    return new_reward("Say cheese!", *actions, price=300, cooldown=60, about="Takes a photo of the stream, and shows it for a moment")


def frame_png(path, width, height):
    """The white frame, with a see-through hole for the photo (width × height pixels), more white under it."""
    from PIL import Image, ImageDraw
    edge, bottom = round(width * EDGE), round(width * BOTTOM)
    image = Image.new("RGBA", (width + 2 * edge, height + edge + bottom), (244, 241, 234, 255))
    ImageDraw.Draw(image).rectangle((edge, edge, edge + width - 1, edge + height - 1), fill=(0, 0, 0, 0))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    image.save(path)
    return image.size, (edge, bottom)


def add_sources(plugin, done):
    """Put the three sources (hidden) in the scene that's on in OBS. done(problems): [] if they're all there."""
    effects = plugin.effects
    if effects is None or not hasattr(effects, "add_source") or not effects.connected:
        done(["OBS isn't connected (with OBS overlay 1.11.0 or newer)"])
        return
    canvas_w, canvas_h = effects.known.get("canvas") or (1920, 1080)
    width = round(canvas_w * WIDE)
    height = round(width * canvas_h / canvas_w)
    path = os.path.join(plugin.api.data_dir, "say cheese frame.png")
    try:
        size, (edge, bottom) = frame_png(path, width, height)
    except OSError as exc:
        done([f"the frame can't be made: {exc}"])
        return
    middle = (canvas_w / 2, canvas_h * 0.48)
    # The photo's middle is above the frame's (there's more white under it), turned with it.
    up = (bottom - edge) / 2
    a = math.radians(TILT)
    photo_at = (middle[0] + up * math.sin(a), middle[1] - up * math.cos(a))
    centred = {"alignment": 0, "rotation": TILT}
    problems, left = [], [3]

    def one_done(problem):
        if problem:
            problems.append(problem)
        left[0] -= 1
        if not left[0]:
            done(problems)
    effects.add_source(PHOTO, "image_source", {"file": ""}, {**centred, "positionX": photo_at[0], "positionY": photo_at[1],
                                                            "boundsType": "OBS_BOUNDS_STRETCH", "boundsWidth": width,
                                                            "boundsHeight": height, "boundsAlignment": 0}, one_done)
    effects.add_source(FRAME, "image_source", {"file": os.path.abspath(path)}, {**centred, "positionX": middle[0], "positionY": middle[1]},
                       one_done)
    effects.add_source(FLASH, "color_source_v3", {"color": 0xFFFFFFFF, "width": canvas_w, "height": canvas_h}, None, one_done)
