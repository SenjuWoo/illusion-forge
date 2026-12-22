"""Slider names and indexes for both games, face and body.

The tables in data/sliders.json are the games' own enums, so a name here is
the name the maker code uses. Keys are matched without regard to case, and a
plain index is accepted wherever a name is.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any


def table_path() -> Path:
    return Path(__file__).resolve().parent.parent / "data" / "sliders.json"


@lru_cache(maxsize=1)
def tables() -> dict[str, Any]:
    return json.loads(table_path().read_text(encoding="utf-8"))


def names(game: str, part: str) -> list[str]:
    """Slider names of ``part`` ("face" or "body"); the position is the index."""
    return [str(row["name"]) for row in tables()["games"][game][part]]


@lru_cache(maxsize=4)
def _lookup(game: str, part: str) -> dict[str, int]:
    found: dict[str, int] = {}
    for index, row in enumerate(tables()["games"][game][part]):
        found[str(row["name"]).casefold()] = index
        if row.get("alias"):
            found[str(row["alias"]).casefold()] = index
    return found


def resolve(game: str, part: str, key: Any) -> int | None:
    """Index of a slider name or a numeric key. None when the name is unknown."""
    text = str(key).strip()
    if text.lstrip("-").isdigit():
        return int(text)
    return _lookup(game, part).get(text.casefold())


def listing(game: str | None = None) -> dict[str, Any]:
    """The table an agent reads: names to indexes, plus the maker labels for one game."""
    data = tables()
    out: dict[str, Any] = {"source": data["source"]}
    for name in [game] if game else list(data["games"]):
        out[name] = {
            part: {row["name"]: [index, row["label"]] if game else index for index, row in enumerate(rows)}
            for part, rows in data["games"][name].items()
        }
    out["use"] = (
        "Spec keys face_sliders and body_sliders take these names or indexes. 0..1 is the stock maker range; values "
        "outside it are kept, as many community cards carry them (SliderUnlocker shows them in the maker)."
    )
    if not game:
        out["more"] = "illusion-forge sliders --game kk|hs2 adds the maker's Japanese label for each name"
    return out
