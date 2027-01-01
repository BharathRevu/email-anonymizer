"""Test pseudonym generation and consistency."""

from app.pseudonymizer import pseudonymize_entities
from app.schemas import Entity


def _entity(entity_type: str, text: str, start: int, end: int) -> Entity:
    return Entity(
        entity_type=entity_type,
        replacement="",
        start=start,
        end=end,
        confidence=0.9,
        original_value=text[start:end],
    )


def test_same_name_twice_gets_same_person_placeholder() -> None:
    text = "John met John today."
    entities = [
        _entity("PERSON", text, 0, 4),
        _entity("PERSON", text, 9, 13),
    ]

    result, pseudonyms = pseudonymize_entities(text, entities)

    assert result == "PERSON_1 met PERSON_1 today."
    assert {entity.replacement for entity in pseudonyms} == {"PERSON_1"}


def test_numbering_starts_at_one_per_type() -> None:
    text = "John works at Ordina and studied at Harvard."
    entities = [
        _entity("PERSON", text, 0, 4),
        _entity("ORG", text, 14, 20),
        _entity("UNIVERSITY", text, 36, 43),
    ]

    result, pseudonyms = pseudonymize_entities(text, entities)

    assert result == "PERSON_1 works at ORG_1 and studied at UNIVERSITY_1."
    assert {entity.replacement for entity in pseudonyms} == {
        "PERSON_1",
        "ORG_1",
        "UNIVERSITY_1",
    }


def test_positions_remain_correct_after_end_to_start_replacement() -> None:
    text = "John lives in Mechelen."
    entities = [
        _entity("PERSON", text, 0, 4),
        _entity("LOCATION", text, 14, 22),
    ]

    result, pseudonyms = pseudonymize_entities(text, entities)

    assert result == "PERSON_1 lives in LOCATION_1."
    assert pseudonyms[0].start == 0
    assert pseudonyms[0].end == 4
    assert pseudonyms[1].start == 14
    assert pseudonyms[1].end == 22
