# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 1.3.1
Commit: 53e42ff87252
Date: 2026-12-29
Assessor: self-assessment by the implementing agent from fresh command output in this session (verify, CLI and MCP smokes against the installed libraries), not from the builder's memory alone
Verdict: usable-with-gaps
Bar: the utility editors shipped with the games (KKManager, HS2CharEdit) for direct manual editing. This forge is measured against its own bar instead: a prompt-driven CLI/MCP workbench whose writes are guarded and reversible, not a GUI editor.

| Dimension | Score | Evidence |
|---|---|---|
| Hair and clothing ids (1.3.1) | 4 | cmd: a card with the mod loader's record keeps the edited id, loses only that record and keeps other mods' data; the loader's source restores an item only from that record. Not checked: the card in the running game. |
| Works as asked (every requested feature, end to end) | 4 | run: against the installed library (2,431 cards): "koikatsu woman with long red hair green eyes huge breasts pale skin" and a matching Honey Select 2 prompt returned "no library card matched" on 1.2.1 and return trait-ranked bases now; `describe` to `apply` reproduced every face and body slider on the sampled real cards of both games. Real export into a game folder: not run. |
| Output quality (look, feel, sound, craft against the bar) | 3 | run: every command prints one JSON object; errors carry error/message/fix/next. compare: no rendered look has been checked; `visual_checked` stays false and the README shots predate 1.1.0. |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | run: tests cover `--json` usage envelopes, refused writes, a closed bridge port, a bad payload, a missing `.venv`, a failed dotnet build, both MCP framings, slider values outside 0..1, and `fields` with an unknown path or the wrong kind of value. Known gap: a batch that fails part-way leaves earlier variants written. |
| Code and data health (structure, no dead or copied leftovers) | 4 | run: the unit suite is green (count in `verify` output). file: one slider table for both games, taken from the game enums; one slider writer for face and body. |
| Install, docs and packaging (a stranger can use it) | 4 | run: `Install.ps1` under Windows PowerShell 5.1 in a fresh clone with no `.venv` created it, installed kkloader and Pillow, copied the skill, passed `verify --quick` and printed `--version` 1.2.0; on this checkout it reused `.venv`, built both bridge DLLs and ended with doctor showing both skill copies `match` and no warnings. file: AGENTS.md is the one contract and a test checks every `illusion-forge` command it names; `docs/RELEASE.md` is the one release path. |
| Evidence (what was really run or seen, not assumed) | 4 | run: `illusion-forge verify` on the final tree with `jsonmini ok`; card edits now also run on cards built in memory, so CI exercises them. Not run for 1.3.0: CI, a write into a real game folder, a maker launch, a rendered-appearance check. |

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
