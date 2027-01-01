"""Detect people, organizations, and locations using lightweight heuristics."""

import re

from app.schemas import Entity


_ORGANIZATIONS = (
    "Ordina",
    "Acme Inc",
)
_LOCATIONS = (
    "Mechelen",
    "KU Leuven",
    "Brussels",
    "Antwerp",
    "Leuven",
)


def _entity(text: str, entity_type: str, start: int, end: int, confidence: float) -> Entity:
    return Entity(
        entity_type=entity_type,
        replacement="",
        start=start,
        end=end,
        confidence=confidence,
        original_value=text[start:end],
    )


def detect_ner_entities(text: str) -> list[Entity]:
    """Find common named entities when an spaCy model is not configured."""
    entities: list[Entity] = []

    person_patterns = (
        r"\b(?:I am|I'm)\s+([A-Z][a-z]+(?:[ -][A-Z][a-z]+)+)",
        r"\b(?:Mr\.?|Mrs\.?|Ms\.?)\s+([A-Z][a-z]+(?:[ -][A-Z][a-z]+)*)",
        r"\b(?:contact|from|meet)\s+([A-Z][a-z]+(?:[ -][A-Z][a-z]+)+)",
    )
    for pattern in person_patterns:
        for match in re.finditer(pattern, text):
            name = match.group(1)
            start = match.start(1)
            entities.append(_entity(text, "PERSON", start, start + len(name), 0.85))

    for term in _ORGANIZATIONS:
        for match in re.finditer(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text, re.IGNORECASE):
            entities.append(_entity(text, "ORG", match.start(), match.end(), 0.9))

    for term in _LOCATIONS:
        for match in re.finditer(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text, re.IGNORECASE):
            entities.append(_entity(text, "LOCATION", match.start(), match.end(), 0.9))

    return sorted(entities, key=lambda entity: (entity.start, entity.end))
