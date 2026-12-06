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
from illusionforge.spec.compile import _COLORS, _FACE, _HEIGHT, _SKIN
from illusionforge.spec.sliders import face_name_index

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

    face_sliders: dict[str, Any] = {}
    if game == "hs2":
        name_index = face_name_index()
        by_index = {index: label for label, index in name_index.items()}
        for index in sorted(by_index):
            if index < len(face_shape):
                face_sliders[by_index[index]] = round(float(face_shape[index]), 4)
        for phrases, slider, delta in _FACE:
            index = name_index.get(slider)
            if index is None or index >= len(face_shape):
                continue
            value = float(face_shape[index])
            if delta > 0 and value >= 0.65:
                attrs.append(phrases[0])
            elif delta < 0 and value <= 0.35:
                attrs.append(phrases[0])
    else:
        face_sliders = {str(i): round(float(v), 4) for i, v in enumerate(face_shape)}

    body_sliders: dict[str, Any] = {}
    if game == "kk" and body_shape:
        try:
            body_sliders["height"] = round(float(body_shape[0]), 4)
        except (TypeError, ValueError):
            pass
        word = _height_word(body_shape[0])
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
    if game != "hs2":
        notes.append("Koikatsu face values are numeric indexes into this card's face length; there is no verified name map to invert.")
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
