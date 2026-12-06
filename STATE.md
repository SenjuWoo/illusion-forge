# State

- Version 1.1.0.
- The package reads and writes character cards, compiles a prompt, and searches cards installed with the game.
- Game folders come from environment variables, `illusionforge.local.json`, or a Steam library.
- The maker plugin builds against the local game's BepInEx and UnityEngine assemblies. The test suite does not launch the game and does not copy the plugin into it.
- `visual_checked` stays false until a maker screenshot produced by this tool has been reviewed.
- 1.0.2: Honey Select 2 eye color writes `pupil[].pupilColor` (file edit, index, summary and plugin); color words such as "blue eyes" no longer count as a card name. README rebuilt with real-run shots and `docs/icon.svg`.
- 1.1.0: `describe` (card to prompt plus exact spec), `make --dry-run` and `make --count N` batch variants with a manifest, and game-folder writes only through `export`/`install-card --approve-gamedir` (existing destination refused unless `--overwrite`). `make` still has no override flag. Export/install were tested against a fake root in temp folders; against the real games only `--dry-run` previews ran.
- Next, only with an explicit approve flag: install the plugin, open the character maker, then ping the bridge.
