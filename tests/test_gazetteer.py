"""Test gazetteer-based entity detection."""

import pytest

from app.detectors.gazetteer import detect_gazetteer_entities


@pytest.mark.parametrize(
    ("text", "entity_type", "start", "end"),
    [
        ("I work as a Data Scientist.", "JOB", 12, 26),
        ("The Nurse is on duty.", "JOB", 4, 9),
        ("The DATA SCIENTIST joined us.", "JOB", 4, 18),
        ("I spoke to the manager.", "JOB", None, None),
        ("I studied at Harvard University.", "UNIVERSITY", 13, 31),
        ("Visit KU Leuven this week.", "UNIVERSITY", 6, 15),
        ("The UNIVERSITY OF WARSAW welcomed visitors.", "UNIVERSITY", 4, 24),
        ("A university opened nearby.", "UNIVERSITY", None, None),
    ],
)
def test_detects_gazetteer_entity_at_exact_span(
    text: str, entity_type: str, start: int | None, end: int | None
) -> None:
    """Detect jobs and universities with their original-text offsets."""
    entities = detect_gazetteer_entities(text)

    matches = [entity for entity in entities if entity.entity_type == entity_type]
    if start is None:
        assert matches == []
    else:
        assert end is not None
        assert any(entity.start == start and entity.end == end for entity in matches)
