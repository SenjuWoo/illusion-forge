"""Apply a character spec to a loaded card.

The spec may only touch fields this module can see on that card. A missing
field is reported in ``skipped`` and left unchanged. Nothing here writes a file.
"""

from __future__ import annotations

import math
import re
from typing import Any

from illusionforge.cards.resolver import HAIR, KK_CLOTHES
from illusionforge.logutil import debug
from illusionforge.spec.sliders import resolve

# Iris colour key per game: Koikatsu pupil[].baseColor, Honey Select 2 pupil[].pupilColor.
EYE_COLOR_KEYS = ("baseColor", "pupilColor")


def eye_color(face: Any) -> Any:
    """The first pupil entry's iris colour, under whichever key the card uses."""
    pupil = face.get("pupil") if isinstance(face, dict) else None
    entry = pupil[0] if isinstance(pupil, list) and pupil else pupil
    if not isinstance(entry, dict):
        return None
    for key in EYE_COLOR_KEYS:
        if isinstance(entry.get(key), list):
            return entry[key]
    return None


def clamp01(value: float) -> float:
    number = float(value)
    if number < 0.0:
        return 0.0
    if number > 1.0:
        return 1.0
    return number


def color4(value: Any) -> list[float]:
    """Accept [r,g,b], [r,g,b,a], or {r,g,b,a}. Channels above 1 are 0-255."""
    if isinstance(value, dict):
        channels = [value.get("r", 0), value.get("g", 0), value.get("b", 0), value.get("a", 1)]
    elif isinstance(value, (list, tuple)) and len(value) >= 3:
        channels = list(value[:4])
        if len(channels) == 3:
            channels.append(1.0)
    else:
        raise ValueError("color must be a 3 or 4 channel list or an r,g,b,a object")
    numbers = [float(channel) for channel in channels]
    if any(channel > 1.0 for channel in numbers):
        numbers = [channel / 255.0 for channel in numbers]
    return [clamp01(channel) for channel in numbers]


def _apply_sliders(card: Any, part: str, sliders: dict[str, Any], applied: list[dict[str, Any]], skipped: list[dict[str, Any]]) -> bool:
    """Write named or indexed sliders. True when a value lies outside the stock 0..1 range.

    Nothing is clamped: SliderUnlocker cards carry values such as 1.4 or -0.3,
    and pulling those back to 0..1 changes the character.
    """
    key_name = "shapeValueFace" if part == "face" else "shapeValueBody"
    owner = card.peek_face() if part == "face" else card.peek_body()
    shape = owner.get(key_name) if isinstance(owner, dict) else None
    if not isinstance(shape, list):
        skipped.append({"field": f"{part}_sliders", "reason": f"this card has no {key_name} list"})
        return False
    outside = False
    armed = False
    for key, raw in sliders.items():
        field = f"{part}_sliders.{key}"
        index = resolve(card.game, part, key)
        if index is None:
            skipped.append({"field": field, "reason": f"no {card.game} {part} slider has that name; see illusion-forge sliders --game {card.game}"})
            continue
        if index < 0 or index >= len(shape):
            skipped.append({"field": field, "reason": f"slider {index} is outside 0..{len(shape) - 1}"})
            continue
        try:
            value = float(raw)
        except (TypeError, ValueError):
            value = math.nan
        if not math.isfinite(value):
            skipped.append({"field": field, "reason": f"{raw!r} is not a finite number"})
            continue
        if not armed:
            # Peeking must not rewrite the file. Dirty the block only once a write is real.
            card.edit_face() if part == "face" else card.edit_body()
            armed = True
        shape[index] = value
        outside = outside or value < 0.0 or value > 1.0
        applied.append({"field": f"{part}[{index}]", "value": value})
    return outside


_SECTIONS = ("face", "body", "hair", "parameter")


def _same_kind(current: Any, value: Any) -> Any:
    """``value`` in the type the card stores, or TypeError. Ranges are the caller's business."""
    if isinstance(current, bool) or isinstance(value, bool):
        if isinstance(current, bool) and isinstance(value, bool):
            return value
    elif isinstance(current, int) and isinstance(value, (int, float)) and float(value).is_integer():
        return int(value)
    elif isinstance(current, float) and isinstance(value, (int, float)) and math.isfinite(value):
        return float(value)
    elif isinstance(current, str) and isinstance(value, str):
        return value
    elif isinstance(current, list) and isinstance(value, list) and len(current) == len(value):
        return [_same_kind(old, new) for old, new in zip(current, value)]
    raise TypeError(f"the card stores {current!r}; pass the same kind of value")


def _released(card: Any, wanted: str, entry: dict[str, Any]) -> None:
    gone = card.release_item(wanted)
    if gone:
        entry["replaced_mod_item"] = ", ".join(sorted(set(gone)))


def _apply_fields(card: Any, fields: dict[str, Any], applied: list[dict[str, Any]], skipped: list[dict[str, Any]]) -> None:
    """Set any existing face, body, hair or parameter field by dotted path."""
    for path, raw in fields.items():
        section, *steps = str(path).split(".")
        try:
            if section not in _SECTIONS or not steps:
                raise KeyError(f"start the path with one of {', '.join(_SECTIONS)}")
            holder: Any = getattr(card, f"peek_{section}")()
            for position, step in enumerate(steps):
                key: Any = step
                if isinstance(holder, list):
                    key = int(step)
                    if not 0 <= key < len(holder):
                        raise KeyError(f"index {key} is outside 0..{len(holder) - 1}")
                elif not isinstance(holder, dict) or key not in holder:
                    raise KeyError(f"{step} is not on this card; illusion-forge inspect <card> --fields lists what is")
                if position == len(steps) - 1:
                    value = _same_kind(holder[key], raw)
                    getattr(card, f"edit_{section}")()
                    holder[key] = value
                    entry = {"field": path, "value": value}
                    slot = re.fullmatch(r"hair\.parts\.([0-3])\.id", str(path))
                    if slot:
                        if card.game == "hs2" and isinstance(holder.get("bundleId"), int):
                            holder["bundleId"] = value      # the loader reads both
                        _released(card, f"ChaFileHair.{HAIR[int(slot[1])]}", entry)
                    applied.append(entry)
                else:
                    holder = holder[key]
        except (KeyError, TypeError, ValueError) as exc:
            skipped.append({"field": path, "reason": str(exc.args[0] if exc.args else exc)})


def _assign_existing(data: dict[str, Any], key: str, value: Any) -> bool:
    if key not in data:
        return False
    current = data[key]
    if isinstance(current, bool):
        data[key] = bool(value)
    elif isinstance(current, int) and not isinstance(current, bool):
        data[key] = int(value)
    elif isinstance(current, float):
        data[key] = float(value)
    else:
        data[key] = value
    return True


def _paint(target: dict[str, Any], keys: tuple[str, ...], color: list[float]) -> list[str]:
    written: list[str] = []
    for key in keys:
        if key in target and isinstance(target[key], list):
            target[key] = list(color)
            written.append(key)
    return written


def _parts(container: dict[str, Any]) -> list[Any]:
    parts = container.get("parts")
    if isinstance(parts, list):
        return parts
    return []


def apply_spec(card: Any, spec: dict[str, Any]) -> dict[str, Any]:
    """Mutate ``card`` from ``spec`` and return applied, skipped, and notes."""
    applied: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    notes: list[str] = []
    game = card.game

    outside = False
    for part in ("face", "body"):
        sliders = spec.get(f"{part}_sliders") or {}
        if sliders:
            outside = _apply_sliders(card, part, sliders, applied, skipped) or outside
    if outside:
        notes.append("Some slider values are outside the stock 0..1 range; they are written as given (SliderUnlocker range)")

    hair_color = spec.get("hair_color")
    if hair_color is not None:
        color = color4(hair_color)
        hair = card.peek_hair()
        can_paint = any(
            isinstance(part, dict) and any(key in part and isinstance(part[key], list) for key in ("baseColor", "startColor", "endColor", "topColor", "underColor"))
            for part in _parts(hair)
        )
        if can_paint:
            written = []
            for index, part in enumerate(_parts(card.edit_hair())):
                if isinstance(part, dict):
                    for key in _paint(part, ("baseColor", "startColor", "endColor", "topColor", "underColor"), color):
                        written.append(f"hair.parts[{index}].{key}")
            applied.append({"field": "hair_color", "keys": written, "value": color})
            face = card.peek_face()
            if "eyebrow_color" not in spec and isinstance(face, dict) and isinstance(face.get("eyebrowColor"), list):
                card.edit_face()["eyebrowColor"] = list(color)
                notes.append("eyebrowColor was set from hair_color because the spec did not name an eyebrow color")
                applied.append({"field": "eyebrowColor", "value": color})
        else:
            skipped.append({"field": "hair_color", "reason": "no hair part color field was present"})

    if spec.get("eyebrow_color") is not None:
        color = color4(spec["eyebrow_color"])
        face = card.peek_face()
        if isinstance(face, dict) and isinstance(face.get("eyebrowColor"), list):
            card.edit_face()["eyebrowColor"] = list(color)
            applied.append({"field": "eyebrowColor", "value": color})
        else:
            skipped.append({"field": "eyebrow_color", "reason": "eyebrowColor is not on this card"})

    eye_color = spec.get("eye_color")
    if eye_color is not None:
        color = color4(eye_color)
        face = card.peek_face()
        pupil = face.get("pupil") if isinstance(face, dict) else None
        entries = pupil if isinstance(pupil, list) else ([pupil] if isinstance(pupil, dict) else [])
        # Koikatsu stores the iris colour as pupil[].baseColor, Honey Select 2 as
        # pupil[].pupilColor. Paint whichever key the card already carries.
        if any(isinstance(entry, dict) and any(isinstance(entry.get(key), list) for key in EYE_COLOR_KEYS) for entry in entries):
            written = []
            live = card.edit_face().get("pupil")
            live_entries = live if isinstance(live, list) else ([live] if isinstance(live, dict) else [])
            for index, entry in enumerate(live_entries):
                if isinstance(entry, dict):
                    for key in _paint(entry, EYE_COLOR_KEYS, color):
                        written.append(f"pupil[{index}].{key}")
            applied.append({"field": "eye_color", "keys": written, "value": color})
        else:
            skipped.append({"field": "eye_color", "reason": "no pupil baseColor or pupilColor on this card"})

    skin_color = spec.get("skin_color")
    if skin_color is not None:
        color = color4(skin_color)
        body = card.peek_body()
        if isinstance(body, dict) and any(key in body and isinstance(body[key], list) for key in ("skinMainColor", "skinColor", "skinSubColor")):
            written = _paint(card.edit_body(), ("skinMainColor", "skinColor", "skinSubColor"), color)
            applied.append({"field": "skin_color", "keys": written, "value": color})
        else:
            skipped.append({"field": "skin_color", "reason": "no skin color field was present"})

    names = spec.get("name") or {}
    if isinstance(names, dict) and any(names.values()):
        param = card.peek_parameter()
        for key in ("lastname", "firstname", "nickname", "fullname"):
            if not names.get(key):
                continue
            if key not in param:
                skipped.append({"field": f"name.{key}", "reason": f"{key} is not a field on this card"})
                continue
            _assign_existing(card.edit_parameter(), key, str(names[key]))
            applied.append({"field": f"name.{key}", "value": str(names[key])})

    if spec.get("sex") is not None:
        param = card.peek_parameter()
        if "sex" in param:
            _assign_existing(card.edit_parameter(), "sex", int(spec["sex"]))
            applied.append({"field": "sex", "value": int(spec["sex"])})
            notes.append("sex 0 and sex 1 are the values stored on the indexed character cards")
        else:
            skipped.append({"field": "sex", "reason": "sex is not a field on this card"})

    # Last, so an exact field wins over the broader keys above.
    fields = spec.get("fields") or {}
    if fields:
        _apply_fields(card, fields, applied, skipped)

    clothes = spec.get("clothes") or []
    if clothes:
        if game != "kk":
            skipped.append({"field": "clothes", "reason": "Honey Select 2 coordinate blocks are passed through unread"})
        else:
            for item in clothes:
                if not isinstance(item, dict) or "slot" not in item or "id" not in item:
                    skipped.append({"field": "clothes", "reason": "a clothes entry needs an integer slot and id from a catalog dump"})
                    continue
                slot = int(item["slot"])
                cloth_id = int(item["id"])
                try:
                    card.set_kk_clothes_id(slot, cloth_id)
                    entry = {"field": f"clothes[{slot}].id", "value": cloth_id}
                    if slot < len(KK_CLOTHES):
                        _released(card, f"outfit0.ChaFileClothes.{KK_CLOTHES[slot]}", entry)
                    applied.append(entry)
                except (IndexError, KeyError, TypeError, ValueError) as exc:
                    skipped.append({"field": f"clothes[{slot}]", "reason": str(exc)})

    for item in spec.get("unmapped") or []:
        if isinstance(item, dict):
            skipped.append({"field": "prompt", "reason": item.get("reason", ""), "text": item.get("text", "")})

    debug(f"edit game={game} applied={len(applied)} skipped={len(skipped)}")
    return {
        "game": game,
        "applied": applied,
        "skipped": skipped,
        "notes": notes,
        "visual_checked": False,
    }
