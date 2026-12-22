# Plan

Open rows only. Finished work leaves at release; `CHANGELOG.md` and git are the archive.

## Maker session (operator-gated; needs a game launch)

| # | Step | Gate |
|---|---|---|
| 1 | `illusion-forge install-bridge --game kk --approve` or `--game hs2 --approve` (the DLLs in `build/bridge` are current) | operator approval |
| 2 | Start the game, open the character maker, then `illusion-forge bridge ping` and `illusion-forge bridge status` | operator launches the game |
| 3 | `illusion-forge bridge apply` with a spec that uses only verified fields | step 2 |
| 4 | `illusion-forge bridge screenshot`, then review the file under the game's BepInEx cache `IllusionForge` folder (end-of-frame capture), so `visual_checked` can become true | step 2, a person looks |
| 5 | `illusion-forge bridge dump_catalog`; clothing stays a suggestion unless the dump has a slot and an id | step 2 |

## Evidence

| # | Step | Gate |
|---|---|---|
| 6 | One approved real `illusion-forge export "<prompt>" --approve-gamedir` per game, then `index` and confirm the card through `match`/`describe` | operator approval |
| 7 | Refresh the README presentation screenshots from a 1.3.0 run | after 6 |

## Operator decisions

| # | Step | Gate |
|---|---|---|
| 8 | Archive or delete the ignored `local/private/STATE.md` and `local/private/VALIDATION.md`: stale 1.0.0 notes ("No git remote", 40 tests) that contradict `STATE.md` | operator decides |

## Not in this version

Material Editor, ABMX, overlays, and any claim about the rendered face.
