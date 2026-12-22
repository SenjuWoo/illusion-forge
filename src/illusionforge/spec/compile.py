"""Turn a short English prompt into a character spec.

This is a fixed phrase table, not a model. Every number is a starting slider
position. It does not mean the finished character looks like the sentence.
Clothing words stay unmapped until a live catalog supplies a slot and an id.
"""

from __future__ import annotations

import re
from typing import Any


# Channels are 0-1. These are prompt colors, not samples taken from a card.
_COLORS: dict[str, list[float]] = {
    "black": [0.05, 0.05, 0.05, 1.0],
    "brown": [0.28, 0.14, 0.08, 1.0],
    "blonde": [0.86, 0.72, 0.35, 1.0],
    "blond": [0.86, 0.72, 0.35, 1.0],
    "red": [0.55, 0.08, 0.08, 1.0],
    "blue": [0.10, 0.20, 0.70, 1.0],
    "green": [0.10, 0.45, 0.20, 1.0],
    "pink": [0.85, 0.35, 0.55, 1.0],
    "white": [0.90, 0.90, 0.90, 1.0],
    "purple": [0.40, 0.15, 0.55, 1.0],
    "grey": [0.50, 0.50, 0.50, 1.0],
    "gray": [0.50, 0.50, 0.50, 1.0],
    "silver": [0.75, 0.75, 0.80, 1.0],
    "orange": [0.80, 0.35, 0.08, 1.0],
    "teal": [0.10, 0.50, 0.50, 1.0],
}

_SKIN: tuple[tuple[str, list[float]], ...] = (
    ("pale skin", [0.98, 0.90, 0.86, 1.0]),
    ("fair skin", [0.96, 0.84, 0.78, 1.0]),
    ("tan skin", [0.72, 0.52, 0.38, 1.0]),
    ("tanned skin", [0.72, 0.52, 0.38, 1.0]),
    ("dark skin", [0.35, 0.24, 0.18, 1.0]),
)

_BIG = ("big", "large", "huge")
_SMALL = ("small", "tiny")


def _phrases(sizes: tuple[str, ...], nouns: tuple[str, ...], *extra: str) -> tuple[str, ...]:
    return tuple(f"{size} {noun}" for size in sizes for noun in nouns) + extra


def _both(*sliders: str) -> dict[str, tuple[str, ...]]:
    return {"kk": sliders, "hs2": sliders}


_ASS = ("ass", "butt", "booty", "bottom")
_THIGHS = {"kk": ("ThighUpW", "ThighLowW"), "hs2": ("ThighUp", "ThighLow")}

# Phrases, slider names per game, delta from the middle (make adds the delta to
# the base card's own value). A game that is missing has no slider for it.
_Row = tuple[tuple[str, ...], dict[str, tuple[str, ...]], float]

_FACE: tuple[_Row, ...] = (
    (("wide face", "round face", "chubby face"), _both("FaceBaseW"), 0.25),
    (("narrow face", "slim face", "small face"), _both("FaceBaseW"), -0.25),
    (_phrases(_BIG, ("eyes",)), _both("EyeW", "EyeH"), 0.20),
    (_phrases(_SMALL, ("eyes",)), _both("EyeW", "EyeH"), -0.20),
    (_phrases(_SMALL, ("nose",)), {"hs2": ("NoseAllW",)}, -0.20),
    (_phrases(_BIG, ("nose",)), {"hs2": ("NoseAllW",)}, 0.20),
    (_phrases((*_BIG, "full", "thick"), ("lips",)), {"hs2": ("MouthH",)}, 0.20),
    (_phrases((*_SMALL, "thin"), ("lips",)), {"hs2": ("MouthH",)}, -0.20),
    (("wide mouth", "big mouth", "large mouth"), _both("MouthW"), 0.20),
    (("small mouth", "narrow mouth", "tiny mouth"), _both("MouthW"), -0.20),
    (("long ears", "big ears", "large ears"), _both("EarSize"), 0.20),
    (_phrases(_SMALL, ("ears",)), _both("EarSize"), -0.20),
)

_BODY: tuple[_Row, ...] = (
    (_phrases(("narrow", "slim", "thin", "tiny", "small"), ("waist",), "hourglass figure"), _both("WaistUpW"), -0.25),
    (("wide waist", "thick waist"), _both("WaistUpW"), 0.25),
    (("wide hips", "big hips", "thick hips", "hourglass figure"), _both("WaistLowW"), 0.25),
    (("narrow hips", "slim hips"), _both("WaistLowW"), -0.25),
    (_phrases((*_BIG, "fat", "round", "plump", "thick"), _ASS), _both("Hip"), 0.25),
    (_phrases((*_SMALL, "flat"), _ASS), _both("Hip"), -0.25),
    (("thick thighs", "big thighs", "plump thighs", "thick legs"), _THIGHS, 0.25),
    (("thin thighs", "slim thighs", "thin legs", "slim legs"), _THIGHS, -0.25),
    (("broad shoulders", "wide shoulders"), _both("BodyShoulderW"), 0.25),
    (("narrow shoulders",), _both("BodyShoulderW"), -0.25),
    (("puffy nipples", "puffy areolas", "puffy areolae"), _both("AreolaBulge"), 0.30),
    (("big nipples", "large nipples", "thick nipples"), _both("NipWeight"), 0.30),
)

# Absolute values, first match wins.
_BREASTS = ("breasts", "breast", "boobs", "tits", "bust", "chest", "bosom")
_BUST: tuple[tuple[tuple[str, ...], float], ...] = (
    (_phrases(("huge", "massive", "giant", "gigantic", "enormous"), _BREASTS), 1.0),
    (_phrases(("big", "large", "full", "heavy"), _BREASTS, "busty", "big breasted", "large breasted"), 0.8),
    (_phrases(("medium", "average"), _BREASTS), 0.5),
    (_phrases((*_SMALL, "petite"), _BREASTS), 0.2),
    (("flat chest", "flat chested"), 0.0),
)
_AREOLA: tuple[tuple[tuple[str, ...], float], ...] = (
    (_phrases((*_BIG, "wide"), ("areolas", "areolae")), 0.9),
    (_phrases(_SMALL, ("areolas", "areolae")), 0.2),
)

# Words that may sit between a color and "hair": "red long wavy hair".
HAIR_STYLE = (
    "long", "short", "medium", "very", "shoulder", "length", "curly", "straight", "wavy", "messy", "spiky",
    "fluffy", "silky", "shiny", "thick", "thin", "braided", "tied", "and",
)

_CLOTHES = (
    "school uniform",
    "uniform",
    "dress",
    "swimsuit",
    "naked",
    "nude",
    "lingerie",
    "shirt",
    "skirt",
    "pants",
    "socks",
    "shoes",
)

# Words that set the sex byte. The female list is checked first, so a prompt
# with both ("a woman and a man") is sex 1, as before. They are also stop words
# in the library search: "girl" is a request for a female card, not for a card
# whose name contains Girl.
FEMALE_WORDS = ("female", "woman", "women", "girl", "girls", "lady", "ladies")
MALE_WORDS = ("male", "man", "men", "boy", "boys", "guy", "guys")

_HEIGHT = (
    ("very short", 0.15),
    ("average height", 0.50),
    ("tall", 0.85),
    ("short", 0.25),
)

# The word after a height phrase. "short hair" is not a height.
_NOT_HEIGHT = {
    "hair", "hairs", "bangs", "fringe", "bob", "cut",
    "skirt", "dress", "sleeve", "sleeves", "nails", "nail",
    "socks", "pants", "shorts", "boots", "heels", "stockings",
    "top", "jacket", "coat", "gloves", "shirt",
}


_TITLES = {"kk": "Koikatsu", "hs2": "Honey Select 2"}


def detect_game(prompt: str, explicit: str | None = None) -> str:
    """Use --game when it is present. Otherwise read the prompt. Do not guess."""
    if explicit:
        game = explicit.strip().lower()
        if game not in ("kk", "hs2", "koikatsu", "honeyselect2"):
            raise ValueError("game must be kk or hs2")
        return "kk" if game in ("kk", "koikatsu") else "hs2"
    text = prompt.lower()
    hs2 = bool(re.search(r"\b(hs2|honey\s*select(?:\s*2)?|honeyselect2)\b", text))
    kk = bool(re.search(r"\b(koikatsu|koikatu|kk)\b", text))
    if hs2 and kk:
        raise ValueError("the prompt names both games; pass --game kk or --game hs2")
    if hs2:
        return "hs2"
    if kk:
        return "kk"
    raise ValueError("pass --game kk or --game hs2; the prompt did not name a game")


def _has(text: str, phrase: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text) is not None


def words_of(prompt: str) -> str:
    """Lowercase, single spaces, and "red-haired" or "large-breasted" as separate words."""
    return " ".join(re.sub(r"(?<=\w)-(?=\w)", " ", prompt.lower()).split())


def _first(text: str, table: tuple[tuple[tuple[str, ...], float], ...]) -> float | None:
    return next((value for phrases, value in table if any(_has(text, phrase) for phrase in phrases)), None)


def _color_of(text: str, color: str, noun: str) -> bool:
    """True for "red hair", "red wavy hair", "red haired" and "hair is red"."""
    if noun == "hair":
        between, ending, verb = r"(?:\s+(?:" + "|".join(HAIR_STYLE) + r"))*", "(?:hair|haired)", "is"
    else:
        between, ending, verb = "", "(?:eyes|eyed)", "are"
    pattern = rf"(?<!\w){color}{between}\s+{ending}(?!\w)"
    return re.search(pattern, text) is not None or _has(text, f"{noun} {verb} {color}")


def _next_word(text: str, end: int) -> str:
    rest = text[end:].lstrip()
    token = rest.split(" ", 1)[0] if rest else ""
    return token.strip(".,;:!?\"'-")


def _is_height(text: str, phrase: str) -> bool:
    """True when any copy of the phrase is not naming hair or clothing.

    The first match is not enough: "short hair who is short" is still short.
    """
    pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"
    for match in re.finditer(pattern, text):
        if _next_word(text, match.end()) not in _NOT_HEIGHT:
            return True
    return False


# named "First Last", or unquoted: the capitalized words that follow, else the one next word.
_NAME = re.compile(
    r"""\b(?i:named|called|name)\s+["\u201c](?P<quoted>[^"\u201d]+)["\u201d]"""
    r"""|\b(?i:named|called)\s+(?P<plain>[^\W\d_a-z][\w'\-]*(?:\s+[^\W\d_a-z][\w'\-]*){0,3}|[\w'\-]+)"""
)


def split_name(prompt: str) -> tuple[str, str]:
    """The name a prompt gives, and the prompt without it: a name is not a description."""
    match = _NAME.search(prompt)
    if not match:
        return "", prompt
    name = " ".join((match.group("quoted") or match.group("plain")).split())
    return name, f"{prompt[:match.start()]} , {prompt[match.end():]}"


def _split_name(full: str) -> dict[str, str]:
    parts = full.split(" ")
    if len(parts) >= 2:
        return {
            "firstname": " ".join(parts[:-1]),
            "lastname": parts[-1],
            "nickname": "",
            "fullname": full,
        }
    return {"firstname": full, "lastname": "", "nickname": "", "fullname": full}


def compile_prompt(prompt: str, game: str | None = None) -> dict[str, Any]:
    """Build a spec. Unmapped phrases are listed instead of being invented as ids."""
    chosen = detect_game(prompt, game)
    given, described = split_name(prompt)
    text = words_of(described)
    face: dict[str, float] = {}
    body: dict[str, float] = {}
    unmapped: list[dict[str, str]] = []
    notes = [
        "Slider numbers are a deterministic starting point from a phrase table.",
        "They are not a claim that the character looks like the prompt.",
        "sex 1 and sex 0 are the only sex bytes in the indexed character cards.",
    ]

    for rows, target in ((_FACE, face), (_BODY, body)):
        for phrases, sliders, delta in rows:
            hit = next((phrase for phrase in phrases if _has(text, phrase)), None)
            if hit is None:
                continue
            if chosen not in sliders:
                unmapped.append({"text": hit, "reason": f"{_TITLES[chosen]} has no slider for that phrase"})
            for slider in sliders.get(chosen, ()):
                target[slider] = max(0.0, min(1.0, target.get(slider, 0.5) + delta))
    bust = _first(text, _BUST)
    if bust is not None:
        body["BustSize"] = bust
    areola = _first(text, _AREOLA)
    for phrase, value in _HEIGHT:
        if _is_height(text, phrase):
            body["Height"] = value
            break

    hair = None
    eyes = None
    for name, color in _COLORS.items():
        if hair is None and _color_of(text, name, "hair"):
            hair = list(color)
        if eyes is None and _color_of(text, name, "eyes"):
            eyes = list(color)

    skin = None
    for phrase, color in _SKIN:
        if _has(text, phrase):
            skin = list(color)
            break

    name = {"firstname": "", "lastname": "", "nickname": "", "fullname": ""}
    if given:
        name = _split_name(given)

    sex = None
    if any(_has(text, word) for word in FEMALE_WORDS):
        sex = 1
    elif any(_has(text, word) for word in MALE_WORDS):
        sex = 0
    if _has(text, "loli") or _has(text, "child"):
        unmapped.append({
            "text": "age-ambiguous word",
            "reason": "sex was not inferred from loli or child",
        })

    covered: list[tuple[int, int]] = []
    for phrase in sorted(_CLOTHES, key=len, reverse=True):
        # One entry per phrase. A later "uniform" still counts after "school uniform".
        found = False
        for match in re.finditer(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text):
            span = match.span()
            if any(span[0] >= start and span[1] <= end for start, end in covered):
                continue
            covered.append(span)
            found = True
        if found:
            unmapped.append({
                "text": phrase,
                "reason": "no installed catalog; clothing ids are not guessed",
            })

    return {
        "game": chosen,
        "face_sliders": face,
        "body_sliders": body,
        "fields": {} if areola is None else {"body.areolaSize": areola},
        "hair_color": hair,
        "eye_color": eyes,
        "skin_color": skin,
        "name": name,
        "sex": sex,
        "clothes": [],
        "unmapped": unmapped,
        "notes": notes,
    }
