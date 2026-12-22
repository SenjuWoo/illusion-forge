# Validation

## Automated

- `illusion-forge verify` runs the unit suite and the JsonMini self-test; `--quick` runs the suite only.
- The suite covers card sniffing, the phrase table (including girl/boy/guy as sex words), temporary card edits, the game-folder write guard, the bridge client, the MCP stdio handshake in both newline-delimited JSON and Content-Length framing, library ranking, `describe`, batch/dry-run `make`, `export`/`install-card` against a fake game root in a temp folder, and the agent contract: `--json` usage envelopes and exit codes, listing byte ceilings, documented commands that exist, doctor skill drift by content hash, the companion manifest, the launcher without `.venv`, matching version files, and the public-text guard.
- Edits, `describe` to `apply` round-trips, `fields` and `make` run on small cards built in memory (`tests/synthetic.py`), so they also run in CI. Tests that open a real card run only when that card is installed.
- `dotnet run --project plugins/JsonMini.Tests -c Release` checks the JSON reader compiled into the plugin. Exit 0 prints `jsonmini ok`.
- Continuous integration runs the Python suite on Ubuntu (3.12) and Windows (3.12 and 3.14), and the JSON self-test on Ubuntu. It does not build the BepInEx plugin, because that build references the game's own assemblies.

## Checked by hand against installed cards

- An unmodified save returns the original bytes.
- A Honey Select 2 face phrase is applied as a delta on the chosen card's current slider.
- Height is body index 0 on both games. An out-of-range index does not mark the card dirty.
- Honey Select 2 coordinate bytes are not parsed as a Koikatsu outfit. Those bytes stay unchanged across a face edit.
- `make` copies a library card outside the game and leaves the source file's hash unchanged.
- `make "honey select 2 woman with blue eyes"` writes `pupil[0].pupilColor` and `pupil[1].pupilColor` on the copy of a stock card, and the copy reads back with that eye color (1.0.2).
- The maker plugin compiles for both games with the `pupilColor` fallback. It has not been loaded in a running maker.
- `describe` on an installed Koikatsu card, `make --count 3 --dry-run`, and `export --dry-run` for Honey Select 2 (1.1.0) ran read-only against the installed games: previews only, no card written into either game folder.

## Not covered

- The game is not launched.
- The plugin is not installed by the test suite.
- No maker screenshot has been reviewed. `visual_checked` is false.
- Clothing words are not item ids.
- `dump_catalog` and `screenshot` have not been run against a live process.
