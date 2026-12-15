"""Find game installs and the utilities that already sit next to them.

Nothing here copies tools or writes into a game folder. A path is reported
only when the expected executable is actually on disk.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path
from typing import Any

from illusionforge import __version__
from illusionforge.paths import forge_root

_STEAM_PATH = re.compile(r'"path"\s+"([^"]+)"')

GAMES = {
    "kk": {
        "title": "Koikatsu",
        "exe": "Koikatu.exe",
        "api": ("BepInEx", "plugins", "KKAPI.dll"),
        "managed": ("Koikatu_Data", "Managed"),
        "marker": "【KoiKatuChara】",
    },
    "hs2": {
        "title": "Honey Select 2",
        "exe": "HoneySelect2.exe",
        "api": ("BepInEx", "plugins", "HS2API.dll"),
        "managed": ("HoneySelect2_Data", "Managed"),
        "marker": "【AIS_Chara】",
    },
}

TOOL_GLOBS = (
    ("kkmanager", "KKManager.exe"),
    ("hs2charedit", "HS2CharEdit.exe"),
    ("koikatu_chara_reader", "KoikatuCharaReader.exe"),
    ("sb3utility", "SB3Utility.exe"),
    ("zipstudio", "ZipStudio.exe"),
    ("dnspy", "dnSpy.exe"),
    ("card_image_replacer", "CardImageReplacer.exe"),
)


def local_config() -> dict[str, Any]:
    path = forge_root() / "illusionforge.local.json"
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("illusionforge.local.json must be an object")
    return data


def _configured_roots() -> list[Path]:
    roots: list[Path] = []
    for key in ("ILLUSION_KK_ROOT", "ILLUSION_HS2_ROOT", "ILLUSION_GAME_ROOT"):
        raw = os.environ.get(key, "").strip()
        if raw:
            roots.append(Path(raw))
    config = local_config()
    for key in ("kk", "hs2"):
        raw = config.get(key)
        if isinstance(raw, str) and raw.strip():
            roots.append(Path(raw))
    extra = config.get("extra_roots")
    if isinstance(extra, list):
        roots.extend(Path(item) for item in extra if isinstance(item, str))
    roots.extend(_steam_game_roots())
    return roots


def identify_game(root: Path) -> str | None:
    if not root.is_dir():
        return None
    for game_id, spec in GAMES.items():
        if (root / spec["exe"]).is_file():
            return game_id
    return None


def unescape_vdf(value: str) -> str:
    """Steam writes Windows paths with escaped backslashes."""
    return value.replace("\\\\", "\\")


def library_paths_from_vdf(text: str) -> list[Path]:
    return [Path(unescape_vdf(raw)) for raw in _STEAM_PATH.findall(text)]


def _steam_vdf_files() -> list[Path]:
    files: list[Path] = []
    program_files = os.environ.get("ProgramFiles(x86)", "").strip()
    if program_files:
        files.append(Path(program_files) / "Steam" / "steamapps" / "libraryfolders.vdf")
    home = Path.home()
    files.extend((
        home / ".steam" / "steam" / "steamapps" / "libraryfolders.vdf",
        home / ".local" / "share" / "Steam" / "steamapps" / "libraryfolders.vdf",
        home / "Library" / "Application Support" / "Steam" / "steamapps" / "libraryfolders.vdf",
    ))
    return files


def _steam_game_roots() -> list[Path]:
    """Game folders named by their exe under each Steam library. One directory level."""
    roots: list[Path] = []
    seen: set[str] = set()
    for vdf in _steam_vdf_files():
        if not vdf.is_file():
            continue
        try:
            libraries = library_paths_from_vdf(vdf.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        for library in libraries:
            common = library / "steamapps" / "common"
            if not common.is_dir():
                continue
            try:
                children = list(common.iterdir())
            except OSError:
                continue
            for child in children:
                if not child.is_dir() or not identify_game(child):
                    continue
                key = str(child.resolve()).casefold()
                if key not in seen:
                    seen.add(key)
                    roots.append(child)
    return roots


def describe_game(game_id: str, root: Path) -> dict[str, Any]:
    spec = GAMES[game_id]
    api = root.joinpath(*spec["api"])
    managed = root.joinpath(*spec["managed"])
    return {
        "id": game_id,
        "title": spec["title"],
        "root": str(root),
        "exe": str(root / spec["exe"]),
        "marker": spec["marker"],
        "api_dll": str(api),
        "api_present": api.is_file(),
        "managed": str(managed),
        "managed_present": managed.is_dir(),
        "bepinex": (root / "BepInEx" / "core" / "BepInEx.dll").is_file(),
        "unityengine": (managed / "UnityEngine.dll").is_file(),
    }


def discover_games() -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for root in _configured_roots():
        game_id = identify_game(root)
        if game_id and game_id not in found:
            found[game_id] = describe_game(game_id, root)
    return found


# Named utility folders are small. The game root itself is not walked:
# abdata and the managed folders are large and hold no standalone tool exe.
_UTILITY_DIR_NAMES = (
    "[UTILITY] KKManager",
    "[UTILITY] HS2CharEdit",
    "[UTILITY] KoikatuCharaReader",
    "[UTILITY] CardImageReplacer",
    "[UTILITY] Card Image Replacer",
    "[MODDING] Tools",
)


def _remember_tool(hits: list[dict[str, str]], seen: set[str], tool_id: str, match: Path) -> None:
    key = str(match.resolve()).lower()
    if key in seen:
        return
    seen.add(key)
    hits.append({"id": tool_id, "path": str(match)})


def _utility_folders(root: Path) -> list[Path]:
    folders: list[Path] = []
    for name in _UTILITY_DIR_NAMES:
        candidate = root / name
        if candidate.is_dir():
            folders.append(candidate)
    try:
        children = list(root.iterdir())
    except OSError:
        return folders
    for child in children:
        if not child.is_dir():
            continue
        low = child.name.lower()
        if "utility" in low or low in {"tools", "modding", "[modding] tools"}:
            if child not in folders:
                folders.append(child)
    return folders


def _scan_tools(root: Path) -> list[dict[str, str]]:
    hits: list[dict[str, str]] = []
    if not root.is_dir():
        return hits
    seen: set[str] = set()
    for tool_id, exe_name in TOOL_GLOBS:
        direct = root / exe_name
        if direct.is_file():
            _remember_tool(hits, seen, tool_id, direct)
    for base in _utility_folders(root):
        for tool_id, exe_name in TOOL_GLOBS:
            try:
                matches = list(base.rglob(exe_name))
            except OSError:
                continue
            for match in matches[:1]:
                _remember_tool(hits, seen, tool_id, match)
    return hits


def discover_tools() -> list[dict[str, str]]:
    tools: list[dict[str, str]] = []
    seen: set[str] = set()
    for game in discover_games().values():
        for tool in _scan_tools(Path(game["root"])):
            key = tool["path"].lower()
            if key not in seen:
                seen.add(key)
                tool = dict(tool)
                tool["game"] = game["id"]
                tools.append(tool)
    return tools


SKILL_NAME = "illusion-forge"


def skill_roots() -> list[Path]:
    """Agent skill folders this forge's installer copies the skill into.

    ILLUSIONFORGE_SKILL_ROOTS (os.pathsep separated) replaces the defaults.
    """
    raw = os.environ.get("ILLUSIONFORGE_SKILL_ROOTS")
    if raw is not None:
        return [Path(item) for item in raw.split(os.pathsep) if item.strip()]
    home = Path.home()
    return [home / ".claude" / "skills", home / ".agents" / "skills"]


def tree_digest(folder: Path) -> str | None:
    """SHA-256 over every file's relative path and bytes. None when absent."""
    if not folder.is_dir():
        return None
    digest = hashlib.sha256()
    for path in sorted(p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        digest.update(path.relative_to(folder).as_posix().encode("utf-8") + b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def skill_drift() -> dict[str, Any]:
    """Installed skill copies compared with the source by content hash, never by version."""
    source = forge_root() / "skills" / SKILL_NAME
    want = tree_digest(source)
    copies: list[dict[str, Any]] = []
    for root in skill_roots():
        if not root.is_dir():
            continue
        target = root / SKILL_NAME
        have = tree_digest(target)
        state = "missing" if have is None else ("match" if have == want else "drift")
        copies.append({"path": str(target), "state": state})
    return {"source_sha256": (want or "")[:16], "copies": copies}


def configured_paths() -> list[dict[str, str]]:
    """Game folders named in the environment or illusionforge.local.json that no longer exist."""
    missing: list[dict[str, str]] = []
    for key in ("ILLUSION_KK_ROOT", "ILLUSION_HS2_ROOT", "ILLUSION_GAME_ROOT"):
        raw = os.environ.get(key, "").strip()
        if raw and not Path(raw).is_dir():
            missing.append({"source": key, "path": raw})
    try:
        config = local_config()
    except (OSError, ValueError) as exc:
        return missing + [{"source": "illusionforge.local.json", "path": f"unreadable: {exc}"}]
    for key in ("kk", "hs2"):
        raw = config.get(key)
        if isinstance(raw, str) and raw.strip() and not Path(raw).is_dir():
            missing.append({"source": f"illusionforge.local.json:{key}", "path": raw})
    extra = config.get("extra_roots")
    if isinstance(extra, list):
        for item in extra:
            if isinstance(item, str) and item.strip() and not Path(item).is_dir():
                missing.append({"source": "illusionforge.local.json:extra_roots", "path": item})
    return missing


def _module_present(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def forge_health(games: dict[str, dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """What the forge itself needs, apart from what the PC has installed."""
    root = forge_root()
    warnings: list[dict[str, str]] = []
    deps = {"kkloader": _module_present("kkloader"), "PIL": _module_present("PIL")}
    venv = (root / ".venv" / "Scripts" / "python.exe").is_file() or (root / ".venv" / "bin" / "python").is_file()
    from illusionforge.library.index import index_path

    index = index_path()
    index_state: dict[str, Any] = {"present": index.is_file()}
    if index.is_file():
        index_state["age_days"] = round((time.time() - index.stat().st_mtime) / 86400, 1)
    else:
        warnings.append({"id": "no_index", "message": "the card search index has not been built",
                         "fix": "illusion-forge index"})
    bridge = {gid: (root / "build" / "bridge" / gid / "IllusionForge.MakerBridge.dll").is_file() for gid in games}
    skills = skill_drift()
    for copy in skills["copies"]:
        if copy["state"] != "match":
            warnings.append({"id": f"skill_{copy['state']}", "message": f"installed skill {copy['state']}: {copy['path']}",
                             "fix": "powershell -NoProfile -ExecutionPolicy Bypass -File Install.ps1"})
    for item in configured_paths():
        warnings.append({"id": "configured_path_missing", "message": f"{item['source']} names {item['path']}, which does not exist",
                         "fix": "correct or clear it in illusionforge.local.json or the environment"})
    if not venv:
        warnings.append({"id": "no_venv", "message": "forge.cmd needs .venv beside it",
                         "fix": "powershell -NoProfile -ExecutionPolicy Bypass -File Install.ps1"})
    if not shutil.which("dotnet"):
        warnings.append({"id": "no_dotnet", "message": "dotnet was not found; build-bridge and the JsonMini self-test need the .NET SDK",
                         "fix": "install the .NET SDK, then illusion-forge build-bridge"})
    health = {
        "version": __version__,
        "python": sys.version.split()[0],
        "venv": venv,
        "dependencies": deps,
        "index": index_state,
        "bridge_dll_built": bridge,
        "skill": skills,
    }
    return health, warnings


def doctor() -> dict[str, Any]:
    games = discover_games()
    health, warnings = forge_health(games)
    for game_id in GAMES:
        if game_id not in games:
            warnings.append({"id": f"no_game_{game_id}", "message": f"{GAMES[game_id]['title']} was not found",
                             "fix": f"set ILLUSION_{game_id.upper()}_ROOT or the {game_id} key in illusionforge.local.json"})
    return {
        # ok is forge health: the package imports its dependencies. A missing game,
        # index, DLL or skill copy is a named warning with a fix.
        "ok": all(health["dependencies"].values()),
        "forge": "illusionforge",
        "health": health,
        "games": games,
        "missing_games": [game_id for game_id in GAMES if game_id not in games],
        "tools": discover_tools(),
        "warnings": warnings,
        "bridge_port_default": 47331,
        "notes": [
            "Card writes stay outside the game folder unless apply, export or install-card is given an explicit destination and --approve-gamedir.",
            "The maker bridge is a separate DLL. doctor does not launch the game and does not copy that DLL in.",
        ],
    }
