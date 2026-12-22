"""Command line for Illusion Forge.

Card output goes to the path you pass. A path inside a game install is
refused by ``make``/``apply`` and the MCP tools; only ``apply``, ``export``
and ``install-card`` take --approve-gamedir. install-bridge copies the DLL
only with --approve. Debug lines go to local/logs/illusionforge.log when
ILLUSIONFORGE_DEBUG=1.

Every command prints JSON (compact when stdout is not a terminal) and takes
--json. A failure is one JSON object with error, message, fix and next; under
--json it goes to stdout and stderr stays empty. Exit codes are in
illusionforge.agent.EXIT_CODES.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from illusionforge import __version__
from illusionforge.agent import CMD, EXIT_CODES, ForgeError, classify, envelope, plan, verify
from illusionforge.bridge.client import DEFAULT_PORT, exchange
from illusionforge.cards.apply import apply_to_file
from illusionforge.cards.load import card_fields, load_card
from illusionforge.cards.sniff import sniff_path
from illusionforge.discover import discover_games, doctor
from illusionforge.mcp.server import capabilities, serve
from illusionforge.paths import forge_root
from illusionforge.library.export import export_from_prompt, install_card
from illusionforge.library.index import build_index, load_index
from illusionforge.library.make import make_from_prompt, make_many_from_prompt
from illusionforge.library.match import rank
from illusionforge.spec.compile import compile_prompt
from illusionforge.spec.describe import describe_card
from illusionforge.spec.sliders import listing

# Listing commands stay under this many bytes unless --full is passed.
LISTING_CEILING = 8 * 1024


def _print(data: Any) -> None:
    if sys.stdout.isatty():
        json.dump(data, sys.stdout, ensure_ascii=False, indent=2, default=str)
    else:
        json.dump(data, sys.stdout, ensure_ascii=False, separators=(",", ":"), default=str)
    sys.stdout.write("\n")


def _load_spec(args: argparse.Namespace) -> dict[str, Any]:
    if args.spec:
        data = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("spec file must be an object")
        return data
    if args.prompt:
        return compile_prompt(args.prompt, args.game)
    raise ValueError("pass --spec or --prompt")


def _tail_cause(output: str) -> str:
    """Error lines plus head and tail of a wrapped tool's output."""
    rows = [row for row in output.splitlines() if row.strip()]
    errors = [row for row in rows if " error " in f" {row.lower()} " or ": error" in row.lower()]
    keep: list[str] = []
    for row in rows[:2] + errors[:10] + rows[-4:]:
        if row not in keep:
            keep.append(row)
    return "\n".join(keep)


def cmd_build_bridge(args: argparse.Namespace) -> int:
    """Compile the maker plugin against each installed game, plus the JSON self-test.

    dotnet's own output is captured, so stdout carries only the final JSON. A
    failed build reports its error lines plus head and tail.
    """
    root = forge_root()
    project = root / "plugins" / "MakerBridge" / "IllusionForge.MakerBridge.csproj"
    tests = root / "plugins" / "JsonMini.Tests" / "JsonMini.Tests.csproj"
    if not project.is_file():
        raise ForgeError("missing_project", "plugins/MakerBridge project is missing", "restore the checkout (git status)",
                         f"{CMD} doctor")
    if not shutil.which("dotnet"):
        raise ForgeError("missing_dependency", "dotnet was not found on PATH", "install the .NET SDK (10.x)",
                         f"{CMD} doctor", code=4)
    games = discover_games()
    if args.game:
        games = {key: value for key, value in games.items() if key == args.game}
    built: list[str] = []
    skipped: list[str] = []
    for game_id, info in games.items():
        managed = Path(info["managed"])
        core = Path(info["root"]) / "BepInEx" / "core"
        out = root / "build" / "bridge" / game_id
        if not (core / "BepInEx.dll").is_file():
            skipped.append(f"{game_id}: BepInEx.dll is not in {core}")
            continue
        command = [
            "dotnet", "build", str(project), "-c", "Release",
            "-o", str(out),
            f"-p:GameManaged={managed}",
            f"-p:BepInExCore={core}",
            "--nologo",
        ]
        result = subprocess.run(command, cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace")
        if result.returncode != 0:
            raise ForgeError("build_failed", f"dotnet build for {game_id} exited {result.returncode}:\n"
                             + _tail_cause(result.stdout + result.stderr),
                             "read the error lines; the build references the game's BepInEx and Managed folders",
                             f"{CMD} doctor")
        built.append(str(out / "IllusionForge.MakerBridge.dll"))
    if not games:
        skipped.append("no installed game was found")
    result = subprocess.run(
        ["dotnet", "run", "--project", str(tests), "-c", "Release", "--nologo"],
        cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise ForgeError("jsonmini_failed", "JsonMini self-test failed:\n" + _tail_cause(result.stdout + result.stderr),
                         "fix plugins/MakerBridge/JsonMini.cs", f"{CMD} verify")
    _print({"ok": True, "built": built, "skipped": skipped, "jsonmini": "ok"})
    return 0


def cmd_install_bridge(args: argparse.Namespace) -> int:
    """Copy the built DLL into BepInEx/plugins. Requires --approve."""
    if not args.approve:
        raise ForgeError("refused", "refusing to copy into the game without --approve",
                         "the operator passes --approve to allow this game write",
                         f"{CMD} install-bridge --game {args.game} --approve", code=2)
    games = discover_games()
    info = games.get(args.game)
    if not info:
        raise ForgeError("game_not_found", f"{args.game} was not found",
                         f"set ILLUSION_{args.game.upper()}_ROOT or the {args.game} key in illusionforge.local.json",
                         f"{CMD} doctor")
    dll = forge_root() / "build" / "bridge" / args.game / "IllusionForge.MakerBridge.dll"
    if not dll.is_file():
        raise ForgeError("not_built", "the bridge DLL has not been built", "build it first",
                         f"{CMD} build-bridge --game {args.game}")
    dest = Path(info["root"]) / "BepInEx" / "plugins" / "IllusionForge" / dll.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(dll, dest)
    _print({"ok": True, "copied": str(dest), "game": args.game})
    return 0


class _UsageError(SystemExit):
    """A usage error. Exit code 2, as argparse gives, for callers outside main()."""

    def __init__(self, message: str, command: str | None) -> None:
        super().__init__(2)
        self.message = message
        self.command = command

    def __str__(self) -> str:
        return self.message


class _Parser(argparse.ArgumentParser):
    """argparse that raises instead of printing, so main() picks the output form."""

    def error(self, message: str) -> None:  # type: ignore[override]
        parts = self.prog.split()
        raise _UsageError(message, parts[1] if len(parts) > 1 else None)


def _commands(parser: argparse.ArgumentParser, full: bool = False) -> list[dict[str, Any]]:
    sub = next(action for action in parser._actions if isinstance(action, argparse._SubParsersAction))
    helps = {choice.dest: choice.help for choice in sub._choices_actions}
    rows: list[dict[str, Any]] = []
    for name, child in sub.choices.items():
        row: dict[str, Any] = {"command": name, "help": helps.get(name) or ""}
        if full:
            row["usage"] = " ".join(child.format_usage().split())[len("usage: "):]
        rows.append(row)
    return rows


def _cmd_capabilities(args: argparse.Namespace) -> int:
    data = capabilities()
    data["entry"] = f"{CMD} <command> (PATH) or forge.cmd <command> from the checkout; both use .venv"
    data["commands"] = _commands(build_parser(), full=args.full)
    data["exit_codes"] = EXIT_CODES
    data["mcp"] = "forge.cmd mcp: stdio, newline-delimited JSON (Content-Length framing also read); 12 tools"
    data["next"] = f"{CMD} doctor"
    if not args.full:
        data["more"] = f"{CMD} capabilities --full adds each command's usage"
    _print(data)
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    report = verify(quick=args.quick)
    _print(report)
    return 0 if report["ok"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog=CMD, description="Honey Select 2 and Koikatsu character forge. Output is JSON.")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--json", action="store_true", help="accepted everywhere; output is always JSON")
    sub = parser.add_subparsers(dest="cmd", required=True, metavar="<command>")

    sub.add_parser("doctor", help="games, utilities, forge health and installed-skill drift").set_defaults(
        func=lambda _a: (_print(doctor()) or 0))
    caps = sub.add_parser("capabilities", help="commands, exit codes and what this version will and will not change")
    caps.add_argument("--full", action="store_true", help="add each command's usage")
    caps.set_defaults(func=_cmd_capabilities)

    plan_cmd = sub.add_parser("plan", help="route a plain-language request to the commands that fit")
    plan_cmd.add_argument("request", nargs="+")
    plan_cmd.set_defaults(func=lambda a: (_print(plan(" ".join(a.request))) or 0))

    verify_cmd = sub.add_parser("verify", help="the local gate: unit tests plus the JsonMini self-test")
    verify_cmd.add_argument("--quick", action="store_true", help="unit tests only, skip the dotnet self-test")
    verify_cmd.set_defaults(func=_cmd_verify)

    sniff = sub.add_parser("sniff", help="identify a card from the bytes after IEND")
    sniff.add_argument("path")
    sniff.set_defaults(func=lambda a: (_print(sniff_path(a.path)) or 0))

    inspect = sub.add_parser("inspect", help="summarize a character card")
    inspect.add_argument("path")
    inspect.add_argument("--fields", action="store_true", help="every face, body, hair and parameter field a spec's \"fields\" can set")
    inspect.set_defaults(func=lambda a: (_print(card_fields(load_card(a.path)) if a.fields else load_card(a.path).summary()) or 0))

    sliders = sub.add_parser("sliders", help="every face and body slider name and index, per game")
    sliders.add_argument("--game", choices=("kk", "hs2"), help="one game, with the maker's label for each slider")
    sliders.set_defaults(func=lambda a: (_print(listing(a.game)) or 0))

    index_cmd = sub.add_parser("index", help="read installed character cards into a local search cache")
    index_cmd.add_argument("--game", choices=("kk", "hs2"))
    index_cmd.set_defaults(func=lambda a: (_print(build_index(a.game)) or 0))

    match_cmd = sub.add_parser("match", help="find the closest installed cards for a prompt")
    match_cmd.add_argument("prompt")
    match_cmd.add_argument("--game", choices=("kk", "hs2"))
    match_cmd.add_argument("--limit", type=int, default=8)
    match_cmd.set_defaults(func=_cmd_match)

    make_cmd = sub.add_parser("make", help="copy the closest library card and apply the prompt")
    make_cmd.add_argument("prompt")
    make_cmd.add_argument("--game", choices=("kk", "hs2"))
    make_cmd.add_argument("--dest", help="output card file, or output directory when --count > 1")
    make_cmd.add_argument("--count", type=int, default=1, help="write this many variants from distinct base cards (max 20)")
    make_cmd.add_argument("--dry-run", action="store_true", help="show the chosen base and spec without writing a card")
    make_cmd.set_defaults(func=_cmd_make)

    compile_cmd = sub.add_parser("compile", help="turn a prompt into a spec without calling a model")
    compile_cmd.add_argument("prompt")
    compile_cmd.add_argument("--game", choices=("kk", "hs2"))
    compile_cmd.set_defaults(func=lambda a: (_print(compile_prompt(a.prompt, a.game)) or 0))

    apply_cmd = sub.add_parser("apply", help="write a changed card outside the game unless approved")
    apply_cmd.add_argument("--source", required=True)
    apply_cmd.add_argument("--dest", required=True)
    apply_cmd.add_argument("--spec")
    apply_cmd.add_argument("--prompt")
    apply_cmd.add_argument("--game", choices=("kk", "hs2"))
    apply_cmd.add_argument("--approve-gamedir", action="store_true")
    apply_cmd.set_defaults(func=lambda a: (_print(apply_to_file(
        a.source, a.dest, _load_spec(a), approve_gamedir=a.approve_gamedir
    )) or 0))

    describe_cmd = sub.add_parser("describe", help="describe a card as prompt words plus an exact spec")
    describe_cmd.add_argument("path")
    describe_cmd.set_defaults(func=lambda a: (_print(describe_card(a.path)) or 0))

    export_cmd = sub.add_parser("export", help="make a card and install it into the game's character folder")
    export_cmd.add_argument("prompt")
    export_cmd.add_argument("--game", choices=("kk", "hs2"))
    export_cmd.add_argument("--approve-gamedir", action="store_true", help="required to write into the game folder (not needed with --dry-run)")
    export_cmd.add_argument("--overwrite", action="store_true", help="replace the destination card if it already exists")
    export_cmd.add_argument("--dry-run", action="store_true", help="show the base card and game destination without writing")
    export_cmd.set_defaults(func=_cmd_export)

    install_cmd = sub.add_parser("install-card", help="copy a card file into the game's character folder")
    install_cmd.add_argument("path")
    install_cmd.add_argument("--game", choices=("kk", "hs2"))
    install_cmd.add_argument("--approve-gamedir", action="store_true", help="required to write into the game folder")
    install_cmd.add_argument("--overwrite", action="store_true", help="replace the destination card if it already exists")
    install_cmd.set_defaults(func=_cmd_install_card)

    bridge = sub.add_parser("bridge", help="send one command to the localhost maker bridge")
    bridge.add_argument("op", choices=("ping", "status", "apply", "dump_catalog", "screenshot"))
    bridge.add_argument("--port", type=int, default=DEFAULT_PORT)
    bridge.add_argument("--payload")
    bridge.set_defaults(func=_cmd_bridge)

    install = sub.add_parser("install-bridge", help="copy the DLL into the game; requires --approve")
    install.add_argument("--game", required=True, choices=("kk", "hs2"))
    install.add_argument("--approve", action="store_true")
    install.set_defaults(func=cmd_install_bridge)

    build = sub.add_parser("build-bridge", help="compile the plugin and run the JSON self-test")
    build.add_argument("--game", choices=("kk", "hs2"))
    build.set_defaults(func=cmd_build_bridge)

    sub.add_parser("mcp", help="speak MCP on stdin/stdout (newline-delimited JSON)").set_defaults(func=lambda _a: serve())

    # --json after the subcommand too. SUPPRESS keeps the top-level value.
    for child in sub.choices.values():
        child.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="accepted; output is always JSON")
    return parser


def _cmd_make(args: argparse.Namespace) -> int:
    if args.count < 1:
        raise ValueError("--count must be at least 1")
    if args.count > 1:
        if args.dest and Path(args.dest).suffix.lower() == ".png":
            raise ValueError("--dest is a card file; for --count > 1 pass a directory as --dest or omit it")
        report = make_many_from_prompt(args.prompt, args.game, args.dest, count=args.count, dry_run=args.dry_run)
    else:
        report = make_from_prompt(args.prompt, args.game, args.dest, dry_run=args.dry_run)
    _print(report)
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    """Make a card and install it into the game. Requires --approve-gamedir."""
    if not args.dry_run and not args.approve_gamedir:
        raise ForgeError("refused", "refusing to write into a game folder without --approve-gamedir",
                         "preview with --dry-run; the operator passes --approve-gamedir to allow the write",
                         f'{CMD} export "{args.prompt}" --dry-run', code=2)
    _print(export_from_prompt(
        args.prompt, args.game,
        approve_gamedir=args.approve_gamedir, overwrite=args.overwrite, dry_run=args.dry_run,
    ))
    return 0


def _cmd_install_card(args: argparse.Namespace) -> int:
    """Copy a card into the game character folder. Requires --approve-gamedir."""
    if not args.approve_gamedir:
        raise ForgeError("refused", "refusing to copy into the game without --approve-gamedir",
                         "the operator passes --approve-gamedir to allow this game write",
                         f"{CMD} install-card --help", code=2)
    _print(install_card(args.path, approve_gamedir=True, game=args.game, overwrite=args.overwrite))
    return 0


def _cmd_match(args: argparse.Namespace) -> int:
    index = load_index()
    if not index.get("cards"):
        raise ValueError(f"no card index; run {CMD} index")
    ranked = rank(args.prompt, index["cards"], index.get("personality_labels") or {}, game=args.game, limit=args.limit)
    ranked.pop("spec", None)
    _print(ranked)
    return 0


def _cmd_bridge(args: argparse.Namespace) -> int:
    payload: dict[str, Any] = {"op": args.op}
    if args.payload:
        extra = json.loads(args.payload)
        if not isinstance(extra, dict):
            raise ValueError("payload must be an object")
        extra["op"] = args.op
        payload = extra
    _print(exchange(payload, port=args.port))
    return 0


def _emit_error(body: dict[str, Any], json_mode: bool) -> None:
    """Under --json the error is on stdout and stderr stays empty; otherwise stderr."""
    stream = sys.stdout if json_mode else sys.stderr
    stream.write(json.dumps(body, ensure_ascii=False, separators=(",", ":"), default=str) + "\n")
    stream.flush()


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    argv = list(sys.argv[1:] if argv is None else argv)
    json_mode = "--json" in argv[: argv.index("--")] if "--" in argv else "--json" in argv
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except _UsageError as exc:
        command = exc.command
        if command is None:
            known = set(_names(parser))
            command = next((word for word in argv if word in known), None)
        next_cmd = f"{CMD} {command} --help" if command else f"{CMD} capabilities"
        body = envelope("usage", str(exc), "see the usage of that command", next_cmd)
        if json_mode:
            _emit_error(body, True)
        else:
            sys.stderr.write(f"{CMD}: error: {exc}\nnext: {next_cmd}\n")
        return 2
    try:
        code = args.func(args)
    except BrokenPipeError:
        return 0
    except Exception as exc:  # noqa: BLE001 - every failure becomes one JSON error
        body, code = classify(exc, getattr(args, "cmd", None), getattr(args, "port", None))
        _emit_error(body, json_mode)
        return code
    return int(code or 0)


def _names(parser: argparse.ArgumentParser) -> list[str]:
    return [row["command"] for row in _commands(parser)]


if __name__ == "__main__":
    raise SystemExit(main())
