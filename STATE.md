# State

Current truth only. History is in `CHANGELOG.md` and git.

- Version: 1.2.0 (`VERSION`, `src/illusionforge/__init__.py`, `pyproject.toml`).
- Last known good: the 1.2.0 tree passed `illusion-forge verify` (unit tests plus `jsonmini ok`); see that command's output for counts. Released 1.1.0 is on GitHub; 1.2.0 is committed locally and not yet pushed or tagged.
- What works: card sniff/read/write for both games, the phrase compiler, library index/match/make/describe, export and install-card behind `--approve-gamedir`, the stdio MCP server (newline-delimited JSON, Content-Length still read), `plan`, `verify`, and doctor with forge health, warnings and skill drift.
- Game folders come from environment variables, `illusionforge.local.json`, or a Steam library. The card index in `local/indexes` is a cache; `illusion-forge index` rebuilds it.
- Maker bridge: `Install.ps1` built the DLL for both games into `build/bridge` (2026-12-15); it is not installed into either game and has never been loaded in a running maker. `doctor` shows `bridge_dll_built`.
- Installed on this PC: `Install.ps1` ran on the 1.2.0 tree; doctor shows both skill copies `match` and no warnings.
- Next action: release 1.2.0 by `docs/RELEASE.md` (push, CI and CodeQL green on the SHA, build, tag, publish, then `Install.ps1`).

## Open limits

- No real `export --approve-gamedir` into an installed game has run; export/install were tested against a fake root.
- No maker session: the plugin is not installed, and `visual_checked` stays false.
- README presentation screenshots predate 1.1.0.

## Dead ends

- Parsing Honey Select 2 coordinate bytes with the Koikatsu outfit reader raises `UnicodeDecodeError`; they pass through.
- Treating girl/boy/guy as card-name words picked arbitrary community cards as confident hits (fixed in 1.2.0: they set sex).

## Map

`src/illusionforge/cli.py` (CLI), `agent.py` (error envelopes, plan, verify), `discover.py` (games, tools, doctor), `cards/`, `spec/`, `library/`, `bridge/`, `mcp/server.py`; `plugins/MakerBridge` (BepInEx plugin), `plugins/JsonMini.Tests`; `skills/illusion-forge`; `tests/`.

## Commands

`illusion-forge doctor`, `illusion-forge plan "<request>"`, `illusion-forge verify [--quick]`, `illusion-forge capabilities [--full]`. Install: `Install.ps1`. Release: `docs/RELEASE.md`.
