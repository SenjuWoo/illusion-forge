"""The machine contract: error envelopes, exit codes, plan routing and verify.

Every failure an agent can see is one JSON object with ``error``, ``message``,
``fix`` and ``next`` (the exact command to run next). Exit codes:

0 ok, 1 the action failed, 2 usage error or refused write, 4 a dependency is
missing (Python package, .venv, or the .NET SDK for the bridge build).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from typing import Any

from illusionforge.paths import forge_root

CMD = "illusion-forge"

EXIT_CODES = {
    "0": "ok",
    "1": "the action failed (message and fix in the JSON error)",
    "2": "usage error, invalid input, or a refused write that needs an approve flag from the operator",
    "4": "missing dependency: Python package, .venv, or dotnet for build-bridge",
}


class ForgeError(Exception):
    """A failure with its own error code, fix, next command and exit code."""

    def __init__(self, error: str, message: str, fix: str, next_cmd: str, code: int = 1) -> None:
        super().__init__(message)
        self.error = error
        self.fix = fix
        self.next = next_cmd
        self.code = code


def envelope(error: str, message: str, fix: str, next_cmd: str) -> dict[str, Any]:
    return {"ok": False, "error": error, "message": message, "fix": fix, "next": next_cmd}


def classify(exc: BaseException, command: str | None, port: int | None = None) -> tuple[dict[str, Any], int]:
    """Turn an exception from a command into (envelope, exit code)."""
    sub = f"{CMD} {command}" if command else CMD
    help_next = f"{sub} --help"
    message = str(exc) or type(exc).__name__
    if isinstance(exc, ForgeError):
        return envelope(exc.error, message, exc.fix, exc.next), exc.code
    if isinstance(exc, json.JSONDecodeError):
        return envelope(
            "bad_json", message,
            "--payload and --spec must hold one JSON object, for example '{\"face\": {\"0\": 0.6}}'",
            help_next,
        ), 2
    if isinstance(exc, (ConnectionRefusedError, ConnectionError, TimeoutError)) and command == "bridge":
        where = f"127.0.0.1:{port}" if port else "127.0.0.1"
        return envelope(
            "bridge_unreachable", f"the maker bridge is not listening on {where} ({message})",
            "the bridge answers only inside a running character maker: build-bridge, then the operator runs "
            "install-bridge --game kk|hs2 --approve and opens the maker",
            f"{CMD} doctor",
        ), 1
    if isinstance(exc, FileNotFoundError):
        return envelope(
            "not_found", message,
            "check the path; installed card paths come from match or make --dry-run",
            f"{CMD} match \"<prompt>\" --game kk",
        ), 1
    if isinstance(exc, PermissionError):
        if exc.errno is None:
            # Raised by the forge's own write guard, not by the operating system.
            return envelope(
                "refused", message,
                "write outside the game folder, or have the operator pass the approve flag on the CLI",
                help_next,
            ), 2
        return envelope("os_permission", message, "close the program holding the file, or pick another --dest", help_next), 1
    if isinstance(exc, ValueError):
        if "no card index" in message:
            return envelope("no_index", message, "build the local card index once", f"{CMD} index"), 2
        if "--game" in message:
            return envelope("invalid_input", message, "name the game in the prompt or pass --game kk|hs2", help_next), 2
        return envelope("invalid_input", message, "correct the argument named in the message", help_next), 2
    return envelope(type(exc).__name__, message, "run doctor; set ILLUSIONFORGE_DEBUG=1 for local/logs/illusionforge.log", f"{CMD} doctor"), 1


# --- plan ---------------------------------------------------------------

_ROUTES: tuple[tuple[str, tuple[str, ...], list[tuple[str, str]]], ...] = (
    ("likeness", ("photo", "picture", "image", "reference", "look like", "looks like", "lookalike", "likeness", "clone",
                  "resemble", "resembles", "recreate", "replicate"), [
        ("{cmd} sliders --game {g}", "every face and body slider by name; you read the picture and choose the values"),
        ("{cmd} match \"<the sex, hair, eyes, skin and build you see>\" --game {g}", "a base card close to the picture"),
        ("{cmd} describe <base.png>", "that card's exact spec: edit its values into spec.json"),
        ("{cmd} inspect <base.png> --fields", "hair ids, pupil size, makeup, areola and other values for the spec's fields"),
        ("{cmd} apply --source <base.png> --dest out/cards/new.png --spec spec.json", "writes outside the game; compare a maker screenshot with the picture, then adjust the numbers"),
    ]),
    ("maker", ("maker", "bridge", "live", "screenshot", "plugin", "dll"), [
        ("{cmd} build-bridge{game}", "compile the maker plugin against the installed game (no game write)"),
        ("{cmd} install-bridge --game {g} --approve", "operator only: copies the DLL into BepInEx/plugins"),
        ("{cmd} bridge ping", "after the operator opens the character maker"),
        ("{cmd} bridge status", "the live character's face and body lengths"),
    ]),
    ("export", ("export", "into the game", "in the game", "install card", "install-card", "put it in"), [
        ("{cmd} export \"{prompt}\"{game} --dry-run", "the base card and the game destination, no write"),
        ("{cmd} export \"{prompt}\"{game} --approve-gamedir", "operator only: writes into the game's character folder"),
    ]),
    ("describe", ("describe", "what does", "prompt from", "reverse"), [
        ("{cmd} describe <card.png>", "prompt words plus the exact spec stored on the card"),
    ]),
    ("edit", ("edit", "change", "apply", "modify", "tweak"), [
        ("{cmd} describe <card.png>", "the exact spec stored on the card"),
        ("{cmd} sliders --game {g}", "every face and body slider by name"),
        ("{cmd} inspect <card.png> --fields", "every other stored value, settable through the spec's fields"),
        ("{cmd} apply --source <card.png> --dest out/cards/new.png --spec spec.json", "writes outside the game"),
    ]),
    ("sliders", ("slider", "sliders", "face name", "index"), [
        ("{cmd} sliders --game {g}", "face and body slider names, indexes and maker labels"),
    ]),
    ("make", ("make", "create", "new", "character", "card", "woman", "man", "girl", "boy"), [
        ("{cmd} index", "once: read installed cards into the local search cache"),
        ("{cmd} match \"{prompt}\"{game}", "the closest installed cards and why"),
        ("{cmd} make \"{prompt}\"{game} --dry-run", "the chosen base card and spec, no write"),
        ("{cmd} make \"{prompt}\"{game}", "writes the card under out/cards"),
    ]),
)


def plan(request: str) -> dict[str, Any]:
    """Route a plain-language request to the commands that fit. No model, no write."""
    text = " ".join(request.split())
    low = text.casefold()
    game = None
    if re.search(r"\b(hs2|honey\s*select(?:\s*2)?|honeyselect2)\b", low):
        game = "hs2"
    elif re.search(r"\b(koikatsu|koikatu|kk)\b", low):
        game = "kk"
    flag = f" --game {game}" if game else ""
    prompt = text.replace('"', "'")
    steps: list[dict[str, str]] = [{"command": f"{CMD} doctor", "why": "games, utilities, forge health and skill drift"}]
    routes: list[str] = []
    for name, words, commands in _ROUTES:
        if any(re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", low) for word in words):
            routes.append(name)
            for template, why in commands:
                steps.append({"command": template.format(cmd=CMD, game=flag, g=game or "kk", prompt=prompt), "why": why})
            break
    if not routes:
        steps.append({"command": f"{CMD} capabilities", "why": "what this forge can and cannot change"})
    notes = ["Commands marked operator only need an approve flag that a person types."]
    if not game and routes and routes[0] in ("make", "export", "edit", "likeness"):
        notes.append("The request named no game: add koikatsu or honey select 2, or pass --game kk|hs2.")
    return {
        "ok": True,
        "request": text,
        "route": routes[0] if routes else "overview",
        "game": game,
        "steps": steps,
        "notes": notes,
        "next": steps[1]["command"] if len(steps) > 1 else steps[0]["command"],
    }


# --- verify -------------------------------------------------------------

_RAN = re.compile(r"^Ran (\d+) tests? in ([0-9.]+)s", re.MULTILINE)
_SKIPPED = re.compile(r"skipped=(\d+)")
_FAILED = re.compile(r"^FAILED \((.*)\)", re.MULTILINE)


def summarize_unittest(output: str, returncode: int) -> dict[str, Any]:
    """Counts from unittest's closing lines."""
    ran = _RAN.search(output)
    tests = int(ran.group(1)) if ran else 0
    tail = output[_RAN.search(output).start():] if ran else output[-400:]
    skipped = sum(int(n) for n in _SKIPPED.findall(tail))
    failed = _FAILED.search(output)
    return {
        "ok": returncode == 0 and ran is not None and failed is None,
        "tests": tests,
        "skipped": skipped,
        "failures": failed.group(1) if failed else "",
    }


def _cause(output: str, lines: int = 12) -> list[str]:
    """Error lines plus head and tail, not the last N characters of a stack."""
    rows = [row for row in output.splitlines() if row.strip()]
    errors = [row for row in rows if re.search(r"\b(error|fail|traceback|exception)\b", row, re.IGNORECASE)]
    keep: list[str] = []
    for row in rows[:3] + errors[:lines] + rows[-6:]:
        if row not in keep:
            keep.append(row)
    return keep


def verify(quick: bool = False) -> dict[str, Any]:
    """Run the unit suite, then the JSON reader self-test unless quick or no dotnet."""
    if os.environ.get("ILLUSIONFORGE_IN_VERIFY") == "1":
        raise ForgeError("nested_verify", "verify was started from inside verify", "run verify from a shell, not from a test",
                         f"{CMD} verify --quick", code=2)
    root = forge_root()
    started = time.monotonic()
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root / "src") + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env["ILLUSIONFORGE_IN_VERIFY"] = "1"
    done = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
        cwd=str(root), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    output = (done.stdout or "") + (done.stderr or "")
    suite = summarize_unittest(output, done.returncode)
    report: dict[str, Any] = {
        "ok": suite["ok"],
        "tests": suite["tests"],
        "skipped": suite["skipped"],
        "failures": suite["failures"],
    }
    if not suite["ok"]:
        report["cause"] = _cause(output)
    if quick:
        report["jsonmini"] = "skipped: --quick"
    elif not shutil.which("dotnet"):
        report["jsonmini"] = "skipped: dotnet not found"
    else:
        project = root / "plugins" / "JsonMini.Tests"
        mini = subprocess.run(
            ["dotnet", "run", "--project", str(project), "-c", "Release", "--nologo"],
            cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        mini_out = (mini.stdout or "") + (mini.stderr or "")
        if mini.returncode == 0 and "jsonmini ok" in mini_out:
            report["jsonmini"] = "ok"
        else:
            report["jsonmini"] = "failed"
            report["ok"] = False
            report["jsonmini_cause"] = _cause(mini_out)
    report["seconds"] = round(time.monotonic() - started, 1)
    report["next"] = f"{CMD} doctor" if report["ok"] else f"{CMD} verify --quick"
    return report


def doc_commands(text: str) -> list[list[str]]:
    """`illusion-forge <sub> ...` spans in a document, split into words."""
    found: list[list[str]] = []
    for span in re.findall(r"`(" + re.escape(CMD) + r" [^`]+)`", text):
        words = span.split()
        found.append(words[1:])
    return found
