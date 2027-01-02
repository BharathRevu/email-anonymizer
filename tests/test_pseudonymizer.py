"""Test pseudonym generation and consistency."""

from app.detectors.base import Detection
from app.pseudonymizer import Pseudonymizer, pseudonymize_entities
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


def test_marie_and_marie_differing_only_by_case_get_same_placeholder() -> None:
    text = "Marie met marie."
    entities = [
        _entity("PERSON", text, 0, 5),
        _entity("PERSON", text, 10, 15),
    ]

    result, pseudonyms = pseudonymize_entities(text, entities)

    assert result == "PERSON_1 met PERSON_1."
    assert [entity.replacement for entity in pseudonyms] == [
        "PERSON_1",
        "PERSON_1",
    ]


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


def test_replacement_handles_longer_and_shorter_placeholders() -> None:
    text = "Ann met Christopher."
    entities = [
        _entity("PERSON", text, 0, 3),
        _entity("PERSON", text, 8, 19),
    ]

    result, _ = pseudonymize_entities(text, entities)

    assert result == "PERSON_1 met PERSON_2."


def test_outside_spans_and_original_positions_are_preserved() -> None:
    text = "Keep  \r\nJohn\tmet\nMechelen!"
    john_start = text.index("John")
    mechelen_start = text.index("Mechelen")
    entities = [
        _entity("LOCATION", text, mechelen_start, mechelen_start + len("Mechelen")),
        _entity("PERSON", text, john_start, john_start + len("John")),
    ]

    result, pseudonyms = pseudonymize_entities(text, entities)

    assert result == "Keep  \r\nPERSON_1\tmet\nLOCATION_1!"
    assert [
        text[entity.start : entity.end] == entity.original_value
        for entity in pseudonyms
    ] == [True, True]
    assert [(entity.start, entity.end) for entity in pseudonyms] == [
        (john_start, john_start + len("John")),
        (mechelen_start, mechelen_start + len("Mechelen")),
    ]


def test_empty_detection_list_returns_text_unchanged() -> None:
    text = "Keep all text,\r\nincluding line breaks."

    assert pseudonymize_entities(text, []) == (text, [])


def test_normalizes_boundary_punctuation_and_collapsed_whitespace() -> None:
    text = "Hello, (John\n Doe)! Later: john   doe."
    first_start = text.index("(John")
    first_end = text.index(")") + 1
    second_start = text.index("john")
    second_end = second_start + len("john   doe")
    detections = [
        _entity("PERSON", text, first_start, first_end),
        _entity("PERSON", text, second_start, second_end),
    ]

    anonymized, entities = Pseudonymizer().pseudonymize(text, detections)

    assert anonymized == "Hello, PERSON_1! Later: PERSON_1."
    assert [entity.replacement for entity in entities] == ["PERSON_1", "PERSON_1"]
    assert [entity.original_value for entity in entities] == [
        "(John\n Doe)",
        "john   doe",
    ]


def test_state_is_reused_across_body_and_metadata_calls() -> None:
    pseudonymizer = Pseudonymizer()
    body = "John sent the request."
    body_detection = _entity("PERSON", body, 0, 4)
    metadata = "From: John; copied by Jane"
    john_start = metadata.index("John")
    jane_start = metadata.index("Jane")
    metadata_detections = [
        _entity("PERSON", metadata, john_start, john_start + 4),
        _entity("PERSON", metadata, jane_start, jane_start + 4),
    ]

    body_result, _ = pseudonymizer.pseudonymize(body, [body_detection])
    metadata_result, metadata_entities = pseudonymizer.pseudonymize(
        metadata, metadata_detections
    )

    assert body_result == "PERSON_1 sent the request."
    assert metadata_result == "From: PERSON_1; copied by PERSON_2"
    assert [entity.replacement for entity in metadata_entities] == [
        "PERSON_1",
        "PERSON_2",
    ]


def test_detection_uses_configured_email_prefix_and_score() -> None:
    text = "john@example.com"
    detection = Detection(
        entity_type="EMAIL",
        start=0,
        end=len(text),
        score=0.98,
        recognizer_name="email_addresses",
    )

    anonymized, entities = Pseudonymizer().pseudonymize(text, [detection])

    assert anonymized == "EMAIL_1"
    assert entities[0].replacement == "EMAIL_1"
    assert entities[0].confidence == 0.98
    assert entities[0].original_value == text
