"""Pick the installed card whose name or type is closest to a prompt.

A filename hit or a character-name hit outranks hair color. Color, height and
bust only break ties, or choose a card when the prompt names neither a person
nor a type. Nothing here writes a file.
"""

from __future__ import annotations

import re
from typing import Any

from illusionforge.agent import CMD, ForgeError
from illusionforge.library.index import tokens
from illusionforge.spec.compile import _CLOTHES, _COLORS, FEMALE_WORDS, HAIR_STYLE, MALE_WORDS, compile_prompt, split_name, words_of

# Search words only. gyaru and gal are the same request because the Koikatsu
# stock file is Gyaru and a Honey Select 2 card in this library is named Gal.
_ALIASES = {
    "gyaru": "gal",
    "gal": "gyaru",
    "ojousama": "ojou",
    "ojou": "ojousama",
}

_SIZES = {
    "big", "large", "huge", "massive", "giant", "gigantic", "enormous", "heavy", "full", "thick", "plump", "fat",
    "wide", "broad", "round", "chubby", "small", "tiny", "petite", "thin", "slim", "slender", "narrow", "flat",
    "medium", "average", "puffy",
}
_SHADES = {"pale", "fair", "tan", "tanned", "dark", "light", "bright", "deep"}
_PARTS = {
    "hair", "haired", "bangs", "ponytail", "twintails", "braid", "braids", "bun", "bob", "eyes", "eye", "eyed",
    "eyebrows", "skin", "skinned", "face", "nose", "lips", "mouth", "ears", "ear", "chin", "jaw", "cheeks", "neck",
    "shoulders", "breasts", "breast", "breasted", "boobs", "tits", "bosom", "nipples", "areolas", "areolae",
    "chest", "chested", "bust", "waist", "hips", "ass", "butt", "booty", "bottom", "thighs", "legs", "body",
    "figure", "build",
}

# "blue eyes", "long wavy red hair" and "huge breasts" describe the character,
# not a card, so they are blanked before any name search: a card named Blue is
# not a hit for "blue eyes". Text in named "..." is matched before that.
_DESCRIPTION = re.compile(
    r"(?<!\w)(?:(?:" + "|".join(sorted(map(re.escape, set(_COLORS) | _SIZES | _SHADES | set(HAIR_STYLE)), key=len, reverse=True))
    + r")\s+)+(?:" + "|".join(sorted(_PARTS, key=len, reverse=True)) + r")(?!\w)"
)

# Words about looks or clothes. A card whose name or personality has one is a
# hit, but a library without one is no reason to return nothing.
_SOFT = {word for phrase in _CLOTHES for word in phrase.split()} | {
    "outfit", "costume", "clothes", "clothing", "bikini", "bra", "panties", "thong", "stockings", "pantyhose",
    "thighhighs", "leotard", "bodysuit", "kimono", "yukata", "jacket", "coat", "sweater", "hoodie", "jeans", "shorts",
    "boots", "heels", "gloves", "glasses", "hat", "armor", "topless",
    "beautiful", "pretty", "cute", "sexy", "hot", "gorgeous", "attractive", "handsome", "elegant", "lewd", "slutty",
    "curvy", "voluptuous", "busty", "athletic", "muscular", "toned", "fit", "skinny", "mature", "adult", "young",
}

_SEX_WORDS = set(FEMALE_WORDS) | set(MALE_WORDS)

_STOP = _SEX_WORDS | {
    "koikatsu", "koikatu", "honey", "select", "hs2", "honeyselect2",
    "with", "and", "the", "a", "an", "her", "his", "from", "into", "who",
    "named", "called", "name",
    "is", "are", "has", "have", "very", "she", "he", "of", "in", "on", "to", "at", "for", "that", "this", "it",
    "or", "but", "like", "some", "more", "me", "my", "i", "want", "need", "please",
    "make", "create", "build", "generate", "give", "new", "character", "card", "wearing", "wears",
} | _PARTS | _SIZES | _SHADES | set(HAIR_STYLE)

# Dropped from the name search only after the compiler accepted them as height.
_HEIGHT_WORDS = {"short", "tall", "average", "height"}
_HEIGHT_PHRASE = _HEIGHT_WORDS | {"very"}

_STOCK_PARENTS = {"female", "male"}
_NAMED = ("filename", "card name", "name tokens", "personality")
_LabelSets = dict[tuple[str, str], list[tuple[str, set[str]]]]


def prompt_tokens(prompt: str) -> list[str]:
    """Words that should hit a card name. Game, sex and descriptions drop out."""
    kept: list[str] = []
    raw = tokens(_DESCRIPTION.sub(" | ", words_of(prompt)))
    for word, following in zip(raw, [*raw[1:], ""]):
        # "honey select 2" must not search for a card named 2, nor "red dress" for one named Red.
        if word.isdigit() or word in _STOP or (word in _COLORS and following in _SOFT):
            continue
        for item in (word, _ALIASES.get(word)):
            if item and item not in kept:
                kept.append(item)
    return kept


def name_text(prompt: str) -> str:
    """Casefolded prompt for whole-name matching, with descriptions blanked."""
    text = " ".join(prompt.casefold().split())
    return _DESCRIPTION.sub(" | ", text)


def _boundary(char: str) -> bool:
    """Same edges as a Unicode word boundary. An empty neighbor is an edge."""
    return not char or not (char.isalnum() or char == "_")


def _whole_phrase(phrase: str, text: str) -> bool:
    """True when phrase is a whole word or phrase in text. Digit-only phrases are not names."""
    if not phrase or phrase.isdigit() or phrase not in text:
        return False
    start = 0
    while True:
        at = text.find(phrase, start)
        if at < 0:
            return False
        before = text[at - 1] if at else ""
        after_at = at + len(phrase)
        after = text[after_at] if after_at < len(text) else ""
        if _boundary(before) and _boundary(after):
            return True
        start = at + 1


def _matched_words(words: list[str], token_set: set[str]) -> list[str]:
    """Exact token, or a longer card token that starts with a word of 5+ letters.

    "school" then finds a card named schoolgirl. Short words stay exact so
    "gal" does not match inside an unrelated name.
    """
    if not words or not token_set:
        return []
    hit: list[str] = []
    for word in words:
        if word in token_set or (
            len(word) >= 5 and any(token.startswith(word) for token in token_set)
        ):
            if word not in hit:
                hit.append(word)
    return hit


def _named_hit(reasons: list[str]) -> bool:
    return any(reason.startswith(_NAMED) for reason in reasons)


def _is_height_phrase(phrase: str) -> bool:
    """True when every word is a height phrase. "short hair" is not."""
    parts = [part for part in phrase.split() if part]
    return bool(parts) and all(part in _HEIGHT_PHRASE for part in parts)


def _is_sex_phrase(phrase: str) -> bool:
    """True when every word is a sex word ("girl", "boy"). Those set the sex
    byte; a card called Girl is a name hit only through `named "Girl"`."""
    parts = [part for part in phrase.split() if part]
    return bool(parts) and all(part in _SEX_WORDS for part in parts)


def _parent_name(path: str) -> str:
    normalized = path.replace("/", "\\")
    if "\\" not in normalized:
        return ""
    parent = normalized.rsplit("\\", 1)[0]
    return parent.rsplit("\\", 1)[-1].casefold()


def _is_old_copy(path: str) -> bool:
    return "\\old\\" in path.replace("/", "\\").casefold()


def _prepare_labels(labels: dict[str, Any] | None) -> _LabelSets:
    """Tokenize personality labels once per search, not once per card."""
    prepared: _LabelSets = {}
    if not isinstance(labels, dict):
        return prepared
    for game, mapping in labels.items():
        if not isinstance(mapping, dict):
            continue
        for personality, raw in mapping.items():
            items = raw if isinstance(raw, list) else [raw]
            bucket: list[tuple[str, set[str]]] = []
            for label in items:
                if not label:
                    continue
                text = str(label)
                bucket.append((text, set(tokens(text))))
            if bucket:
                prepared[(str(game), str(personality))] = bucket
    return prepared


def _color_bonus(spec_color: Any, card_color: Any, weight: float) -> float:
    if not isinstance(spec_color, list) or not isinstance(card_color, list):
        return 0.0
    if len(spec_color) < 3 or len(card_color) < 3:
        return 0.0
    distance = sum(abs(float(spec_color[i]) - float(card_color[i])) for i in range(3))
    return max(0.0, weight - distance * (weight * 0.7))


def _hit(card: dict[str, Any], score: float, reasons: list[str]) -> dict[str, Any]:
    return {
        "path": card.get("path"),
        "score": round(score, 2),
        "reasons": reasons,
        "fullname": card.get("fullname") or "",
        "sex": card.get("sex"),
        "personality": card.get("personality"),
        "game": card.get("game"),
        "mtime": int(card.get("mtime") or 0),
    }


def score_card(
    card: dict[str, Any],
    words: list[str],
    prompt_cf: str,
    spec: dict[str, Any],
    label_sets: _LabelSets,
) -> tuple[float, list[str]]:
    """Score one cached card. Higher is closer to the prompt."""
    reasons: list[str] = []
    identity = 0.0
    height_set = (spec.get("body_sliders") or {}).get("Height") is not None
    named = str(((spec.get("name") or {}).get("fullname")) or "").casefold()
    stem = str(card.get("stem") or "")
    stem_is_height = height_set and _is_height_phrase(stem) and stem != named
    stem_is_sex = _is_sex_phrase(stem) and stem != named
    if stem and not stem_is_height and not stem_is_sex and _whole_phrase(stem, prompt_cf):
        identity += 120
        reasons.append("filename")
    else:
        hit = _matched_words(words, set(card.get("file_tokens") or []))
        if hit:
            identity += 40 * len(hit)
            reasons.append("filename tokens " + " ".join(hit))
    full = str(card.get("fullname") or "").casefold()
    full_is_sex = _is_sex_phrase(full) and full != named
    if full and not (height_set and _is_height_phrase(full) and full != named) and not full_is_sex and _whole_phrase(full, prompt_cf):
        identity += 90 + 60 * max(0, len(full.split()) - 1)
        reasons.append("card name")
    else:
        hit = _matched_words(words, set(card.get("name_tokens") or []))
        if hit:
            identity += 35 * len(hit)
            reasons.append("name tokens " + " ".join(hit))
    if words:
        for label, label_tokens in label_sets.get((str(card.get("game")), str(card.get("personality"))), ()):
            if _matched_words(words, label_tokens):
                identity += 20
                reasons.append("personality " + label)
                break
    # A name that is not in the library must not fall through to a color neighbor.
    if identity <= 0 and any(word not in _SOFT for word in words):
        return 0.0, []
    score = identity
    hair_bonus = _color_bonus(spec.get("hair_color"), card.get("hair"), 18)
    eye_bonus = _color_bonus(spec.get("eye_color"), card.get("eye"), 12)
    skin_bonus = _color_bonus(spec.get("skin_color"), card.get("skin"), 12)
    if hair_bonus:
        score += hair_bonus
        reasons.append("hair color")
    if eye_bonus:
        score += eye_bonus
        reasons.append("eye color")
    if skin_bonus:
        score += skin_bonus
        reasons.append("skin color")
    for slider, key in (("Height", "height"), ("BustSize", "bust")):
        wanted = (spec.get("body_sliders") or {}).get(slider)
        if wanted is not None and card.get(key) is not None:
            bonus = max(0.0, 10 - abs(float(wanted) - float(card[key])) * 10)
            if bonus:
                score += bonus
                reasons.append(key)
    path = str(card.get("path") or "")
    # Stock matters only when the prompt named nobody. Otherwise every vanilla
    # file would outrank a community card that actually matched the name.
    if identity <= 0 and _parent_name(path) in _STOCK_PARENTS:
        score += 6
        reasons.append("stock card")
    if _is_old_copy(path):
        score -= 25
        reasons.append("older copy")
    return score, reasons


def rank(
    prompt: str,
    cards: list[dict[str, Any]],
    labels: dict[str, Any] | None = None,
    game: str | None = None,
    limit: int = 8,
) -> dict[str, Any]:
    """Return the closest cards. confident is true only for a name or type hit."""
    spec = compile_prompt(prompt, game)
    label_sets = _prepare_labels(labels)
    given, described = split_name(prompt)
    words = prompt_tokens(described)
    # named "Short" asks for that card even though short is a description elsewhere.
    if (spec.get("body_sliders") or {}).get("Height") is not None:
        words = [word for word in words if word not in _HEIGHT_WORDS]
    words += [word for word in tokens(given) if word not in words]
    prompt_cf = name_text(described) + " | " + given.casefold()
    pool = [card for card in cards if card.get("game") == spec["game"]]
    if spec.get("sex") is not None:
        pool = [card for card in pool if card.get("sex") == spec["sex"]]
    scored: list[dict[str, Any]] = []
    for card in pool:
        value, reasons = score_card(card, words, prompt_cf, spec, label_sets)
        if value <= 0:
            continue
        scored.append(_hit(card, value, reasons))
    # "koikatsu male" names nobody. Hand back a few cards of that sex.
    # "koikatsu male xyzzy" named someone who is not installed: return nothing.
    if not scored and all(word in _SOFT for word in words) and spec.get("sex") is not None:
        ordered = sorted(pool, key=lambda card: (-int(card.get("mtime") or 0), str(card.get("path"))))
        for card in ordered[: max(1, limit)]:
            scored.append(_hit(card, 0.0, ["sex filter only"]))
    scored.sort(key=lambda item: (-float(item["score"]), -int(item.get("mtime") or 0), str(item["path"])))
    cap = max(1, limit)
    hits = scored[:cap]
    confident = bool(hits) and _named_hit(hits[0]["reasons"])
    top = " ".join(hits[0]["reasons"]).casefold() + " " + hits[0]["fullname"].casefold() + " " + str(hits[0]["path"]).casefold() if hits else ""
    unmatched = [word for word in words if word not in top and _ALIASES.get(word, word) not in top]
    return {
        "game": spec["game"],
        "sex": spec.get("sex"),
        "query": words,
        "unmatched_words": unmatched,
        "searched": len(pool),
        "confident": confident,
        "hits": hits,
        "spec": spec,
    }


def no_match(prompt: str, ranked: dict[str, Any]) -> ForgeError:
    """The error for an empty result: which words blocked it, and the prompt without them."""
    blocking = [word for word in ranked["unmatched_words"] if word not in _SOFT]
    message = f"no library card matched; searched {ranked['searched']} {ranked['game']} cards"
    if not blocking:
        return ForgeError("no_match", message, "loosen the prompt, or index more cards", f"{CMD} index", code=2)
    rest = " ".join(re.sub(r"(?<!\w)(?:" + "|".join(map(re.escape, blocking)) + r")(?!\w)", " ", prompt, flags=re.IGNORECASE).split())
    return ForgeError(
        "no_match", f"{message}; none is named {', '.join(blocking)}",
        "a word the forge does not know is read as a character name; drop it to choose a base by sex, color, height and bust",
        f'{CMD} match "{rest}" --game {ranked["game"]}'.replace("  ", " "), code=2,
    )
