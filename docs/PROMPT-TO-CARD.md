# Prompt to card

`forge compile` reads the sentence and fills a spec. Pass `--game kk` or `--game hs2` when the sentence does not name the game. If it names both, compilation stops.

The table is a shortcut for quick requests. A model that has a picture or a detailed brief gets a better result by writing the spec itself; see "Write the spec yourself" below.

Face and body phrases start at 0.5 and add a fixed delta. They work on both games unless the table says otherwise:

| Phrase | Slider | Delta |
| --- | --- | --- |
| wide, round, chubby face / narrow, slim, small face | FaceBaseW | +/-0.25 |
| big, large, huge eyes / small, tiny eyes | EyeW, EyeH | +/-0.20 |
| big, large, huge nose / small, tiny nose | NoseAllW (Honey Select 2) | +/-0.20 |
| big, full, thick lips / small, thin lips | MouthH (Honey Select 2) | +/-0.20 |
| wide, big mouth / small, narrow mouth | MouthW | +/-0.20 |
| long, big ears / small ears | EarSize | +/-0.20 |
| thick, wide waist / narrow, slim, tiny waist | WaistUpW | +/-0.25 |
| wide, thick hips / narrow, slim hips | WaistLowW | +/-0.25 |
| hourglass figure | WaistUpW -0.25, WaistLowW +0.25 | |
| big, fat, round, plump / small, flat ass (butt, booty, bottom) | Hip | +/-0.25 |
| thick, plump thighs, thick legs / thin, slim thighs or legs | ThighUpW, ThighLowW (ThighUp, ThighLow on Honey Select 2) | +/-0.25 |
| broad, wide / narrow shoulders | BodyShoulderW | +/-0.25 |
| puffy nipples or areolas | AreolaBulge | +0.30 |
| big, thick nipples | NipWeight | +0.30 |

Absolute values: `BustSize` is 0 for a flat chest, 0.2 small or petite, 0.5 medium, 0.8 big, full or busty, 1.0 huge, massive or gigantic (breasts, boobs, tits, bust, chest). `Height` is very short 0.15, short 0.25, average height 0.50, tall 0.85. Big areolas set the field `body.areolaSize` to 0.9, small ones to 0.2. A height word is skipped when the next word is a hair or clothing noun; a later one in the same sentence still counts, so "short hair who is short" is height 0.25.

Hair and eye colors are matched from phrases such as "black hair", "red wavy hair", "silver-haired" and "blue eyes". Skin phrases are pale, fair, tan, and dark. The color numbers are table values, not samples from a card.

`named "First Last"` splits on the last word into firstname and lastname, and sets fullname to the whole string. Without quotes the capitalized words after `named` are the name. Words inside a name are never read as a description. A card that lacks one of those fields skips it.

female, woman, women, girl, girls, lady and ladies set sex 1. male, man, men, boy, boys, guy and guys set sex 0. These words are not searched as card names, so "girl" picks the same card "woman" would; `named "Girl"` still finds a card called Girl. "gal" stays a gyaru search alias and does not set sex. "loli" and "child" do not set sex.

Clothing words are listed once in `unmapped` with the reason that no catalog was installed. They do not become item ids. A longer phrase wins its own span, so "school uniform" is not also "uniform", and a later separate "uniform" is still listed.

`forge index` reads the character cards already in each game's `UserData/chara` folder. `forge match` lists the closest cards. `forge make` copies the closest one and then applies the prompt.

The copy keeps that card's face, body, and outfit. A face or body phrase is added to the card's current slider; it is not a reset to 0.5. Bust and height phrases are absolute. Hair, eye, and skin colors replace the card's colors when the prompt names them. A name in the prompt replaces the card's name.

Descriptions such as "long red hair" or "huge breasts" are never searched as card names. Words about looks or clothes ("sexy", "school uniform") pick a card whose file, character or personality name has them, and are ignored when none does; `unmatched_words` lists the ones that had no effect. They do not become item ids. Any other word the forge does not know is read as a character name: when no card has it, the result is an error that names the word and gives the same command without it.

Search aliases, used only for matching: gyaru/gal and ojousama/ojou. A word of five letters or more also matches a longer card word that starts with it, so "school" finds a card named schoolgirl. The "2" in "honey select 2" is not used as a name. A longer stored name beats a shorter one that is only part of it, so Tina Armstrong beats a card named Tina. A match is confident only when a filename, a character name, or a stock personality label hit. Color and sex alone are reported as not confident.

When the prompt names nobody, a card that sits directly in the `female` or `male` folder is preferred, and color, height and bust still beat that preference. A folder named `Old` ranks below the current copy of the same character. Equal name scores prefer the newer file. A height phrase is not also a character name, so "short woman" does not search for someone named Short; `named "Short"` does.

## Write the spec yourself

1. `illusion-forge match "<sex, hair, eyes, skin, build>" --game hs2` for a close base card.
2. `illusion-forge describe <base.png>`: its `spec` holds every face and body slider by name and the exact colors. Save it and change the numbers.
3. `illusion-forge inspect <base.png> --fields` for everything else on the card. Set those through `fields`, by dotted path: `"fields": {"body.areolaSize": 0.8, "face.pupil.0.pupilW": 0.7, "hair.parts.0.id": 12}`. A path that is not on the card, or a value of another kind, is listed in `skipped`.
4. `illusion-forge apply --source <base.png> --dest out/cards/new.png --spec spec.json`

Slider values outside 0..1 are written as given. Colors are 0..1 floats, or 0..255 when a channel is above 1.
