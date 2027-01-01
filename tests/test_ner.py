"""Test named-entity recognition."""

import pytest

from app.detectors.ner import detect_ner_entities


@pytest.mark.parametrize(
    ("text", "entity_type", "start", "end"),
    [
        ("Hello, I am John Doe.", "PERSON", 12, 20),
        ("Please contact John Doe.", "PERSON", 15, 23),
        ("I work at Ordina.", "ORG", 10, 16),
        ("The invoice is from Acme Inc.", "ORG", 20, 28),
        ("I live in Mechelen.", "LOCATION", 10, 18),
        ("Visit KU Leuven today.", "LOCATION", 6, 15),
    ],
)
def test_detects_ner_entity_at_exact_span(
    text: str, entity_type: str, start: int, end: int
) -> None:
    """Detect people, organizations, and locations with exact offsets."""
    entities = detect_ner_entities(text)

    assert any(
        entity.entity_type == entity_type
        and entity.start == start
        and entity.end == end
        for entity in entities
    )
