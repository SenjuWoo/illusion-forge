"""The agent contract in AGENTS.md, checked against the real CLI.

--json usage errors, exit codes, bounded listings, documented commands that
exist, doctor's skill drift by content hash, and the companion manifest.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
CEILING = 8 * 1024


def run_cli(*args: str, timeout: int = 120) -> subprocess.CompletedProcess:
    python = PYTHON if PYTHON.is_file() else Path(sys.executable)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src")
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    return subprocess.run([str(python), "-m", "illusionforge", *args], cwd=str(ROOT), env=env,
                          capture_output=True, text=True, encoding="utf-8", timeout=timeout)


class UsageEnvelopeTests(unittest.TestCase):
    def assert_envelope(self, done: subprocess.CompletedProcess, code: int) -> dict:
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        self.assertEqual(done.stderr, "")
        lines = done.stdout.strip().splitlines()
        self.assertEqual(len(lines), 1, done.stdout)
        body = json.loads(lines[0])
        self.assertFalse(body["ok"])
        for key in ("error", "message", "fix", "next"):
            self.assertTrue(body.get(key), key)
        self.assertTrue(body["next"].startswith("illusion-forge "))
        return body

    def test_missing_argument_names_the_subcommand(self) -> None:
        body = self.assert_envelope(run_cli("make", "--json"), 2)
        self.assertEqual(body["error"], "usage")
        self.assertEqual(body["next"], "illusion-forge make --help")

    def test_unknown_command_points_at_capabilities(self) -> None:
        body = self.assert_envelope(run_cli("--json", "no-such-command"), 2)
        self.assertEqual(body["next"], "illusion-forge capabilities")

    def test_runtime_error_is_one_envelope_exit_1(self) -> None:
        body = self.assert_envelope(run_cli("inspect", str(ROOT / "no-such-card.png"), "--json"), 1)
        self.assertEqual(body["error"], "not_found")

    def test_refused_write_is_exit_2(self) -> None:
        body = self.assert_envelope(run_cli("install-bridge", "--game", "kk", "--json"), 2)
        self.assertEqual(body["error"], "refused")

    def test_bad_payload_is_exit_2(self) -> None:
        body = self.assert_envelope(run_cli("bridge", "apply", "--payload", "{bad", "--json"), 2)
        self.assertEqual(body["error"], "bad_json")

    def test_without_json_the_error_goes_to_stderr(self) -> None:
        done = run_cli("make")
        self.assertEqual(done.returncode, 2)
        self.assertEqual(done.stdout, "")
        self.assertIn("next: illusion-forge make --help", done.stderr)

    def test_json_flag_is_accepted_on_both_sides(self) -> None:
        for args in (("--json", "compile", "koikatsu tall woman"), ("compile", "koikatsu tall woman", "--json")):
            done = run_cli(*args)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(json.loads(done.stdout)["body_sliders"]["height"], 0.85)

    def test_output_is_compact_when_not_a_terminal(self) -> None:
        done = run_cli("compile", "koikatsu tall woman")
        self.assertEqual(len(done.stdout.strip().splitlines()), 1)

    def test_version_and_help_start_nothing(self) -> None:
        version = run_cli("--version")
        self.assertEqual(version.returncode, 0)
        self.assertEqual(version.stdout.strip(), (ROOT / "VERSION").read_text(encoding="utf-8").strip())
        for args in (("--help",), ("make", "--help"), ("mcp", "--help"), ("build-bridge", "--help")):
            done = run_cli(*args, timeout=30)
            self.assertEqual(done.returncode, 0, args)
            self.assertIn("usage:", done.stdout)


class ListingCeilingTests(unittest.TestCase):
    def test_listings_stay_under_the_ceiling(self) -> None:
        for args in (("capabilities",), ("doctor",), ("sliders",), ("plan", "make a koikatsu woman with black hair")):
            done = run_cli(*args)
            self.assertEqual(done.returncode, 0, done.stderr)
            size = len(done.stdout.encode("utf-8"))
            self.assertLess(size, CEILING, f"{args} printed {size} bytes")
            json.loads(done.stdout)

    def test_capabilities_full_adds_usage(self) -> None:
        brief = json.loads(run_cli("capabilities").stdout)
        full = json.loads(run_cli("capabilities", "--full").stdout)
        self.assertNotIn("usage", brief["commands"][0])
        self.assertIn("usage", full["commands"][0])
        names = {row["command"] for row in brief["commands"]}
        self.assertTrue({"doctor", "plan", "verify", "make", "mcp"} <= names)
        self.assertEqual(set(brief["exit_codes"]), {"0", "1", "2", "4"})


class DocumentedContractTests(unittest.TestCase):
    def test_agents_md_is_the_one_home(self) -> None:
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertLess(len(agents.encode("utf-8")), 6 * 1024)
        self.assertEqual((ROOT / "CLAUDE.md").read_text(encoding="utf-8").strip(), "@AGENTS.md")
        skill = (ROOT / "skills" / "illusion-forge" / "SKILL.md").read_text(encoding="utf-8")
        self.assertLess(len(skill.encode("utf-8")), 2560)
        self.assertIn("illusion-forge capabilities", skill)
        for text in (agents, skill):
            self.assertNotIn("python forge.py", text)
            self.assertNotIn("`illusionforge ", text)

    def test_documented_commands_exist(self) -> None:
        from illusionforge.agent import doc_commands
        from illusionforge.cli import build_parser

        parser = build_parser()
        sub = next(a for a in parser._actions if a.__class__.__name__ == "_SubParsersAction")
        docs = [ROOT / "AGENTS.md", ROOT / "skills" / "illusion-forge" / "SKILL.md", ROOT / "docs" / "RELEASE.md"]
        seen = 0
        for doc in docs:
            for words in doc_commands(doc.read_text(encoding="utf-8")):
                seen += 1
                if words[0].startswith("<"):
                    continue
                if words[0].startswith("-"):
                    self.assertIn(words[0], parser._option_string_actions, f"{doc.name}: {words}")
                    continue
                self.assertIn(words[0], sub.choices, f"{doc.name}: {words}")
                options = sub.choices[words[0]]._option_string_actions
                for word in words[1:]:
                    if word.startswith("--"):
                        self.assertIn(word.split("=")[0], options, f"{doc.name}: {words}")
        self.assertGreater(seen, 8)

    def test_agents_md_exit_codes_match_the_cli(self) -> None:
        from illusionforge.agent import EXIT_CODES

        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        for code in EXIT_CODES:
            self.assertIn(f"`{code}`", agents)

    def test_documented_files_exist(self) -> None:
        for name in ("AGENTS.md", "CLAUDE.md", "STATE.md", "PLAN.md", "QUALITY.md", "CHANGELOG.md",
                     "docs/RELEASE.md", "Install.ps1", "forge.cmd", "Run-Tests.bat", "START-HERE.bat",
                     "uabs-companion.json", ".github/workflows/ci.yml", ".github/dependabot.yml"):
            self.assertTrue((ROOT / name).is_file(), name)


class PlanAndVerifyTests(unittest.TestCase):
    def test_plan_routes_and_detects_the_game(self) -> None:
        from illusionforge.agent import plan

        made = plan("make a honey select 2 woman with blue eyes")
        self.assertEqual(made["route"], "make")
        self.assertEqual(made["game"], "hs2")
        self.assertTrue(any("--dry-run" in step["command"] for step in made["steps"]))
        bridge = plan("open the live maker bridge for koikatsu")
        self.assertEqual(bridge["route"], "maker")
        self.assertTrue(any("--approve" in step["command"] for step in bridge["steps"]))
        self.assertEqual(plan("hello")["route"], "overview")

    def test_unittest_summary(self) -> None:
        from illusionforge.agent import summarize_unittest

        good = summarize_unittest("....\n------\nRan 70 tests in 1.2s\n\nOK (skipped=3)\n", 0)
        self.assertEqual((good["ok"], good["tests"], good["skipped"]), (True, 70, 3))
        bad = summarize_unittest("Ran 5 tests in 0.1s\n\nFAILED (failures=1, errors=2)\n", 1)
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["failures"], "failures=1, errors=2")

    def test_nested_verify_is_refused(self) -> None:
        from illusionforge.agent import ForgeError, verify

        with mock.patch.dict(os.environ, {"ILLUSIONFORGE_IN_VERIFY": "1"}):
            with self.assertRaises(ForgeError):
                verify(quick=True)

    def test_build_bridge_stdout_is_one_json_object(self) -> None:
        from illusionforge import cli

        done = subprocess.CompletedProcess([], 0, stdout="dotnet chatter\nBuild succeeded.\n", stderr="")
        out = io.StringIO()
        with mock.patch.object(cli, "discover_games", return_value={}), \
                mock.patch.object(cli.shutil, "which", return_value="dotnet"), \
                mock.patch.object(cli.subprocess, "run", return_value=done), \
                contextlib.redirect_stdout(out):
            code = cli.main(["build-bridge", "--json"])
        self.assertEqual(code, 0)
        body = json.loads(out.getvalue())
        self.assertTrue(body["ok"])
        self.assertEqual(body["jsonmini"], "ok")

    def test_build_failure_keeps_the_error_lines(self) -> None:
        from illusionforge import cli

        log = "head line\n" + "noise\n" * 200 + "Plugin.cs(10,5): error CS0103: name missing\n" + "noise\n" * 200 + "tail line\n"
        failed = subprocess.CompletedProcess([], 1, stdout=log, stderr="")
        game = {"kk": {"root": str(ROOT), "managed": str(ROOT)}}
        out = io.StringIO()
        with mock.patch.object(cli, "discover_games", return_value=game), \
                mock.patch.object(cli.shutil, "which", return_value="dotnet"), \
                mock.patch.object(cli.Path, "is_file", return_value=True), \
                mock.patch.object(cli.subprocess, "run", return_value=failed), \
                contextlib.redirect_stdout(out):
            code = cli.main(["build-bridge", "--json"])
        self.assertEqual(code, 1)
        body = json.loads(out.getvalue())
        self.assertEqual(body["error"], "build_failed")
        self.assertIn("error CS0103", body["message"])
        self.assertIn("head line", body["message"])
        self.assertIn("tail line", body["message"])


class DoctorTests(unittest.TestCase):
    def test_skill_drift_by_content_hash(self) -> None:
        from illusionforge.discover import skill_drift

        source = ROOT / "skills" / "illusion-forge"
        with tempfile.TemporaryDirectory() as td:
            same, changed, empty = Path(td, "a"), Path(td, "b"), Path(td, "c")
            for root in (same, changed, empty):
                root.mkdir()
            shutil.copytree(source, same / "illusion-forge")
            shutil.copytree(source, changed / "illusion-forge")
            skill = changed / "illusion-forge" / "SKILL.md"
            skill.write_bytes(skill.read_bytes() + b"\n")
            with mock.patch.dict(os.environ, {"ILLUSIONFORGE_SKILL_ROOTS": os.pathsep.join(map(str, (same, changed, empty)))}):
                states = [copy["state"] for copy in skill_drift()["copies"]]
        self.assertEqual(states, ["match", "drift", "missing"])

    def test_doctor_separates_forge_health_from_the_pc(self) -> None:
        from illusionforge import discover

        with mock.patch.object(discover, "discover_games", return_value={}), \
                mock.patch.object(discover, "discover_tools", return_value=[]), \
                mock.patch.dict(os.environ, {"ILLUSIONFORGE_SKILL_ROOTS": ""}):
            report = discover.doctor()
        self.assertTrue(report["ok"])
        ids = {warning["id"] for warning in report["warnings"]}
        self.assertTrue({"no_game_kk", "no_game_hs2"} <= ids)
        self.assertTrue(all(warning["fix"] for warning in report["warnings"]))

    def test_configured_path_that_vanished_is_a_warning(self) -> None:
        from illusionforge import discover

        with mock.patch.object(discover, "local_config", return_value={"kk": str(ROOT / "gone-folder"), "extra_roots": []}):
            missing = discover.configured_paths()
        self.assertEqual(missing[0]["source"], "illusionforge.local.json:kk")


class CompanionManifestTests(unittest.TestCase):
    def test_manifest_points_at_real_files_and_commands(self) -> None:
        from illusionforge.cli import build_parser

        doc = json.loads((ROOT / "uabs-companion.json").read_text(encoding="utf-8"))
        self.assertEqual(doc["schema"], 1)
        self.assertEqual(doc["id"], "illusion-forge")
        entry = doc["entry"]
        self.assertEqual(entry["repo"], "https://github.com/SenjuWoo/illusion-forge")
        for marker in entry["markers"]:
            self.assertTrue((ROOT / marker).is_file(), marker)
        for item in entry["launch"]:
            self.assertTrue((ROOT / item["launcher"]).is_file(), item)
        self.assertTrue((ROOT / entry["install"]["entrypoint"]).is_file())
        commands = build_parser()._subparsers._group_actions[0].choices
        for key in ("doctor", "verify"):
            argv = entry[key]["entrypoint"]
            self.assertEqual(argv[0], "illusion-forge")
            self.assertIn(argv[1], commands)

    def test_companion_fragment_uses_the_venv_launcher(self) -> None:
        fragment = json.loads((ROOT / "integration" / "COMPANIONS.illusion-forge.json").read_text(encoding="utf-8"))
        self.assertEqual(fragment["command"], ["forge.cmd"])
        self.assertEqual(fragment["args"], ["mcp"])


@unittest.skipUnless(os.name == "nt", "forge.cmd is a Windows launcher")
class LauncherTests(unittest.TestCase):
    def test_forge_cmd_without_venv_is_one_json_line_exit_4(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            shutil.copy2(ROOT / "forge.cmd", Path(td) / "forge.cmd")
            done = subprocess.run(["cmd", "/c", str(Path(td) / "forge.cmd"), "doctor"], capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 4, done.stdout + done.stderr)
        body = json.loads(done.stdout.strip())
        self.assertEqual(body["error"], "no_venv")
        self.assertIn("Install.ps1", body["next"])


if __name__ == "__main__":
    unittest.main()
