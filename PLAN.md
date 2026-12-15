# Plan

Open rows only. Finished work leaves at release; `CHANGELOG.md` and git are the archive.

## Maker session (operator-gated; needs a game launch)

| # | Step | Gate |
|---|---|---|
| 1 | `illusion-forge build-bridge` (no DLL is built right now) | dotnet and BepInEx present |
| 2 | `illusion-forge install-bridge --game kk --approve` or `--game hs2 --approve` | operator approval |
| 3 | Start the game, open the character maker, then `illusion-forge bridge ping` and `illusion-forge bridge status` | operator launches the game |
| 4 | `illusion-forge bridge apply` with a spec that uses only verified fields | step 3 |
| 5 | `illusion-forge bridge screenshot`, then review the file under the game's BepInEx cache `IllusionForge` folder (end-of-frame capture), so `visual_checked` can become true | step 3, a person looks |
| 6 | `illusion-forge bridge dump_catalog`; clothing stays a suggestion unless the dump has a slot and an id | step 3 |

## Evidence

| # | Step | Gate |
|---|---|---|
| 7 | One approved real `illusion-forge export "<prompt>" --approve-gamedir` per game, then `index` and confirm the card through `match`/`describe` | operator approval |
| 8 | Refresh the README presentation screenshots from a 1.2.0 run | after 7 |

## Not in this version

Material Editor, ABMX, overlays, and any claim about the rendered face.
