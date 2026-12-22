---
name: illusion-forge
description: Use when editing Honey Select 2 or Koikatsu character cards, compiling a character prompt into a spec, or talking to the Illusion Forge maker bridge. Runs the local illusion-forge CLI and does not write into the game unless the operator passed the approve flag.
---

# Illusion Forge

Run `illusion-forge capabilities` for the commands and exit codes, `illusion-forge doctor` for the games it found, and `illusion-forge plan "<request>"` for the steps that fit. From the checkout, `forge.cmd <command>` is the same CLI. The full contract is the forge's `AGENTS.md`.

## Do this

1. `illusion-forge doctor` and use the game ids it prints (`kk`, `hs2`).
2. `illusion-forge index` once, then `illusion-forge make "<prompt>" --dry-run` and `illusion-forge make "<prompt>"`. `make` copies the closest installed card outside the game. Face and body phrases are deltas on that card and its outfit stays.
3. For a picture or a detailed brief, choose the numbers yourself: `illusion-forge describe <base card>` gives an exact spec, `illusion-forge sliders --game kk|hs2` names every face and body slider, `illusion-forge inspect <card> --fields` lists every other value a spec's `fields` can set, and `illusion-forge apply --source <card> --dest <new card> --spec <file>` writes it.
4. If the maker is open and the bridge was installed: `illusion-forge bridge status`, then `illusion-forge bridge apply --payload <json>`.

## Do not

- Write a destination under a game root. MCP apply cannot; the CLI needs `--approve-gamedir`, which the operator passes.
- Install the DLL without `install-bridge --approve` from the operator.
- Treat the phrase table as proof of appearance. `visual_checked` is false until a screenshot from a real maker session has been looked at.
- Use one game's slider indexes on the other, invent a clothing id, or parse a Honey Select 2 coordinate block as a Koikatsu outfit.
