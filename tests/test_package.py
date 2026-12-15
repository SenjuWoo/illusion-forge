"""The built sdist carries every file the agent docs name.

AGENTS.md, the skill and docs/RELEASE.md point at repository files (the launcher,
the installer, the companion manifest, the records). A stranger who unpacks the
source archive must find each of them, so this test builds the sdist from the
working tree and reads the archive.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ("AGENTS.md", "skills/illusion-forge/SKILL.md", "docs/RELEASE.md")
# Named in the docs or the companion manifest; the floor, so a docs rewrite cannot empty the check.
REQUIRED = {
    "AGENTS.md", "CLAUDE.md", "forge.cmd", "forge.py", "Install.ps1", "uabs-companion.json",
    "integration/COMPANIONS.illusion-forge.json", "docs/RELEASE.md", "STATE.md", "PLAN.md",
    "QUALITY.md", "DECISIONS.md", "CHANGELOG.md", "VERSION", "skills/illusion-forge/SKILL.md",
    "plugins", "src/illusionforge/__init__.py", "pyproject.toml",
}


def shipped_files() -> list[str] | None:
    """Tracked plus untracked-but-not-ignored files: what a commit of this tree would hold."""
    try:
        done = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                              cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return [name for name in done.stdout.splitlines() if (ROOT / name).is_file()]


def documented_paths(files: set[str]) -> set[str]:
    """Repository paths inside backtick spans of the agent docs: files, or folders holding files."""
    folders = {parent.as_posix() for name in files for parent in Path(name).parents if parent.as_posix() != "."}
    found: set[str] = set()
    for doc in DOCS:
        text = (ROOT / doc).read_text(encoding="utf-8")
        for span in re.findall(r"`([^`]+)`", text):
            for word in span.split():
                word = word.replace("\\", "/").strip("\"'.,;:()<>").rstrip("/")
                if word in files or word in folders:
                    found.add(word)
    return found


def has_setuptools() -> bool:
    done = subprocess.run([sys.executable, "-c", "import setuptools.build_meta"], capture_output=True)
    return done.returncode == 0


class SdistTests(unittest.TestCase):
    def test_docs_name_the_required_files(self) -> None:
        files = shipped_files()
        if files is None:
            self.skipTest("git is not available")
        self.assertLessEqual(REQUIRED - {"VERSION", "src/illusionforge/__init__.py", "pyproject.toml",
                                         "skills/illusion-forge/SKILL.md"},
                             documented_paths(set(files)))

    @unittest.skipUnless(has_setuptools(), "setuptools is missing; Install.ps1 puts it in .venv")
    def test_sdist_holds_every_documented_file(self) -> None:
        files = shipped_files()
        if files is None:
            self.skipTest("git is not available")
        wanted = documented_paths(set(files)) | REQUIRED
        with tempfile.TemporaryDirectory() as td:
            tree, out = Path(td, "tree"), Path(td, "out")
            for name in files:
                target = tree / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / name, target)
            out.mkdir()
            done = subprocess.run(
                [sys.executable, "-c", "import sys; from setuptools import build_meta; print(build_meta.build_sdist(sys.argv[1]))", str(out)],
                cwd=str(tree), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
            )
            self.assertEqual(done.returncode, 0, done.stdout[-2000:] + done.stderr[-2000:])
            archive = out / done.stdout.strip().splitlines()[-1]
            with tarfile.open(archive) as tar:
                members = {name.split("/", 1)[1] for name in tar.getnames() if "/" in name}
        for path in sorted(wanted):
            with self.subTest(path=path):
                self.assertTrue(path in members or any(m.startswith(path + "/") for m in members),
                                f"{path} is named in the docs but missing from the sdist")
        leaked = sorted(m for m in members if m.startswith(("local/", "out/", "build/", "dist/", ".venv/"))
                        or "/bin/" in m or "/obj/" in m or m == "illusionforge.local.json")
        self.assertEqual(leaked, [])


if __name__ == "__main__":
    unittest.main()
