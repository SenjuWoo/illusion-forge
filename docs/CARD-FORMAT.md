# Card format

Both games store a PNG and then a binary tail after `IEND`.

## Koikatsu

Marker `【KoiKatuChara】`, product 100, version `0.0.0` on the card that was read. kkloader owns this layout: a face-image blob, then lstInfo, then blocks. The local female card's blocks were Custom, Coordinate, Parameter, and Status.

Measured on that card:

- `shapeValueFace` length 52
- `shapeValueBody` length 44
- names for all 52 face and 44 body indexes: `illusion-forge sliders --game kk`
- `sex` was 1
- colors are four floats in 0..1: skin `skinMainColor`, hair part `baseColor` (also `startColor` and `endColor` when present), eyes `pupil[].baseColor`, eyebrows `eyebrowColor`
- clothes part 0 has an integer `id`

The two games use the same slider names at different indexes: `BustSize` is body 4 here and body 1 on Honey Select 2.

## Honey Select 2

Marker `【AIS_Chara】`, product 100, version `1.0.0` on the card that was read. After the version string: language int32, a 7-bit user id, a 7-bit data id, then lstInfo.

Measured on that card:

- face length 59 and body length 33, all named: `illusion-forge sliders --game hs2`. Height is body index 0, as on Koikatsu
- `sex` was 1
- `fullname` was present; `nickname` was not
- skin color field is `skinColor`
- eye color is `pupil[].pupilColor` (Koikatsu uses `pupil[].baseColor`); `whiteColor` and `blackColor` sit beside it and are not touched
- hair part colors include `baseColor`, `topColor`, and `underColor`
- blocks: KKEx, Custom, Coordinate, Parameter, GameInfo, Status, Parameter2, GameInfo2
- Coordinate's version string is `0.0.0`, and the Koikatsu outfit parser raises `UnicodeDecodeError` on those bytes. The block is copied through.

`body` also stores `bustSoftness`, `bustWeight`, `areolaSize`, `nipId`, `nipColor`, `underhairId`, `underhairColor`, `detailId`, `detailPower` and `skinGlossPower` in both games. `illusion-forge inspect <card> --fields` prints every stored value; a spec sets one with `"fields": {"body.areolaSize": 0.8}`.

An edit reserializes only Custom and Parameter. The other block payloads stay the bytes they were loaded with. A load that changes nothing writes the original file bytes.

## Sex

Cards read while writing this tool stored `sex` as 1 or 0 and no other value. The compiler emits 1 for female, woman, women, girl, girls, lady or ladies and 0 for male, man, men, boy, boys, guy or guys. "loli" and "child" do not set the byte.
