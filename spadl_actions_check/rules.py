from decimal import Decimal
from typing import Optional

MAX_BYTES = 1000000
MAX_UINT_CHARS = 18
MAX_DECIMAL_CHARS = 30
DIGITS = "0123456789"

FIELD_LENGTH = Decimal("105")
FIELD_WIDTH = Decimal("68")
MIN_PERIOD = 1
MAX_PERIOD = 5

ACTIONTYPES = (
    "pass", "cross", "throw_in", "freekick_crossed", "freekick_short", "corner_crossed", "corner_short",
    "take_on", "foul", "tackle", "interception", "shot", "shot_penalty", "shot_freekick", "keeper_save",
    "keeper_claim", "keeper_punch", "keeper_pick_up", "clearance", "bad_touch", "non_action", "dribble", "goalkick",
)
RESULTS = ("fail", "success", "offside", "owngoal", "yellow_card", "red_card")
BODYPARTS = ("foot", "head", "other", "head/other", "foot_left", "foot_right")

DRIBBLE = ACTIONTYPES.index("dribble")
FOOT = BODYPARTS.index("foot")
SUCCESS = RESULTS.index("success")
SHOT_TYPES = tuple(ACTIONTYPES.index(n) for n in ("shot", "shot_penalty", "shot_freekick"))
FOUL_TYPES = (ACTIONTYPES.index("foul"),)
OFFSIDE_TYPES = tuple(ACTIONTYPES.index(n) for n in ("pass", "cross", "freekick_crossed", "freekick_short", "corner_crossed", "corner_short"))
RESULT_TYPES = (
    (RESULTS.index("owngoal"), SHOT_TYPES, "owngoal is only allowed on a shot, shot_penalty or shot_freekick"),
    (RESULTS.index("yellow_card"), FOUL_TYPES, "yellow_card is only allowed on a foul"),
    (RESULTS.index("red_card"), FOUL_TYPES, "red_card is only allowed on a foul"),
    (RESULTS.index("offside"), OFFSIDE_TYPES, "offside is only allowed on a pass, cross, freekick_crossed, freekick_short, corner_crossed or corner_short"),
)


def parse_uint(text: str) -> Optional[int]:
    if not 0 < len(text) <= MAX_UINT_CHARS or any(ch not in DIGITS for ch in text):
        return None
    return int(text)


def parse_decimal(text: str) -> Optional[Decimal]:
    """Read a plain decimal number: optional minus, digits, and optionally a dot with digits. No exponent, NaN or Infinity."""
    body = text[1:] if text.startswith("-") else text
    if not 0 < len(text) <= MAX_DECIMAL_CHARS:
        return None
    whole, dot, frac = body.partition(".")
    if whole == "" or any(ch not in DIGITS for ch in whole) or (dot != "" and (frac == "" or any(ch not in DIGITS for ch in frac))):
        return None
    return Decimal(text)
