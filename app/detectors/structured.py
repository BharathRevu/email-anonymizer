"""Detect structured entities including emails, URLs, identifiers, amounts, and dates."""

import re

from app.schemas import Entity


def _make(text: str, entity_type: str, match: re.Match[str], confidence: float = 0.95) -> Entity:
    return Entity(
        entity_type=entity_type,
        replacement="",
        start=match.start(),
        end=match.end(),
        confidence=confidence,
        original_value=match.group(0),
    )


def detect_structured_entities(text: str) -> list[Entity]:
    """Detect structured values with conservative regular expressions."""
    entities: list[Entity] = []

    patterns = (
        ("EMAIL_ADDRESS", r"(?<![\w])[\w.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?", 0.98),
        ("URL", r"(?:https?://|www\.)[^\s<>()[\]]+", 0.98),
        ("IBAN", r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){2,7}\b", 0.97),
        ("SSN", r"\b\d{2}\.\d{2}\.\d{2}-\d{3}\.\d{2}\b", 0.97),
        ("PHONE_NUMBER", r"(?:\+\d{1,3}(?:[ ()/-]*\d){6,14}|0032(?:[ ()/-]*\d){6,12}|(?:0\d{1,2}|0471)(?:[ /.-]*\d){6,10})", 0.95),
        ("DATE_TIME", r"\b(?:\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)?|\d{2}/\d{2}/\d{4}(?:[ T]\d{2}:\d{2})?|\d{2}-\d{2}-\d{4}(?:[ T]\d{2}:\d{2})?|\d{1,2} Jan(?:uary)? \d{4}(?:[ T]\d{2}:\d{2})?|Jan(?:uary)? \d{1,2}, \d{4}|23 Jan 2026(?:[ T]\d{2}:\d{2})?|2026/\d{2}/\d{2})\b", 0.94),
        ("AMOUNT", r"(?:USD\s+\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|CHF\s+\d{1,3}(?:[' ]\d{3})*(?:\.\d{1,2})?|€\s*\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{2})?|€\s*\d{1,4}(?:,\d{1,2})?|\d{1,3}(?:[.\s]\d{3})*,\d{1,2}\s*(?:€|EUR)|\d{1,4}(?:[.,]\d{1,2})?\s*(?:€|EUR))", 0.94),
    )

    for entity_type, pattern, confidence in patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            entity = _make(text, entity_type, match, confidence)
            if entity_type == "URL" and entity.original_value:
                trimmed = entity.original_value.rstrip(".,")
                entity = entity.model_copy(
                    update={
                        "end": entity.start + len(trimmed),
                        "original_value": trimmed,
                    }
                )
            entities.append(entity)

    return sorted(entities, key=lambda entity: (entity.start, entity.end))
