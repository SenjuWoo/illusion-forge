"""New 1.1.0 work: describe, batch/dry-run make, export and install-card.

Game-folder writes are exercised only under a fake root in a temp folder.
The real installs are read, never written.
"""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from illusionforge.cards.load import load_card
from illusionforge.cli import build_parser
from illusionforge.library.export import chara_dir, export_from_prompt, install_card
from illusionforge.library.index import record_from_card
from illusionforge.library.make import make_from_prompt, make_many_from_prompt
from illusionforge.mcp.server import tool_list
from illusionforge.spec.describe import describe_summary
from illusionforge.spec.sliders import face_name_index

from installed import installed_card

GYARU = installed_card("kk", "UserData", "chara", "female", "Gyaru.png", env="ILLUSION_KK_GYARU")
SISTER = installed_card("kk", "UserData", "chara", "female", "Big Sisterly.png", env="ILLUSION_KK_CARD")


def _record(path: Path) -> dict:
    return record_from_card(load_card(path), path, path.parents[1])


class DescribeTests(unittest.TestCase):
    def test_kk_describe_builds_prompt_and_exact_spec(self) -> None:
        summary = {
            "game": "kk",
            "sex": 1,
            "personality": 13,
            "name": {"firstname": "Aoi", "lastname": "Tanaka", "nickname": "", "fullname": "Aoi Tanaka"},
            "colors": {
                "hair": [0.05, 0.05, 0.05, 1.0],
                "eye": [0.10, 0.20, 0.70, 1.0],
                "skin": [0.98, 0.90, 0.86, 1.0],
                "eyebrow": None,
            },
            "face_shape": [0.1, 0.9],
            "body_shape": [0.85],
            "face_slider_count": 2,
            "body_slider_count": 1,
        }
        described = describe_summary(summary)
        self.assertIn('named "Aoi Tanaka"', described["prompt"])
        self.assertIn("black hair", described["prompt"])
        self.assertIn("blue eyes", described["prompt"])
        self.assertIn("pale skin", described["prompt"])
        self.assertIn("tall", described["prompt"].split(", "))
        self.assertEqual(described["spec"]["body_sliders"], {"height": 0.85})
        self.assertEqual(described["spec"]["face_sliders"], {"0": 0.1, "1": 0.9})
        self.assertEqual(described["spec"]["sex"], 1)
        self.assertEqual(described["spec"]["hair_color"], [0.05, 0.05, 0.05, 1.0])

    def test_hs2_describe_uses_named_sliders_and_unmatched_colors_are_omitted(self) -> None:
        index = face_name_index()["eye_width_1"]
        shape = [0.5] * (index + 1)
        shape[index] = 0.9
        summary = {
            "game": "hs2",
            "sex": 0,
            "name": {"firstname": "", "lastname": "", "nickname": "", "fullname": ""},
            "colors": {"hair": [0.90, 0.10, 0.90, 1.0], "eye": None, "skin": None, "eyebrow": None},
            "face_shape": shape,
            "body_shape": [],
        }
        described = describe_summary(summary)
        self.assertIn("big eyes", described["prompt"])
        self.assertEqual(described["spec"]["face_sliders"]["eye_width_1"], 0.9)
        self.assertNotIn("hair", described["prompt"])
        self.assertEqual(described["spec"]["hair_color"], [0.90, 0.10, 0.90, 1.0])


class CharaDirTests(unittest.TestCase):
    def test_sex_bytes_map_to_female_and_male(self) -> None:
        self.assertEqual(chara_dir("game", 1), Path("game") / "UserData" / "chara" / "female")
        self.assertEqual(chara_dir("game", 0), Path("game") / "UserData" / "chara" / "male")

    def test_unknown_sex_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            chara_dir("game", None)


class CliFlagTests(unittest.TestCase):
    def test_make_still_has_no_approve_gamedir_flag(self) -> None:
        with self.assertRaises(SystemExit) as caught:
            build_parser().parse_args(["make", "x", "--approve-gamedir"])
        self.assertEqual(caught.exception.code, 2)
        args = build_parser().parse_args(["make", "x", "--count", "3", "--dry-run"])
        self.assertEqual(args.count, 3)
        self.assertTrue(args.dry_run)

    def test_export_and_install_card_take_the_flag(self) -> None:
        args = build_parser().parse_args(["export", "x", "--approve-gamedir"])
        self.assertTrue(args.approve_gamedir)
        args = build_parser().parse_args(["install-card", "card.png", "--approve-gamedir", "--overwrite"])
        self.assertTrue(args.approve_gamedir)
        self.assertTrue(args.overwrite)

    def test_mcp_lists_describe_and_make_variants(self) -> None:
        tools = {tool["name"]: tool for tool in tool_list()}
        self.assertIn("illusion_describe", tools)
        self.assertIn("count", tools["illusion_make"]["inputSchema"]["properties"])
        self.assertIn("dry_run", tools["illusion_make"]["inputSchema"]["properties"])


class RealCardFeatureTests(unittest.TestCase):
    def test_make_dry_run_writes_nothing(self) -> None:
        if not SISTER.is_file():
            self.skipTest("Big Sisterly card is not installed")
        before = hashlib.sha256(SISTER.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "out.png"
            report = make_from_prompt(
                "koikatsu big sisterly",
                index={"cards": [_record(SISTER)], "personality_labels": {}},
                dest=str(dest),
                dry_run=True,
            )
            self.assertFalse(dest.exists())
            self.assertTrue(report["dry_run"])
            self.assertFalse(report["written"])
            self.assertEqual(report["sex"], 1)
        self.assertEqual(hashlib.sha256(SISTER.read_bytes()).hexdigest(), before)

    def test_make_many_dry_run_uses_distinct_bases_and_writes_nothing(self) -> None:
        if not (GYARU.is_file() and SISTER.is_file()):
            self.skipTest("Koikatsu sample cards are not installed")
        with tempfile.TemporaryDirectory() as tmp:
            report = make_many_from_prompt(
                "koikatsu female",
                dest_dir=tmp,
                count=2,
                index={"cards": [_record(GYARU), _record(SISTER)], "personality_labels": {}},
                dry_run=True,
            )
            self.assertEqual(report["count"], 2)
            self.assertIsNone(report["manifest"])
            dests = [card["dest"] for card in report["cards"]]
            self.assertEqual(len(set(dests)), 2)
            self.assertTrue(all(dest.endswith(("-01.png", "-02.png")) for dest in dests))
            self.assertEqual(list(Path(tmp).glob("*.png")), [])
        with self.assertRaises(ValueError):
            make_many_from_prompt("koikatsu female", count=0, index={"cards": [], "personality_labels": {}})
        with self.assertRaises(ValueError):
            make_many_from_prompt("koikatsu female", count=21, index={"cards": [], "personality_labels": {}})

    def test_install_card_into_fake_root(self) -> None:
        if not SISTER.is_file():
            self.skipTest("Big Sisterly card is not installed")
        with tempfile.TemporaryDirectory() as tmp:
            games = {"kk": {"root": tmp}}
            with self.assertRaises(PermissionError):
                install_card(SISTER, games=games)
            report = install_card(SISTER, approve_gamedir=True, games=games)
            dest = Path(report["dest"])
            self.assertEqual(dest.parent, Path(tmp) / "UserData" / "chara" / "female")
            self.assertEqual(dest.read_bytes(), SISTER.read_bytes())
            self.assertFalse(report["overwritten"])
            with self.assertRaises(FileExistsError):
                install_card(SISTER, approve_gamedir=True, games=games)
            again = install_card(SISTER, approve_gamedir=True, overwrite=True, games=games)
            self.assertTrue(again["overwritten"])
            with self.assertRaises(ValueError):
                install_card(SISTER, approve_gamedir=True, game="hs2", games=games)

    def test_export_dry_run_and_real_export_into_fake_root(self) -> None:
        if not SISTER.is_file():
            self.skipTest("Big Sisterly card is not installed")
        index = {"cards": [_record(SISTER)], "personality_labels": {}}
        with tempfile.TemporaryDirectory() as tmp:
            games = {"kk": {"root": tmp}}
            with self.assertRaises(PermissionError):
                export_from_prompt("koikatsu big sisterly", index=index, games=games)
            preview = export_from_prompt("koikatsu big sisterly", index=index, games=games, dry_run=True)
            self.assertFalse(preview["installed"])
            self.assertEqual(Path(preview["dest"]).parent, Path(tmp) / "UserData" / "chara" / "female")
            self.assertFalse(Path(tmp).exists() and any(Path(tmp).rglob("*.png")))
            report = export_from_prompt("koikatsu big sisterly", index=index, games=games, approve_gamedir=True)
            self.assertTrue(report["installed"])
            self.assertTrue(Path(report["dest"]).is_file())
            self.assertEqual(load_card(report["dest"]).game, "kk")
            with self.assertRaises(FileExistsError):
                export_from_prompt("koikatsu big sisterly", index=index, games=games, approve_gamedir=True)

    def test_describe_real_card(self) -> None:
        if not GYARU.is_file():
            self.skipTest("Gyaru card is not installed")
        from illusionforge.spec.describe import describe_card

        described = describe_card(GYARU)
        self.assertEqual(described["game"], "kk")
        self.assertEqual(described["sex"], 1)
        self.assertIn("koikatsu female", described["prompt"])
        self.assertEqual(described["spec"]["face_sliders"]["0"], round(float(described["spec"]["face_sliders"]["0"]), 4))
