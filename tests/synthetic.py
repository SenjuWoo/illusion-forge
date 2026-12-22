"""Small valid cards built in memory, so card tests run without a game install."""

from __future__ import annotations

import copy
import struct
from types import SimpleNamespace
from typing import Any

from kkloader.funcs import msg_pack, write_lstinfo_blocks
from kkloader.KoikatuCharaData import pack_coordinate

from illusionforge.cards.hs2 import RawBlock

PNG = b"\x89PNG\r\n\x1a\n" + b"".join(
    struct.pack(">I", len(body)) + kind + body + b"\0\0\0\0" for kind, body in ((b"IHDR", b"\0" * 13), (b"IEND", b""))
)
GREY = [0.5, 0.5, 0.5, 1.0]


def _packed(value: Any) -> bytes:
    return msg_pack(value)[0]


def _sized(value: Any) -> bytes:
    data = _packed(value)
    return struct.pack("<i", len(data)) + data


def _text(value: str) -> bytes:
    raw = value.encode("utf-8")
    return bytes((len(raw),)) + raw


def card_bytes(game: str, *, face: dict[int, float] | None = None, body: dict[int, float] | None = None,
               hair: list[float] = GREY, name: str = "Test Card", sex: int = 1) -> bytes:
    kk = game == "kk"
    face_shape = [0.5] * (52 if kk else 59)
    body_shape = [0.5] * (44 if kk else 33)
    for index, value in (face or {}).items():
        face_shape[index] = value
    for index, value in (body or {}).items():
        body_shape[index] = value
    iris = "baseColor" if kk else "pupilColor"
    custom = b"".join(map(_sized, (
        {"shapeValueFace": face_shape, "eyebrowColor": list(GREY), "pupil": [{iris: list(GREY)}, {iris: list(GREY)}], "headId": 0},
        {"shapeValueBody": body_shape, "skinMainColor" if kk else "skinColor": list(GREY), "bustSoftness": 0.5, "areolaSize": 0.5},
        {"parts": [{"id": 1, "baseColor": list(hair)}]},
    )))
    first, _, last = name.partition(" ")
    parameter = {"sex": sex, "personality": 0, "fullname": name}
    if kk:
        parameter = {"sex": sex, "personality": 0, "firstname": first, "lastname": last, "nickname": ""}
    outfit = pack_coordinate({"clothes": {"parts": [{"id": 5}]}, "accessory": {}, "enableMakeup": False, "makeup": {}})
    blocks = {"Custom": custom, "Coordinate": _packed([outfit]) if kk else b"\xffraw outfit", "Parameter": _packed(parameter)}
    order = list(blocks)
    payload = write_lstinfo_blocks(
        SimpleNamespace(**{key: RawBlock(key, data, "0.0.0") for key, data in blocks.items()}), order, copy.copy(order))
    head = struct.pack("<i", 100) + _text("【KoiKatuChara】" if kk else "【AIS_Chara】") + _text("0.0.0" if kk else "1.0.0")
    head += struct.pack("<i", 0) + (b"" if kk else _text("user") + _text("data"))
    return PNG + head + payload
