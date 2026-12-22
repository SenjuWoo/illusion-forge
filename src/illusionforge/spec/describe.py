"""Turn a loaded card summary back into prompt words and a spec.

This is the inverse of the prompt compiler, for AI round-trips: describe a
card you have, get a prompt plus the exact field values that were on it.
Slider and color values in the spec are copied from the card. Prompt color
and height words are the nearest phrase-table word, and are omitted when no
table word is close, so the sentence never claims a shade the card does
not have. Nothing here writes a file.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from illusionforge.cards.edit import color4
from illusionforge.cards.load import load_card
from illusionforge.spec.compile import _BODY, _BUST, _COLORS, _FACE, _HEIGHT, _SKIN
from illusionforge.spec.sliders import names

_GAME_WORDS = {"kk": "koikatsu", "hs2": "honey select 2"}


def _rgb(value: Any) -> list[float] | None:
    if value is None:
        return None
    try:
        return color4(value)
    except (TypeError, ValueError):
        return None


def _nearest_word(value: Any, table: list[tuple[str, list[float]]], max_distance: float) -> str | None:
    rgb = _rgb(value)
    if rgb is None:
        return None
    best_word: str | None = None
    best_distance = math.inf
    for word, color in table:
        distance = math.sqrt(sum((rgb[i] - float(color[i])) ** 2 for i in range(3)))
        if distance < best_distance:
            best_word, best_distance = word, distance
    return best_word if best_distance <= max_distance else None


def _height_word(value: Any) -> str | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    phrase, best = min(_HEIGHT, key=lambda item: abs(item[1] - number))
    return phrase if abs(best - number) <= 0.12 else None


def _named(game: Any, part: str, shape: list[Any]) -> dict[str, float]:
    """Every value under its slider name; an index past the table keeps its number."""
    labels = names(str(game), part) if game in _GAME_WORDS else []
    return {labels[i] if i < len(labels) else str(i): round(float(value), 4) for i, value in enumerate(shape)}


def describe_summary(summary: dict[str, Any], path: str | Path | None = None) -> dict[str, Any]:
    """Build prompt text and an exact spec from a card ``summary()`` dict."""
    game = summary.get("game")
    colors = summary.get("colors") or {}
    name = summary.get("name") or {}
    sex = summary.get("sex")
    sex_int = sex if isinstance(sex, int) and not isinstance(sex, bool) else None
    face_shape = summary.get("face_shape") or []
    body_shape = summary.get("body_shape") or []

    attrs: list[str] = []
    fullname = str(name.get("fullname") or "").strip().replace('"', "")
    if fullname:
        attrs.append(f'named "{fullname}"')
    hair_word = _nearest_word(colors.get("hair"), list(_COLORS.items()), 0.35)
    if hair_word:
        attrs.append(f"{hair_word} hair")
    eye_word = _nearest_word(colors.get("eye"), list(_COLORS.items()), 0.35)
    if eye_word:
        attrs.append(f"{eye_word} eyes")
    skin_word = _nearest_word(colors.get("skin"), list(_SKIN), 0.30)
    if skin_word:
        attrs.append(skin_word)

    face_sliders = _named(game, "face", face_shape)
    body_sliders = _named(game, "body", body_shape)
    for rows, values in ((_FACE, face_sliders), (_BODY, body_sliders)):
        for phrases, sliders, delta in rows:
            held = [values[name] for name in sliders.get(str(game), ()) if name in values]
            if held and (min(held) >= 0.65 if delta > 0 else max(held) <= 0.35):
                attrs.append(phrases[0])
    if "BustSize" in body_sliders:
        phrases, _value = min(_BUST, key=lambda row: abs(row[1] - body_sliders["BustSize"]))
        attrs.append(phrases[0])
    if "Height" in body_sliders:
        word = _height_word(body_sliders["Height"])
        if word:
            attrs.append(word)

    lead = _GAME_WORDS.get(str(game), str(game))
    if sex_int == 1:
        lead += " female"
    elif sex_int == 0:
        lead += " male"
    prompt = lead + (", " + ", ".join(attrs) if attrs else "")

    notes = [
        "Derived from fields stored on the card. Spec slider and color values are exact; prompt color and height words are the nearest phrase-table word and are omitted when none is close.",
        "Applying this spec with apply writes those field values on a copy of a card. It is not a claim about a rendered likeness, and visual_checked stays false.",
    ]
    spec = {
        "game": game,
        "face_sliders": face_sliders,
        "body_sliders": body_sliders,
        "hair_color": _rgb(colors.get("hair")),
        "eye_color": _rgb(colors.get("eye")),
        "skin_color": _rgb(colors.get("skin")),
        "eyebrow_color": _rgb(colors.get("eyebrow")),
        "name": {
            "firstname": str(name.get("firstname") or ""),
            "lastname": str(name.get("lastname") or ""),
            "nickname": str(name.get("nickname") or ""),
            "fullname": fullname,
        },
        "sex": sex_int,
        "clothes": [],
        "unmapped": [],
        "notes": notes,
    }
    return {
        "game": game,
        "path": str(path) if path else summary.get("path"),
        "prompt": prompt,
        "spec": spec,
        "name": spec["name"],
        "sex": sex_int,
        "personality": summary.get("personality"),
        "face_slider_count": summary.get("face_slider_count", len(face_shape)),
        "body_slider_count": summary.get("body_slider_count", len(body_shape)),
        "notes": notes,
        "visual_checked": False,
    }


def describe_card(path: str | Path) -> dict[str, Any]:
    """Load a card and describe it. The card file is not modified."""
    card = load_card(path)
    return describe_summary(card.summary(), path=getattr(card, "path", None) or path)
