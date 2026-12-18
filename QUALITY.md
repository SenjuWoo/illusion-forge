# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 1.2.1
Commit: 53e3688c26f3 (release v1.2.1; AGENTS.md learning-loop rule only, scores carried from 2be95c9a)
Date: 2026-12-18
Assessor: self-assessment by the implementing agent from fresh command output in this session (verify, CLI and MCP smokes against the installed libraries), not from the builder's memory alone
Verdict: usable-with-gaps
Bar: the utility editors shipped with the games (KKManager, HS2CharEdit) for direct manual editing. This forge is measured against its own bar instead: a prompt-driven CLI/MCP workbench whose writes are guarded and reversible, not a GUI editor.

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 4 | run: two newline-delimited JSON lines (initialize, tools/list) piped into `forge.cmd mcp` returned two JSON lines with protocol 2025-06-18 and 12 tools; before 1.2.0 the same input returned 0 bytes. `make "koikatsu girl with black hair" --dry-run` now gives sex 1 and the same base as "woman"; "koikatsu boy" gives the stock male card. Real export into a game folder: not run. |
| Output quality (look, feel, sound, craft against the bar) | 3 | run: every command prints one JSON object; errors carry error/message/fix/next. compare: no rendered look has been checked; `visual_checked` stays false and the README shots predate 1.1.0. |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | run: tests cover `--json` usage envelopes (stderr empty, exit 2), refused writes (exit 2), a closed bridge port, a bad payload, `forge.cmd` without `.venv` (exit 4), a failed dotnet build keeping its error lines, and both MCP framings. Known gap: a batch that fails part-way leaves earlier variants written. |
| Code and data health (structure, no dead or copied leftovers) | 4 | cmd: `python -m unittest discover -s tests -q` in the project environment: 98 OK (2026-12-18), including the version-file agreement and public-text tests. file: the contract lives in one module (`agent.py`); version files are checked against each other by a test; sex words are one list shared by the compiler and the search. |
| Install, docs and packaging (a stranger can use it) | 4 | run: `Install.ps1` under Windows PowerShell 5.1 in a fresh clone with no `.venv` created it, installed kkloader and Pillow, copied the skill, passed `verify --quick` and printed `--version` 1.2.0; on this checkout it reused `.venv`, built both bridge DLLs and ended with doctor showing both skill copies `match` and no warnings. file: AGENTS.md is the one contract and a test checks every `illusion-forge` command it names; `docs/RELEASE.md` is the one release path. |
| Evidence (what was really run or seen, not assumed) | 4 | run: `illusion-forge verify` on the final tree (unit tests plus `jsonmini ok`; counts in its output), registry check through `companion_registry.py`; CI (3.12 Ubuntu and Windows, 3.14 Windows, JSON reader) and CodeQL green on d7b7792; the published assets matched `SHA256SUMS.txt` after download; `Install.ps1` then doctor on this PC with both skill copies `match`. Not run: a write into a real game folder, a maker launch, a rendered-appearance check. |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- The headline path, a real `export --approve-gamedir` into an installed game, has never been executed against a real game folder. It is proven against fake roots and dry-run previews only.
- The maker plugin has never been loaded in a running maker.

## Not checked
- Real export/install into the installed Koikatsu or Honey Select 2 folders.
- Live maker session: plugin install, bridge ping, catalog dump, screenshot review.

## Next to raise the score
- Run one approved real `export` per game, re-index, and confirm the new cards through `match`/`describe`; then a maker screenshot review (PLAN rows 1-7).
