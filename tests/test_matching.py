import pytest

from app.services.matching import parse_voice_line


OUTLET_ITEMS = [
    {"_id": "item-tomato", "name": "tomato", "aliases": ["tamatar"]},
    {"_id": "item-onion", "name": "onion", "aliases": ["pyaz", "pyaaz"]},
    {"_id": "item-corona", "name": "corona", "aliases": ["corona beer"]},
    {"_id": "item-milk", "name": "milk", "aliases": ["doodh"]},
    {"_id": "item-water", "name": "water", "aliases": ["aqua"]},
    {"_id": "item-bread", "name": "bread", "aliases": ["loaf bread"]},
    {"_id": "item-paneer", "name": "paneer", "aliases": ["cottage cheese"]},
    {"_id": "item-sugar", "name": "sugar", "aliases": ["chini"]},
    {"_id": "item-rice", "name": "rice", "aliases": ["chawal"]},
    {"_id": "item-egg", "name": "egg", "aliases": ["eggs"]},
]


@pytest.mark.parametrize(
    ("phrase", "quantity", "unit", "matched_item_id", "flagged"),
    [
        ("um twelve kg tomato please", 12, "kg", "item-tomato", False),
        ("do kilo pyaz", 2, "kilo", "item-onion", False),
        ("two case corona", 2, "case", "item-corona", False),
        ("half liter milk", 0.5, "liter", "item-milk", False),
        ("a couple bottle water", 2, "bottle", "item-water", False),
        ("teen packet bread", 3, "packet", "item-bread", False),
        ("3 pc paneer", 3, "pc", "item-paneer", False),
        ("cheh box sugar", 6, "box", "item-sugar", False),
        ("1/2 kg rice", 0.5, "kg", "item-rice", False),
        ("one dozen eggs", 12, None, "item-egg", False),
        ("gibberish noise holding a bag", None, None, None, True),
    ],
)
def test_parse_voice_line_outputs_expected_shape(
    phrase: str,
    quantity: float | int | None,
    unit: str | None,
    matched_item_id: str | None,
    flagged: bool,
) -> None:
    result = parse_voice_line(phrase, OUTLET_ITEMS)

    assert set(result.keys()) == {
        "quantity",
        "unit",
        "matched_item_id",
        "confidence",
        "flagged",
    }
    assert result["quantity"] == quantity
    assert result["unit"] == unit
    assert result["matched_item_id"] == matched_item_id
    assert result["flagged"] is flagged

    if matched_item_id is None:
        assert result["confidence"] < 70
    else:
        assert result["confidence"] >= 70


def test_missing_quantity_is_flagged_even_when_item_matches() -> None:
    result = parse_voice_line("tomato please", OUTLET_ITEMS)

    assert result["matched_item_id"] == "item-tomato"
    assert result["quantity"] is None
    assert result["flagged"] is True


def test_alias_matching_prefers_alias_entries() -> None:
    result = parse_voice_line("do kilo pyaaz", OUTLET_ITEMS)

    assert result["quantity"] == 2
    assert result["unit"] == "kilo"
    assert result["matched_item_id"] == "item-onion"
    assert result["confidence"] >= 70
    assert result["flagged"] is False