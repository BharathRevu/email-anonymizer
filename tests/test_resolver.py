"""Test entity overlap and conflict resolution."""

from itertools import permutations

from app.detectors.base import Detection
from app.resolver import resolve, resolve_entities
from app.schemas import Entity


def _entity(entity_type: str, start: int, end: int, confidence: float = 0.9) -> Entity:
    return Entity(
        entity_type=entity_type,
        replacement="",
        start=start,
        end=end,
        confidence=confidence,
        original_value=None,
    )


def _detection(
    label: str, start: int, end: int, score: float, recognizer_name: str
) -> Detection:
    return Detection(
        entity_type=label,
        start=start,
        end=end,
        score=score,
        recognizer_name=recognizer_name,
    )


def test_resolve_detections_is_pure_and_order_independent() -> None:
    detections = [
        _detection("PERSON", 0, 8, 0.99, "person"),
        _detection("ORG", 0, 10, 0.5, "org-longer"),
        _detection("JOB", 10, 16, 0.6, "job"),
        _detection("ORG", 10, 16, 0.99, "org"),
        _detection("ORG", 20, 26, 0.6, "org-low"),
        _detection("ORG", 20, 26, 0.9, "org-high"),
        _detection("ZZZ", 30, 36, 0.8, "z-label"),
        _detection("AAA", 30, 36, 0.8, "a-label"),
    ]
    original = detections.copy()
    expected = [
        ("ORG", 0, 10, "org-longer"),
        ("JOB", 10, 16, "job"),
        ("ORG", 20, 26, "org-high"),
        ("AAA", 30, 36, "a-label"),
    ]

    for permutation in permutations(detections):
        resolved = resolve(list(permutation))
        actual = [
            (detection.label, detection.start, detection.end, detection.recognizer_name)
            for detection in resolved
        ]
        assert actual == expected

    assert detections == original


def test_longer_span_beats_shorter_contained_span() -> None:
    """A longer span containing a shorter candidate wins."""
    entities = [
        _entity("PERSON", 20, 24),
        _entity("EMAIL_ADDRESS", 18, 24),
    ]

    resolved = resolve_entities(entities)

    assert resolved == [_entity("EMAIL_ADDRESS", 18, 24)]


def test_longer_span_beats_higher_priority_on_partial_overlap() -> None:
    """A longer partial overlap wins before type priority is considered."""
    entities = [
        _entity("EMAIL_ADDRESS", 4, 10, confidence=0.99),
        _entity("PERSON", 0, 8, confidence=0.6),
    ]

    resolved = resolve_entities(entities)

    assert resolved == [_entity("PERSON", 0, 8, confidence=0.6)]


def test_type_priority_decides_equal_span() -> None:
    """Harvard University remains UNIVERSITY instead of ORG."""
    entities = [
        _entity("ORG", 13, 31),
        _entity("UNIVERSITY", 13, 31),
    ]

    resolved = resolve_entities(entities)

    assert len(resolved) == 1
    assert resolved[0].entity_type == "UNIVERSITY"


def test_email_placeholder_label_has_highest_priority() -> None:
    entities = [
        _entity("URL", 0, 10),
        _entity("EMAIL_ADDRESS", 0, 10),
    ]

    resolved = resolve_entities(entities)

    assert len(resolved) == 1
    assert resolved[0].entity_type == "EMAIL_ADDRESS"


def test_job_priority_beats_org_for_equal_span() -> None:
    """Dictionary job titles win when spaCy labels the same text as ORG."""
    entities = [
        _entity("ORG", 0, 18, confidence=0.99),
        _entity("JOB", 0, 18, confidence=0.6),
    ]

    resolved = resolve_entities(entities)

    assert len(resolved) == 1
    assert resolved[0].entity_type == "JOB"


def test_shuffling_input_never_changes_result() -> None:
    """Input order does not affect overlap resolution."""
    entities = [
        _entity("PERSON", 0, 8),
        _entity("ORG", 0, 8),
        _entity("LOCATION", 12, 20),
        _entity("URL", 30, 40),
    ]

    expected = [(entity.entity_type, entity.start, entity.end) for entity in resolve_entities(entities)]
    for permutation in permutations(entities):
        resolved = resolve_entities(list(permutation))
        actual = [(entity.entity_type, entity.start, entity.end) for entity in resolved]
        assert actual == expected
