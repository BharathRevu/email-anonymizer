"""Test gazetteer-based entity detection."""

import pytest

from app.detectors.gazetteer import detect_gazetteer_entities


@pytest.mark.parametrize(
    ("text", "entity_type", "start", "end"),
    [
        ("I work as a Data Scientist.", "JOB", 12, 26),
        ("The Nurse is on duty.", "JOB", 4, 9),
        ("I studied at Harvard University.", "UNIVERSITY", 13, 31),
        ("Visit KU Leuven this week.", "UNIVERSITY", 6, 15),
    ],
)
def test_detects_gazetteer_entity_at_exact_span(
    text: str, entity_type: str, start: int, end: int
) -> None:
    """Detect jobs and universities with their original-text offsets."""
    entities = detect_gazetteer_entities(text)

    assert any(
        entity.entity_type == entity_type
        and entity.start == start
        and entity.end == end
        for entity in entities
    )
