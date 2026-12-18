"""Tracked text names only the public owner: no home path, user name or local drive layout.

The private values are read from this machine at test time, so the test file
itself carries none of them.
"""

from __future__ import annotations

import getpass
import os
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OWNER = "SenjuWoo"
# Third-party sources cited by URL (the face slider field order, the upstream watch list).
CITED_OWNERS = {"chasonjiang", "illusionmods", "bepinex"}
BINARY = {".png", ".jpg", ".ico", ".dll", ".zip"}

HOME_PATH = re.compile(r"(?i)\b[a-z]:[\\/]+(?:users|documents and settings)[\\/]+(?!public\b|default\b|<)[^\\/\s\"'`]+")
UNIX_HOME = re.compile(r"(?<![\w.~])/(?:home|Users)/(?!runner\b|<)[A-Za-z0-9_.-]+")
GITHUB_OWNER = re.compile(r"github\.com/([A-Za-z0-9-]+)")


def tracked_text() -> list[tuple[str, str]]:
    try:
        names = subprocess.run(["git", "ls-files"], cwd=str(ROOT), capture_output=True, text=True,
                               encoding="utf-8", check=True).stdout.splitlines()
    except (OSError, subprocess.CalledProcessError):
        return []
    files: list[tuple[str, str]] = []
    for name in names:
        path = ROOT / name
        if path.suffix.lower() in BINARY or not path.is_file():
            continue
        try:
            files.append((name, path.read_text(encoding="utf-8")))
        except UnicodeDecodeError:
            continue
    return files


def private_words() -> set[str]:
    words: set[str] = set()
    for value in (os.environ.get("USERNAME"), os.environ.get("USER")):
        if value and len(value) >= 3:
            words.add(value.casefold())
    try:
        words.add(getpass.getuser().casefold())
    except Exception:  # noqa: BLE001 - no user name on this runner
        pass
    words.add(Path.home().name.casefold())
    # Generic CI and service accounts are not private.
    return {word for word in words if len(word) >= 3 and word not in {"runner", "root", "user", "admin", "administrator"}}


class PublicTextTests(unittest.TestCase):
    def test_only_the_public_owner_and_no_local_paths(self) -> None:
        files = tracked_text()
        if not files:
            self.skipTest("not a git checkout")
        # The folders above the checkout are this machine's drive layout.
        layout = [str(parent) for parent in ROOT.parents if len(parent.parts) > 1 and len(str(parent)) >= 8]
        words = private_words()
        problems: list[str] = []
        for name, text in files:
            low = text.casefold()
            for match in HOME_PATH.finditer(text):
                problems.append(f"{name}: home path {match.group(0)!r}")
            for match in UNIX_HOME.finditer(text):
                problems.append(f"{name}: home path {match.group(0)!r}")
            for word in words:
                if re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9])", low):
                    problems.append(f"{name}: the local user name")
            for path in layout:
                if path.casefold() in low:
                    problems.append(f"{name}: a local folder above the checkout")
            for owner in GITHUB_OWNER.findall(text):
                if owner != OWNER and owner.casefold() not in CITED_OWNERS:
                    problems.append(f"{name}: GitHub owner {owner}")
        self.assertEqual(problems, [])

    def test_the_guard_catches_a_home_path(self) -> None:
        # Built at run time so this file does not trip its own guard.
        win = "\\".join(("C:", "Users", "someone", "card.png"))
        self.assertTrue(HOME_PATH.search(win))
        self.assertTrue(UNIX_HOME.search("see " + "/".join(("", "home", "someone", "x"))))
        self.assertFalse(HOME_PATH.search("\\".join(("C:", "Users", "Public", "card.png"))))


if __name__ == "__main__":
    unittest.main()
