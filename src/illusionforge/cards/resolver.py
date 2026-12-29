"""The mod loader's own record of which modded item a card uses.

Sideloader keeps one row per modded item in the card's extended data and, on every load, writes that
item's id over the one in the card. An edited hair or clothing id therefore needs its row removed, or
the game quietly shows the old item again (BepisPlugins, Core.UAR.cs and Core.UAR.Hooks.cs).
"""

from __future__ import annotations

from typing import Any

import msgpack

GUIDS = ("com.bepis.sideloader.universalautoresolver", "EC.Core.Sideloader.UniversalAutoResolver")
HAIR = ("HairBack", "HairFront", "HairSide", "HairOption")
KK_CLOTHES = ("ClothesTop", "ClothesBot", "ClothesBra", "ClothesShorts", "ClothesGloves", "ClothesPants",
              "ClothesSocks", "ClothesShoesInner", "ClothesShoesOuter")


def _row(raw: Any) -> dict[str, Any]:
    value = msgpack.unpackb(raw, raw=False, strict_map_key=False) if isinstance(raw, bytes) else raw
    return value if isinstance(value, dict) else {}


def drop_rows(extended: Any, wanted: str) -> list[str]:
    """Remove the rows of one property (`ChaFileHair.HairBack`, `outfit0.ChaFileClothes.ClothesTop`)
    from unpacked extended data, in place. Returns the mods whose items they named."""
    gone: list[str] = []
    for guid in GUIDS:
        entry = extended.get(guid) if isinstance(extended, dict) else None
        body = entry[1] if isinstance(entry, (list, tuple)) and len(entry) > 1 else None
        rows = body.get("info") if isinstance(body, dict) else None
        if not isinstance(rows, list):
            continue
        keep = []
        for raw in rows:
            row = _row(raw)
            if row.get("Property") == wanted:
                gone.append(str(row.get("ModID") or row.get("GUID") or "a mod"))
            else:
                keep.append(raw)
        if len(keep) != len(rows):
            body["info"] = keep
    return gone
