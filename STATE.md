# State

Latest change, 1.3.1 (2026-12-29): see the top of `CHANGELOG.md`; evidence in `QUALITY.md`. The open rows of the audit of that day are in the bundle's `PLAN.md` (T01).

Current truth only. History is in `CHANGELOG.md` and git.

- Version: 1.3.1 (`VERSION`, `src/illusionforge/__init__.py`, `pyproject.toml`), released and installed 2026-12-29.
- Last known good release: 1.3.1, tag `v1.3.1` on `0f95f86`; CI run 52626805573, CodeQL 52626804746; wheel sha256 `839e0dab…` (assets: wheel, sdist, `SHA256SUMS.txt`). `plugins/` is unchanged since 1.0.2, so 1.3.0 needs no maker-bridge zip.
- What works: card sniff/read/write for both games, every face and body slider by name, any stored field through `fields`, the phrase compiler, library index/match/make/describe, export and install-card behind `--approve-gamedir`, the stdio MCP server, `plan`, `verify`, and doctor with forge health, warnings and skill drift.
- Game folders come from environment variables, `illusionforge.local.json`, or a Steam library. The card index in `local/indexes` is a cache; `illusion-forge index` rebuilds it (cache version 3 since 1.3.0; about 7 s for 2,400 cards).
- Maker bridge: `Install.ps1` built the DLL for both games into `build/bridge` (2026-12-15); it is not installed into either game and has never been loaded in a running maker. `doctor` shows `bridge_dll_built`.
- Next action: release 1.3.0 by `docs/RELEASE.md` (step 7 refreshes the skill copies), then the operator-gated rows in `PLAN.md`.

## Open limits

- No real `export --approve-gamedir` into an installed game has run; export/install were tested against a fake root.
- No maker session: the plugin is not installed, and `visual_checked` stays false.
- README presentation screenshots predate 1.1.0.

## Dead ends

- Parsing Honey Select 2 coordinate bytes with the Koikatsu outfit reader raises `UnicodeDecodeError`; they pass through.
- Treating every unknown word as a card name made ordinary descriptions match nothing, and sex words matched arbitrary community cards. Descriptions, sex words and looks have their own lists in `library/match.py`.
- Clamping sliders to 0..1 changes most community cards; do not add it back.

## Map

`src/illusionforge/cli.py` (CLI), `agent.py` (error envelopes, plan, verify), `discover.py` (games, tools, doctor), `cards/`, `spec/`, `library/`, `bridge/`, `mcp/server.py`; `plugins/MakerBridge` (BepInEx plugin), `plugins/JsonMini.Tests`; `skills/illusion-forge`; `tests/`.

## Commands

`illusion-forge doctor`, `illusion-forge plan "<request>"`, `illusion-forge verify [--quick]`, `illusion-forge capabilities [--full]`. Install: `Install.ps1`. Release: `docs/RELEASE.md`.
