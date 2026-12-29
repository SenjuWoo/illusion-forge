# Changelog

## 1.3.1

- Fixed: a hair or clothing id set by hand was written to the card, reported as applied, and undone by the game on loading. The mod loader keeps its own record of the modded item and restores it; that record is now removed for the item you change, in Koikatsu and Honey Select 2. The answer names the mod item it replaced.

## 1.3.0

- Ordinary descriptions work. `make "koikatsu woman with long red hair, huge breasts and pale skin"` used to end in "no library card matched", because words such as long, huge or breasts were searched as character names. Descriptions no longer count as names, words about looks and clothes are optional hits, and a name that really is not installed gives an error that names the word and the command to run without it. `match` and `make` list words that had no effect in `unmatched_words`.
- Every face and body slider of both games has a name, taken from the games' own code: 52 face and 44 body on Koikatsu, 59 and 33 on Honey Select 2. `sliders --game kk|hs2` prints them with the maker's labels. Koikatsu faces were numbers only before, and height was the only named body slider. Old Honey Select 2 names still work as input.
- Changed output: the JSON from `compile` and `describe` (and the matching MCP tools) uses the new names as keys, so a script that reads the old ones needs the new spelling: `body_sliders.height` is now `body_sliders.Height`, `face_sliders.face_width` is `FaceBaseW`, `eye_width_1` is `EyeW`, and numbered Koikatsu face sliders have names. `sliders --game kk|hs2` lists every key.
- New body phrases for both games: bust, waist, hips, ass, thighs, shoulders, nipples and areolas. Koikatsu now takes face phrases, and Honey Select 2 takes height. Bust and height also help choose the base card. Run `index` once after updating.
- `"fields"` in a spec sets any other value stored on the card (hair ids, pupil size, makeup, `areolaSize`, `bustSoftness`, personality). `inspect --fields` lists them all.
- Fixed: sliders outside 0..1 were cut back to that range, which changed the character on most community cards when `describe` output was applied. They are now written as given.
- Fixed: `named Aoi Tanaka with blue eyes` stored the rest of the sentence in the name, and a name such as "Tall" was also read as a description.
- `describe` includes every body slider. `plan` has a route for matching a photo or reference picture.
- Bridge payloads that use slider names must say `"game"`, since the same name has a different index in each game.

## 1.2.1

- `AGENTS.md` gains the learning-loop rule: read `lesson-inbox/` before working and settle each lesson on its merits, and hand anything another owner's tool, forge or skill taught you to that owner through the bundle's lesson tool instead of editing their tree. No command or option changed.

## 1.2.0

- The MCP server now speaks the MCP stdio transport: one JSON object per line. Before, it read only `Content-Length` headers, so Claude, Codex and other stdio clients got no answer at all. Header-framed clients still work; the first message decides the framing. `initialize` answers with the client's protocol version when it is 2024-11-05, 2025-03-26, 2025-06-18 or 2025-11-25. A tool call missing an argument is now a tool error, not "unknown tool".
- girl, girls, lady, ladies and women set sex 1; boy, boys, guy, guys and men set sex 0. These words are no longer searched as card names, so "koikatsu boy with black hair" no longer picks a community card called "Boy b Inkling" as a confident hit; it picks what "koikatsu man with black hair" picks. `named "Girl"` still finds a card called Girl. loli and child still do not set sex.
- Machine contract: every command takes `--json`; output is compact JSON when piped. Every failure is one JSON object with `error`, `message`, `fix` and `next`; under `--json` it is on stdout with stderr empty. Exit codes: 0 ok, 1 failed, 2 usage error, invalid input or refused write (was 1 for most), 4 missing dependency. `bridge` against a closed port names the install-bridge path; a bad `--payload` says it must be a JSON object.
- New `verify [--quick]` (unit tests plus the JsonMini self-test) and `plan "<request>"` (routes a request to the commands that fit). `Run-Tests.bat` runs `verify`. `capabilities` lists commands and exit codes, with `--full` for usage.
- `doctor` separates forge health from the PC: dependencies, `.venv`, index age, built bridge DLLs, installed-skill drift by content hash, configured game folders that no longer exist, and a `warnings` list where each entry carries a fix.
- `build-bridge` keeps dotnet's output off stdout, so stdout is one JSON object; a failed build reports its error lines plus head and tail.
- `Install.ps1` creates `.venv` from a base Python 3.11+ when it is missing, installs kkloader and Pillow, copies the skill into `~/.claude/skills` and `~/.agents/skills`, runs `verify --quick`, builds the bridge only when dotnet and a BepInEx game are present, and ends with `doctor`. `forge.cmd` without `.venv` prints one JSON error and exits 4, and runs Python with `-P`.
- `uabs-companion.json` registers the forge with its doctor and verify commands. The MCP fragment in `integration/` now starts `forge.cmd mcp` instead of system Python, which lacks kkloader.
- Agent docs: `AGENTS.md` is the one contract (entry command, exit codes, gate, release pointer); `CLAUDE.md` points to it; the skill runs `illusion-forge` instead of `python forge.py`. Release steps are in `docs/RELEASE.md`. The package also installs an `illusion-forge` console script.
- The sdist carries the whole forge: `MANIFEST.in` adds the agent docs, records, launcher, installer, companion files, skill, schemas and plugin sources, which the archive used to leave out. A test builds the sdist and checks every file that `AGENTS.md`, the skill and `docs/RELEASE.md` name is in it; `Install.ps1` and CI install setuptools so the test runs offline.
- CI adds Python 3.14 on Windows. New tests guard the agent contract, the listing byte ceiling, matching version files and the public text.

## 1.1.0

- README: `make` has no `--approve-gamedir` flag and always refuses a destination inside a game install; the override exists only on `apply`, `export` and `install-card`, and the MCP tools cannot set it.
- `export PROMPT --approve-gamedir` makes a card from a prompt and installs it straight into the game's `UserData/chara/female` or `male` folder, chosen by the sex the written card carries. An existing destination is refused unless `--overwrite` is passed. `--dry-run` shows the base card and the game destination without writing anything.
- `install-card CARD --approve-gamedir` copies a card you already made into the matching game folder, with the same existing-destination refusal unless `--overwrite`.
- `make --dry-run` previews the chosen base card and the exact spec that would be applied, writing nothing. `make --count N` (up to 20) writes one variant per closest distinct library card into an output directory, with an `illusionforge-batch-manifest.json` listing every card.
- `describe CARD` is the inverse of `compile`: it returns prompt words built from the card plus a spec carrying the card's exact slider and color values, for AI round-trips. The MCP server gains `illusion_describe`, and `illusion_make` gains `count` and `dry_run`. The MCP tools still cannot write inside a game folder.

## 1.0.2

- Honey Select 2 eye color now applies. These cards keep the iris color in `pupil[].pupilColor`, not `baseColor`, so `make`, `apply` and the maker plugin used to skip every Honey Select 2 eye color with "pupil baseColor was not on this card". The index and `inspect` now read the same key, and the index format moved to version 2, so run `illusionforge index` once to refresh the cache.
- A color word is no longer a character name. "blue eyes" used to pick a card named "Blue" as a confident name hit; feature pairs such as "blue eyes" and "big nose" are now left out of the whole-name match. `named "Blue"` still finds that card.
- README rebuilt with real-run terminal shots and the repository mark (`docs/icon.svg`).
- The maker plugin changed (eye color fallback), so this release ships `IllusionForge-1.0.2-maker-bridge.zip`. It was compiled for both games and not loaded in a running maker.

## 1.0.1

- `forge.py` started with an interpreter that lacks the card libraries now prints one JSON error naming the missing module and the two ways to fix it, and exits 4. Before, it ended in an import traceback.
- `forge.cmd`, `START-HERE.bat` and `Run-Tests.bat` pin delayed expansion off, so a folder whose name contains `!` is passed through intact.

## 1.0.0

- Local CLI and stdio MCP for Koikatsu and Honey Select 2 character cards.
- Offline prompt compiler for a fixed set of face phrases, colors, height, name, and sex.
- Honey Select 2 face slider names in a data file with a cited source. Koikatsu uses numeric face indexes.
- Maker bridge plugin that listens on loopback and applies fields by reflection while the maker is open.
- Tests cover sniffing, compilation, temporary card round-trips, the game-folder write guard, the bridge client, and MCP.
- The plugin is compiled for both games. It is not installed, and the maker was not launched.
- "short hair" is not a height. A later real height in the same sentence still is. "school uniform" does not also emit "uniform".
- An out-of-range slider does not mark the card dirty. Bridge face names are translated to indexes in the Python client. A timed-out command is dropped if the game has not started it, and refresh runs only for fields that were applied.
- `index`, `match`, and `make` search the character cards already installed with the games. `make` copies the closest card and applies the prompt on top of it. The card's outfit is kept. Face phrases are deltas from that card.
- Game installs are read from `ILLUSION_KK_ROOT`, `ILLUSION_HS2_ROOT`, `illusionforge.local.json`, or a Steam library. No install path is built into the package.
- Match prefers the stock `female` or `male` card when the prompt names nobody, ranks a folder named `Old` below the current copy, and breaks equal names toward the newer file. A name that is not installed returns no card. The index is parsed once per process, and `make` does not parse the chosen card twice.
