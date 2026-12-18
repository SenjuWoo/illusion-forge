# State

Current truth only. History is in `CHANGELOG.md` and git.

- Version: 1.2.1 (`VERSION`, `src/illusionforge/__init__.py`, `pyproject.toml`).
- Last known good: 1.2.1 released as tag `v1.2.1` on `53e3688` (2026-12-18), an `AGENTS.md`-only change over 1.2.0: the docs, contract, package and public-text tests passed locally (34), CI (Python 3.12 Ubuntu and Windows, 3.14 Windows, JSON reader) and CodeQL green on that SHA, no open Dependabot, code-scanning or secret-scanning alerts; downloaded assets matched `SHA256SUMS.txt` and `dist/` byte for byte. Release assets: wheel, sdist, `SHA256SUMS.txt`; no maker-bridge zip because `plugins/` is unchanged since 1.0.2. 1.2.0 (`d7b7792`) carries the last full local `illusion-forge verify` with `jsonmini ok`.
- What works: card sniff/read/write for both games, the phrase compiler, library index/match/make/describe, export and install-card behind `--approve-gamedir`, the stdio MCP server (newline-delimited JSON, Content-Length still read), `plan`, `verify`, and doctor with forge health, warnings and skill drift.
- Game folders come from environment variables, `illusionforge.local.json`, or a Steam library. The card index in `local/indexes` is a cache; `illusion-forge index` rebuilds it.
- Maker bridge: `Install.ps1` built the DLL for both games into `build/bridge` (2026-12-15); it is not installed into either game and has never been loaded in a running maker. `doctor` shows `bridge_dll_built`.
- Installed on this PC: `Install.ps1 -SkipBridge` ran on the 1.2.1 tree (its `verify --quick`: 98 tests ok); `illusion-forge --version` prints 1.2.1 and doctor shows both skill copies `match` and no warnings. On 1.2.0 a newline-delimited JSON `initialize` plus `tools/list` piped into `forge.cmd mcp` returned two lines: protocol 2025-06-18 and 12 tools.
- Learning loop (1.2.1): `AGENTS.md` Rules carries it; the lesson-inbox is read before work and closed with the bundle lesson tool.
- Next action: the operator-gated rows in `PLAN.md` (maker session, one real export per game).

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
