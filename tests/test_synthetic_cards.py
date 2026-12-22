"""Card edits end to end on cards built in memory: these run everywhere, CI included."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from illusionforge.cards.load import card_fields, load_card
from illusionforge.cli import main
from illusionforge.library.index import record_from_card
from illusionforge.library.make import make_from_prompt
from illusionforge.spec.sliders import names, resolve

from synthetic import card_bytes

SEP = 5  # cards store float32


def cli(*args: str) -> tuple[int, dict[str, Any]]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main([*args, "--json"])
    return code, json.loads(out.getvalue())


class SyntheticCards(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def card(self, file: str, game: str, **kwargs: Any) -> Path:
        path = self.root / "chara" / "female" / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(card_bytes(game, **kwargs))
        return path

    def index(self, *paths: Path) -> dict[str, Any]:
        return {"cards": [record_from_card(load_card(p), p, self.root / "chara") for p in paths], "personality_labels": {}}

    def test_describe_then_apply_reproduces_the_character(self) -> None:
        # Community cards carry slider values outside 0..1; they must survive.
        for game in ("kk", "hs2"):
            with self.subTest(game=game):
                bust = resolve(game, "body", "BustSize")
                source = self.card(f"{game}-a.png", game, face={0: 1.4, 3: -0.3}, body={0: 0.2, bust: 2.1}, hair=[0.1, 0.2, 0.3, 1.0])
                blank = self.card(f"{game}-b.png", game, name="Someone Else")
                code, described = cli("describe", str(source))
                self.assertEqual(code, 0)
                spec = self.root / "spec.json"
                spec.write_text(json.dumps(described["spec"]), encoding="utf-8")
                dest = self.root / f"{game}-out.png"
                code, report = cli("apply", "--source", str(blank), "--dest", str(dest), "--spec", str(spec))
                self.assertEqual(code, 0, report)
                want, got = load_card(source).summary(), load_card(dest).summary()
                for key in ("face_shape", "body_shape"):
                    for a, b in zip(want[key], got[key], strict=True):
                        self.assertAlmostEqual(a, b, places=4)
                self.assertEqual(got["colors"]["hair"], want["colors"]["hair"])
                self.assertEqual(got["name"], want["name"])

    def test_unread_blocks_keep_their_bytes(self) -> None:
        source = self.card("a.png", "hs2")
        dest = self.root / "out.png"
        code, _report = cli("apply", "--source", str(source), "--dest", str(dest), "--prompt", "hs2 tall woman with big eyes")
        self.assertEqual(code, 0)
        self.assertEqual(load_card(dest).blocks["Coordinate"].data, b"\xffraw outfit")
        self.assertAlmostEqual(load_card(dest).summary()["body_shape"][0], 0.85, places=SEP)

    def test_fields_reach_any_stored_value_and_refuse_the_wrong_kind(self) -> None:
        source = self.card("a.png", "kk")
        dest, spec = self.root / "out.png", self.root / "spec.json"
        spec.write_text(json.dumps({"game": "kk", "fields": {
            "body.areolaSize": 0.9, "hair.parts.0.id": 7, "face.pupil.1.baseColor": [0.1, 0.2, 0.3, 1],
            "body.areolasize": 1, "face.headId": "two", "hair.parts.4.id": 1, "status.x": 1}}), encoding="utf-8")
        code, report = cli("apply", "--source", str(source), "--dest", str(dest), "--spec", str(spec))
        self.assertEqual(code, 0)
        stored = card_fields(load_card(dest))
        self.assertAlmostEqual(stored["body"]["areolaSize"], 0.9, places=SEP)
        self.assertEqual(stored["hair"]["parts"][0]["id"], 7)
        self.assertAlmostEqual(stored["face"]["pupil"][1]["baseColor"][2], 0.3, places=SEP)
        self.assertEqual(stored["face"]["headId"], 0)
        self.assertEqual({row["field"] for row in report["skipped"]}, {"body.areolasize", "face.headId", "hair.parts.4.id", "status.x"})

    def test_make_moves_the_base_card_and_never_pulls_it_back(self) -> None:
        for game in ("kk", "hs2"):
            with self.subTest(game=game):
                hip, bust = resolve(game, "body", "Hip"), resolve(game, "body", "BustSize")
                base = self.card(f"{game}.png", game, face={0: 1.3}, body={hip: 0.4, bust: 0.3})
                dest = self.root / f"{game}-made.png"
                title = "koikatsu" if game == "kk" else "honey select 2"
                report = make_from_prompt(
                    f"make me a sexy {title} woman with a wide face, long red wavy hair, huge breasts, a big ass and a red dress",
                    index=self.index(base), dest=str(dest), roots=[])
                self.assertFalse(report["match"]["confident"])
                made = load_card(dest).summary()
                self.assertAlmostEqual(made["face_shape"][0], 1.3, places=SEP)
                self.assertAlmostEqual(made["body_shape"][hip], 0.65, places=SEP)
                self.assertAlmostEqual(made["body_shape"][bust], 1.0, places=SEP)
                self.assertAlmostEqual(made["colors"]["hair"][0], 0.55, places=SEP)

    def test_bust_and_height_choose_between_unnamed_cards(self) -> None:
        bust = resolve("hs2", "body", "BustSize")
        flat = self.card("one.png", "hs2", body={0: 0.9, bust: 0.1}, name="Aa")
        full = self.card("two.png", "hs2", body={0: 0.2, bust: 1.0}, name="Bb")
        report = make_from_prompt("hs2 short woman with huge breasts", index=self.index(flat, full), dry_run=True)
        self.assertEqual(Path(report["source"]).name, full.name)

    def test_an_unknown_name_says_which_word_and_how_to_go_on(self) -> None:
        index = self.index(self.card("one.png", "kk"))
        with self.assertRaises(Exception) as caught:
            make_from_prompt("koikatsu xyzzy with black hair", index=index, dry_run=True)
        self.assertIn("xyzzy", str(caught.exception))
        self.assertEqual(caught.exception.code, 2)
        self.assertEqual(caught.exception.next, 'illusion-forge match "koikatsu with black hair" --game kk')

    def test_slider_tables_match_the_cards(self) -> None:
        self.assertEqual([len(names(g, p)) for g in ("kk", "hs2") for p in ("face", "body")], [52, 44, 59, 33])
        self.assertEqual((resolve("kk", "body", "BustSize"), resolve("hs2", "body", "bustsize")), (4, 1))
        # Spec files written before 1.3.0 used these names.
        self.assertEqual((resolve("hs2", "face", "eye_width_1"), resolve("hs2", "face", "lip_width")), (22, 49))


if __name__ == "__main__":
    unittest.main()
