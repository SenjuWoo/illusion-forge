"""Install a made card into a game's character folder, on purpose only.

``make`` always writes outside the game and has no override flag. Writing
into ``UserData/chara`` happens only here, and only when the caller passes
``approve_gamedir=True`` (the CLI ``--approve-gamedir`` flag, typed by a
person). The MCP server does not expose these functions. An existing
destination is refused unless ``overwrite`` is set.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from illusionforge.cards.apply import atomic_write
from illusionforge.cards.load import load_card
from illusionforge.discover import discover_games
from illusionforge.library.make import make_from_prompt

_APPROVE_MSG = "refusing to write into a game folder without --approve-gamedir"


def chara_dir(game_root: str | Path, sex: Any) -> Path:
    """The game's female/male character folder for a card sex byte (1/0)."""
    if sex == 1 and not isinstance(sex, bool):
        sub = "female"
    elif sex == 0 and not isinstance(sex, bool):
        sub = "male"
    else:
        raise ValueError(
            f"cannot tell which character folder this card belongs to (sex={sex!r}); "
            "use apply --approve-gamedir with an explicit --dest instead"
        )
    return Path(game_root) / "UserData" / "chara" / sub


def _game_root(game: str, games: dict[str, Any] | None) -> Path:
    found = discover_games() if games is None else games
    info = found.get(game)
    if not info:
        raise ValueError(f"{game} was not found; run illusionforge doctor")
    return Path(info["root"])


def install_card(
    source: str | Path,
    *,
    approve_gamedir: bool = False,
    game: str | None = None,
    overwrite: bool = False,
    games: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Copy an existing card file into its game's character folder."""
    if not approve_gamedir:
        raise PermissionError(_APPROVE_MSG)
    src = Path(source)
    if src.suffix.lower() != ".png":
        raise ValueError("character cards are .png files")
    summary = load_card(src).summary()
    card_game = str(summary.get("game"))
    if game and game != card_game:
        raise ValueError(f"card is {card_game} but --game says {game}")
    folder = chara_dir(_game_root(card_game, games), summary.get("sex"))
    dest = folder / src.name
    if dest.resolve() == src.resolve():
        raise PermissionError("card is already in the game character folder; refusing to overwrite the source")
    existed = dest.is_file()
    if existed and not overwrite:
        raise FileExistsError(f"destination exists: {dest}; pass --overwrite to replace it")
    data = src.read_bytes()
    atomic_write(dest, data)
    return {
        "ok": True,
        "installed": True,
        "source": str(src),
        "dest": str(dest),
        "game": card_game,
        "sex": summary.get("sex"),
        "folder": str(folder),
        "overwritten": existed,
        "bytes": len(data),
        "visual_checked": False,
    }


def export_from_prompt(
    prompt: str,
    game: str | None = None,
    *,
    approve_gamedir: bool = False,
    overwrite: bool = False,
    dry_run: bool = False,
    index: dict[str, Any] | None = None,
    games: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Make a card from a prompt and install it into the game's folder.

    The destination filename is the one ``make`` would use outside the
    game, placed in ``UserData/chara/female`` or ``male`` by the sex the
    written card will carry. With ``dry_run`` nothing is written to the
    game or anywhere else, and the report shows the destination.
    """
    if not dry_run and not approve_gamedir:
        raise PermissionError(f"{_APPROVE_MSG}; pass --dry-run to preview the destination")
    preview = make_from_prompt(prompt, game, dry_run=True, index=index)
    card_game = str(preview.get("game"))
    folder = chara_dir(_game_root(card_game, games), preview.get("sex"))
    dest = folder / Path(str(preview["dest"])).name
    if dry_run:
        preview["dest"] = str(dest)
        preview["folder"] = str(folder)
        preview["installed"] = False
        return preview
    existed = dest.is_file()
    if existed and not overwrite:
        raise FileExistsError(f"destination exists: {dest}; pass --overwrite to replace it")
    report = make_from_prompt(prompt, game, dest=str(dest), approve_gamedir=True, index=index)
    report["installed"] = True
    report["folder"] = str(folder)
    report["overwritten"] = existed
    return report
