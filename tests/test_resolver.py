"""A hair or clothing id set by hand must win over the mod loader's record of the old item."""

from __future__ import annotations

import unittest

import msgpack
import synthetic

from illusionforge.cards.edit import apply_spec
from illusionforge.cards.hs2 import Hs2Card, RawBlock
from illusionforge.cards.resolver import GUIDS, drop_rows


def extended() -> dict:
    rows = [{"ModID": "author.hair", "Slot": 50, "Property": "ChaFileHair.HairBack", "CategoryNo": 300},
            {"ModID": "author.front", "Slot": 51, "Property": "ChaFileHair.HairFront", "CategoryNo": 301}]
    return {GUIDS[0]: [0, {"info": [msgpack.packb(row) for row in rows]}], "other.mod": [1, {"keep": b"\x01"}]}


class ResolverTests(unittest.TestCase):
    def test_only_the_edited_item_is_released(self) -> None:
        data = extended()
        self.assertEqual(drop_rows(data, "ChaFileHair.HairBack"), ["author.hair"])
        left = [msgpack.unpackb(row)["Property"] for row in data[GUIDS[0]][1]["info"]]
        self.assertEqual(left, ["ChaFileHair.HairFront"])
        self.assertEqual(drop_rows(data, "ChaFileHair.HairBack"), [])
        self.assertEqual(drop_rows({}, "x"), [])

    def test_a_hair_edit_on_a_card_survives_the_mod_loader(self) -> None:
        card = Hs2Card.load(synthetic.card_bytes("hs2"))
        card.blocks["KKEx"] = RawBlock("KKEx", msgpack.packb(extended()), "3")
        report = apply_spec(card, {"game": "hs2", "fields": {"hair.parts.0.id": 3}})
        self.assertEqual(report["applied"][0]["replaced_mod_item"], "author.hair")
        after = msgpack.unpackb(card.blocks["KKEx"].data, strict_map_key=False)
        self.assertEqual(len(after[GUIDS[0]][1]["info"]), 1)
        self.assertEqual(after["other.mod"], [1, {"keep": b"\x01"}])


if __name__ == "__main__":
    unittest.main()
