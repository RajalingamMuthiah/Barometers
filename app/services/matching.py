import re

from rapidfuzz import fuzz, process


NUMBER_WORDS = {
    "zero": 0,
    "one": 1,
    "ek": 1,
    "two": 2,
    "do": 2,
    "three": 3,
    "teen": 3,
    "four": 4,
    "chaar": 4,
    "char": 4,
    "five": 5,
    "paanch": 5,
    "panch": 5,
    "six": 6,
    "cheh": 6,
    "chhe": 6,
    "seven": 7,
    "saat": 7,
    "eight": 8,
    "aath": 8,
    "nine": 9,
    "nau": 9,
    "ten": 10,
    "das": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
    "half": 0.5,
    "couple": 2,
    "dozen": 12,
}

UNIT_ALIASES = {
    "kg": "kg",
    "kgs": "kg",
    "kilo": "kilo",
    "kilos": "kilo",
    "gram": "gram",
    "grams": "gram",
    "gm": "gram",
    "gms": "gram",
    "g": "gram",
    "liter": "liter",
    "liters": "liter",
    "litre": "litre",
    "litres": "litre",
    "ltr": "liter",
    "ltrs": "liter",
    "piece": "piece",
    "pieces": "piece",
    "pc": "pc",
    "pcs": "pc",
    "bottle": "bottle",
    "bottles": "bottle",
    "btl": "btl",
    "btlrs": "btl",
    "case": "case",
    "cases": "case",
    "cs": "cs",
    "box": "box",
    "boxes": "box",
    "packet": "packet",
    "packets": "packet",
    "pkt": "pkt",
    "pkts": "pkt",
}

FILLER_WORDS = {
    "a",
    "an",
    "and",
    "bag",
    "hold",
    "holding",
    "like",
    "need",
    "of",
    "please",
    "pls",
    "the",
    "uh",
    "um",
    "want",
}

MATCH_SCORE_CUTOFF = 70.0


def score_text_match(left: str, right: str) -> float:
    return float(fuzz.WRatio(left, right))


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9./]+", " ", text.lower())).strip()


def tokenize(text: str) -> list[str]:
    normalized = normalize_text(text)
    return normalized.split() if normalized else []


def coerce_quantity(value: float | int | None) -> float | int | None:
    if value is None:
        return None
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def parse_numeric_token(token: str) -> float | int | None:
    if re.fullmatch(r"\d+", token):
        return int(token)
    if re.fullmatch(r"\d+\.\d+", token):
        return float(token)
    if re.fullmatch(r"\d+/\d+", token):
        numerator, denominator = token.split("/", 1)
        if denominator != "0":
            return float(numerator) / float(denominator)
    return None


def parse_quantity(tokens: list[str]) -> tuple[float | int | None, set[int]]:
    for index in range(len(tokens)):
        token = tokens[index]
        numeric_value = parse_numeric_token(token)
        if numeric_value is not None:
            if index + 1 < len(tokens) and tokens[index + 1] == "dozen":
                return coerce_quantity(float(numeric_value) * 12), {index, index + 1}
            return coerce_quantity(numeric_value), {index}

        if token == "a" and index + 1 < len(tokens) and tokens[index + 1] == "couple":
            return 2, {index, index + 1}

        if token == "a" and index + 1 < len(tokens) and tokens[index + 1] == "dozen":
            return 12, {index, index + 1}

        if token == "half" and index + 1 < len(tokens) and tokens[index + 1] == "dozen":
            return 6, {index, index + 1}

        if token in NUMBER_WORDS:
            base_value = NUMBER_WORDS[token]
            if index + 1 < len(tokens) and tokens[index + 1] == "dozen":
                return coerce_quantity(float(base_value) * 12), {index, index + 1}

            if (
                isinstance(base_value, int)
                and base_value >= 20
                and index + 1 < len(tokens)
                and tokens[index + 1] in NUMBER_WORDS
                and isinstance(NUMBER_WORDS[tokens[index + 1]], int)
                and NUMBER_WORDS[tokens[index + 1]] < 10
            ):
                return base_value + NUMBER_WORDS[tokens[index + 1]], {index, index + 1}

            return coerce_quantity(base_value), {index}

    return None, set()


def parse_unit(tokens: list[str]) -> tuple[str | None, set[int]]:
    for index, token in enumerate(tokens):
        if token in UNIT_ALIASES:
            return UNIT_ALIASES[token], {index}
    return None, set()


def build_item_phrase(tokens: list[str], consumed_indexes: set[int]) -> str:
    remaining_tokens = [
        token
        for index, token in enumerate(tokens)
        if index not in consumed_indexes and token not in FILLER_WORDS
    ]
    return " ".join(remaining_tokens).strip()


def match_item(food_text: str, outlet_items: list[dict]) -> tuple[str | None, float]:
    if not food_text or not outlet_items:
        return None, 0.0

    candidates: list[str] = []
    candidate_items: list[dict] = []
    for item in outlet_items:
        item_name = str(item.get("name", "")).strip()
        if item_name:
            candidates.append(item_name)
            candidate_items.append(item)

        for alias in item.get("aliases", []) or []:
            alias_name = str(alias).strip()
            if alias_name:
                candidates.append(alias_name)
                candidate_items.append(item)

    if not candidates:
        return None, 0.0

    match = process.extractOne(
        food_text,
        candidates,
        scorer=fuzz.WRatio,
        processor=normalize_text,
    )
    if match is None:
        return None, 0.0

    matched_text, score, match_index = match
    _ = matched_text
    confidence = float(score)
    if confidence < MATCH_SCORE_CUTOFF:
        return None, confidence

    matched_item = candidate_items[match_index]
    return str(matched_item.get("_id")), confidence


def parse_voice_line(text: str, outlet_items: list[dict]) -> dict:
    tokens = tokenize(text)
    quantity, quantity_indexes = parse_quantity(tokens)
    unit, unit_indexes = parse_unit(tokens)
    item_phrase = build_item_phrase(tokens, quantity_indexes | unit_indexes)
    matched_item_id, confidence = match_item(item_phrase, outlet_items)

    flagged = (
        confidence < MATCH_SCORE_CUTOFF
        or quantity is None
        or matched_item_id is None
    )

    return {
        "quantity": quantity,
        "unit": unit,
        "matched_item_id": matched_item_id,
        "confidence": confidence,
        "flagged": flagged,
    }