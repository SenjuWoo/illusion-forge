"""Copy the closest library card and apply only the prompt's differences.

Face phrases move that card's existing sliders. They do not reset the face
to the middle of the slider. The card's outfit is kept. The write goes to
the destination, which the apply guard refuses when it is inside a game.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from illusionforge.cards.apply import apply_to_file, atomic_write
from illusionforge.cards.edit import apply_spec
from illusionforge.cards.load import load_card
from illusionforge.library.index import load_index
from illusionforge.library.match import no_match, rank
from illusionforge.logutil import debug
from illusionforge.paths import forge_root
from illusionforge.spec.sliders import resolve

MAX_COUNT = 20


# Body phrases that name a size outright; every other phrase is a move from the base card.
_ABSOLUTE = {"height", "bustsize"}


def spec_on_base(spec: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
    """Rewrite phrase-table values, which start at 0.5, into moves on this card."""
    adjusted = dict(spec)
    game = str(summary.get("game"))
    for part in ("face", "body"):
        shape = summary.get(f"{part}_shape") or []
        moved: dict[str, float] = {}
        for key, raw in (spec.get(f"{part}_sliders") or {}).items():
            if part == "body" and str(key).casefold() in _ABSOLUTE:
                moved[str(key)] = float(raw)
                continue
            index = resolve(game, part, key)
            if index is None or index < 0 or index >= len(shape):
                continue
            base = float(shape[index])
            # Stay in the stock range, but never pull back a base card that is already past it.
            moved[str(index)] = max(min(0.0, base), min(max(1.0, base), base + float(raw) - 0.5))
        adjusted[f"{part}_sliders"] = moved
    if spec.get("sex") is not None and spec.get("sex") == summary.get("sex"):
        adjusted["sex"] = None
    name = spec.get("name") or {}
    if not isinstance(name, dict) or not any(name.values()):
        adjusted["name"] = {}
    return adjusted


def _slug(source: Path) -> str:
    return re.sub(r"[^\w\-]+", "-", source.stem, flags=re.UNICODE).strip("-")[:48] or "card"


def _dest_for(source: Path, game: str, dest: str | None) -> Path:
    if dest:
        return Path(dest)
    return forge_root() / "out" / "cards" / f"{game}-{_slug(source)}.png"


def _apply_hit(
    hit: dict[str, Any],
    ranked: dict[str, Any],
    dest: str | Path | None = None,
    *,
    approve_gamedir: bool = False,
    dry_run: bool = False,
    roots: list[Path] | None = None,
) -> dict[str, Any]:
    """Write (or, when dry_run, only preview) one ranked hit as a new card."""
    source = Path(str(hit["path"]))
    card = load_card(source)
    summary = card.summary()
    spec = spec_on_base(ranked["spec"], summary)
    game = str(summary.get("game") or ranked["game"])
    target = _dest_for(source, game, str(dest) if dest else None)
    # The sex the written card will carry: the spec wins, else the base card.
    final_sex = spec.get("sex") if spec.get("sex") is not None else summary.get("sex")
    if dry_run:
        report = apply_spec(card, spec)
        report["dry_run"] = True
        report["written"] = False
    else:
        report = apply_to_file(source, target, spec, existing=card, approve_gamedir=approve_gamedir, roots=roots)
        report["dry_run"] = False
        report["written"] = True
    report["source"] = str(source)
    report["dest"] = str(target)
    report["game"] = game
    report["sex"] = final_sex
    report["match"] = {
        "score": hit["score"],
        "reasons": hit["reasons"],
        "confident": ranked["confident"],
        "fullname": hit.get("fullname") or "",
        "searched": ranked["searched"],
        "unmatched_words": ranked["unmatched_words"],
    }
    report["alternatives"] = [
        {"path": other["path"], "score": other["score"], "fullname": other.get("fullname") or "", "reasons": other["reasons"]}
        for other in ranked["hits"][1:4]
    ]
    notes = list(report.get("notes") or [])
    notes.append("The base is a library card. Face and body phrases are added to that card's sliders. Its outfit is kept.")
    notes.append("Clothing words are not turned into item ids.")
    if not ranked["confident"]:
        notes.append("No character name or type matched. The card is the nearest sex, color, or height hit.")
    report["notes"] = notes
    report["visual_checked"] = False
    debug(f"make source={source} dest={target} dry_run={dry_run} confident={ranked['confident']} score={hit['score']}")
    return report


def make_from_prompt(
    prompt: str,
    game: str | None = None,
    dest: str | None = None,
    limit: int = 8,
    index: dict[str, Any] | None = None,
    *,
    approve_gamedir: bool = False,
    dry_run: bool = False,
    roots: list[Path] | None = None,
) -> dict[str, Any]:
    """Write a card outside the game from the closest indexed character.

    ``approve_gamedir`` is a library-level switch for the export command;
    the ``make`` CLI does not expose it. With ``dry_run`` nothing is written
    and the report shows the spec that would be applied to the chosen base.
    """
    index = load_index() if index is None else index
    cards = index.get("cards") or []
    if not cards:
        raise ValueError("no card index; run illusionforge index")
    ranked = rank(prompt, cards, index.get("personality_labels") or {}, game=game, limit=limit)
    hits = ranked["hits"]
    if not hits:
        raise no_match(prompt, ranked)
    return _apply_hit(hits[0], ranked, dest, approve_gamedir=approve_gamedir, dry_run=dry_run, roots=roots)


def make_many_from_prompt(
    prompt: str,
    game: str | None = None,
    dest_dir: str | Path | None = None,
    count: int = 3,
    *,
    index: dict[str, Any] | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Write ``count`` variants, one per closest distinct library card.

    Each variant starts from the next closest base card, so outfits and any
    colors the prompt does not name differ between variants; fields the
    prompt does name are applied to every variant. Files are numbered, and
    a batch manifest JSON listing every card is written into the output
    folder (not with ``dry_run``).
    """
    if not isinstance(count, int) or isinstance(count, bool) or count < 1 or count > MAX_COUNT:
        raise ValueError(f"count must be between 1 and {MAX_COUNT}")
    index = load_index() if index is None else index
    cards = index.get("cards") or []
    if not cards:
        raise ValueError("no card index; run illusionforge index")
    ranked = rank(prompt, cards, index.get("personality_labels") or {}, game=game, limit=count)
    hits = ranked["hits"]
    if not hits:
        raise no_match(prompt, ranked)
    if len(hits) < count:
        raise ValueError(
            f"only {len(hits)} distinct library cards matched; asked for {count} variants "
            f"(searched {ranked['searched']} {ranked['game']} cards)"
        )
    out_dir = Path(dest_dir) if dest_dir else forge_root() / "out" / "cards"
    reports: list[dict[str, Any]] = []
    for position, hit in enumerate(hits[:count], start=1):
        hit_game = str(hit.get("game") or ranked["game"])
        target = out_dir / f"{hit_game}-{_slug(Path(str(hit['path'])))}-{position:02d}.png"
        reports.append(_apply_hit(hit, ranked, target, dry_run=dry_run))
    manifest: dict[str, Any] = {
        "prompt": prompt,
        "game": ranked["game"],
        "count": len(reports),
        "dry_run": dry_run,
        "cards": reports,
        "visual_checked": False,
    }
    manifest_path: Path | None = None
    if not dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = out_dir / "illusionforge-batch-manifest.json"
        atomic_write(manifest_path, json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))
    return {**manifest, "manifest": str(manifest_path) if manifest_path else None}
