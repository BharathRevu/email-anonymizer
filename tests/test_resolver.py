"""Test entity overlap and conflict resolution."""

from itertools import permutations

from app.resolver import resolve_entities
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


def test_longer_span_beats_shorter_contained_span() -> None:
    """A longer span containing a shorter candidate wins."""
    entities = [
        _entity("PERSON", 20, 24),
        _entity("EMAIL_ADDRESS", 18, 24),
    ]

    resolved = resolve_entities(entities)

    assert resolved == [_entity("EMAIL_ADDRESS", 18, 24)]


def test_type_priority_decides_equal_span() -> None:
    """Harvard University remains UNIVERSITY instead of ORG."""
    entities = [
        _entity("ORG", 13, 31),
        _entity("UNIVERSITY", 13, 31),
    ]

    resolved = resolve_entities(entities)

    assert len(resolved) == 1
    assert resolved[0].entity_type == "UNIVERSITY"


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
