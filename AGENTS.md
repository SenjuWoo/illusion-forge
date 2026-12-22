# Agents

Illusion Forge edits Koikatsu and Honey Select 2 character cards from a prompt. This file is the one home of the agent contract; `CLAUDE.md` points here.

## Entry

- `illusion-forge <command>` on PATH, or `forge.cmd <command>` from this checkout. Both run `.venv` (made by `Install.ps1`). `forge.py` runs only under that venv's Python; under system Python it lacks kkloader and exits 4.
- Start with `illusion-forge doctor`, then `illusion-forge plan "<request>"`. `illusion-forge capabilities` lists every command and exit code (`--full` adds usage).
- Gate: `illusion-forge verify` (unit tests plus the JsonMini self-test), `illusion-forge verify --quick` (unit tests only).
- Every command prints JSON (compact when piped) and accepts `--json`. No command prompts; `--help` and `--version` start nothing.
- A failure is one JSON object with `error`, `message`, `fix` and `next` (the command to run next). Under `--json` it is on stdout and stderr stays empty.

Exit codes: `0` ok, `1` the action failed, `2` usage error, invalid input or a refused write, `4` missing dependency (Python package, `.venv`, or dotnet for `build-bridge`).

## Card loop

1. `illusion-forge index` once, then `illusion-forge match "<prompt>"` for the closest installed cards.
2. `illusion-forge make "<prompt>" --dry-run`, then `illusion-forge make "<prompt>"` (writes under `out/cards`).
3. `illusion-forge describe <card>` for prompt words plus the exact spec; `illusion-forge inspect <card> --fields` for every other stored value (hair ids, pupils, makeup, `areolaSize`, `bustSoftness`), which a spec sets through `"fields": {"body.areolaSize": 0.8}`.
4. The phrase table is a shortcut, not the limit. For a picture or a detailed brief, choose the values yourself: edit the `describe` spec of a close base card, then `illusion-forge apply --source <card> --dest <outside the game> --spec <file>`. `illusion-forge compile "<prompt>" --game kk` prints what the table alone gives.
5. `illusion-forge export "<prompt>" --dry-run` previews a game install. The write itself needs `--approve-gamedir`, which only the operator types.

MCP: `forge.cmd mcp` with the working directory set to this forge (stdio, newline-delimited JSON, 12 tools). Fragment: `integration/COMPANIONS.illusion-forge.json`; registry entry: `uabs-companion.json`.

## Rules

- Game installs are read-only unless the operator passes `--approve-gamedir` (`apply`, `export`, `install-card`) or `install-bridge --approve`. The MCP tools cannot write inside a game folder, and `make` has no override.
- Do not invent slider indexes, clothing ids, or ChaControl method signatures. Read the card, `illusion-forge sliders`, or the live bridge.
- Every face and body slider of both games has a name: `illusion-forge sliders --game kk|hs2`, read from the games' own enums. The two games order them differently, so a spec or a bridge payload that uses names carries `"game"`. Values outside 0..1 are normal on community cards and are written as given.
- Honey Select 2 coordinate bytes are passed through. Do not parse them with the Koikatsu outfit reader.
- Do not launch the game and do not copy the DLL in as part of a test.
- `visual_checked` stays false until a person has looked at a maker screenshot from a run that this forge started.
- Debug: `ILLUSIONFORGE_DEBUG=1` appends to `local/logs/illusionforge.log`.
- Learning loop: before working, read `lesson-inbox/` and take each lesson on its merits: fix what it proves (with a test), apply what holds, reject the rest with the reason, and close it with the bundle's `TOOLS/lesson.py done`. Anything you learn about a tool, forge or skill someone else owns that the next agent should not have to rediscover goes to that owner with `TOOLS/lesson.py drop <owner>`, never as an edit to their tree; a defect is one case of that, not its scope.

## Records

`STATE.md` current truth, `PLAN.md` open rows, `QUALITY.md` scores, `DECISIONS.md` design, `CHANGELOG.md` history. Release: `docs/RELEASE.md`.
