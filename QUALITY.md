# Quality assessment

How good the current version really is, scored from evidence. "Done" means the
tasks are finished; this file says whether the result is good. Re-assess after
every release or any change that touches what is scored here.

Version: 1.1.0
Commit: c8ffb152ba72
Date: 2026-12-05
Assessor: self-assessment by the implementing agent from fresh command output in this session (tests, CLI smokes against the installed libraries), not from the builder's memory alone
Verdict: usable-with-gaps
Bar: the utility editors shipped with the games (KKManager, HS2CharEdit) for direct manual editing. This forge is measured against its own bar instead: a prompt-driven CLI/MCP workbench whose writes are guarded and reversible, not a GUI editor.

| Dimension | Score | Evidence |
|---|---|---|
| Works as asked (every requested feature, end to end) | 4 | run: `describe` on an installed Koikatsu card returned prompt words plus exact numeric spec; `make --count 3 --dry-run` returned 3 distinct bases with `written: false`; `export --dry-run` for Honey Select 2 resolved `UserData/chara/female/hs2-HS2ChaF_M.png`. Real (non-dry) export/install writes were exercised end to end only against a fake game root in temp folders (unit tests), by design. |
| Output quality (look, feel, sound, craft against the bar) | 3 | run: CLI/MCP JSON shapes match the existing commands (`dry_run`/`written` on make reports, manifest on batches). compare: no rendered look has been checked — `visual_checked` stays false and the README presentation shots still show 1.0.2-era runs. |
| Robustness (errors, edge cases, bad input, other mods/apps) | 4 | run: unit tests cover refusal without `--approve-gamedir`, existing-destination refusal and `--overwrite`, unknown-sex refusal, `--game` mismatch, count bounds (0 and 21 rejected), and `make --approve-gamedir` still exiting 2. Known gap: a batch that fails part-way leaves earlier variants written. |
| Code and data health (structure, no dead or copied leftovers) | 4 | run: the existing parse-once test still passes in the 63-test gate (load_card is called once per make). file: new work reuses `apply_to_file`'s guard, `spec_on_base`, and the phrase tables; `describe` and `export` are two small focused modules. |
| Install, docs and packaging (a stranger can use it) | 3 | file: README commands table, tour, CHANGELOG, VALIDATION and AGENTS updated in the same commit; doctor/capabilities text matches the new flag surface. Gap: release assets for 1.1.0 are built after CI on the exact SHA, and presentation screenshots predate this version. |
| Evidence (what was really run or seen, not assumed) | 4 | run: full local gate on the final tree — 63 unit tests OK (51 pre-existing + 12 new) and the JsonMini self-test (`jsonmini ok`), plus read-only CLI smokes against both installed game libraries. Not run: any write into the real game folders, a maker launch, or a rendered-appearance check. |

Scores: 1 broken, 2 works in part, 3 works with clear gaps, 4 good with small
gaps, 5 matches the bar. A 4 or 5 needs evidence from running, seeing or
comparing the result, not from reading the code. The verdict can be no better
than the lowest score allows.

## Weakest points
- The headline path — a real `export --approve-gamedir` into an installed game — has never been executed against a real game folder. It is proven against fake roots and dry-run previews only, so the first real export is still a first run.

## Not checked
- Real export/install into the installed Koikatsu or Honey Select 2 folders (deliberately not done while building; previews were dry-run only).
- Live maker session: plugin install, bridge ping, catalog dump, screenshot review. `visual_checked` remains false.
- CI on this exact commit at assessment time (runs after push, before tagging).

## Next to raise the score
- Run one approved real `export` per game, re-index, and confirm the new cards appear in `match`/`describe` from the game libraries; then a maker screenshot review to move output quality and evidence up.
