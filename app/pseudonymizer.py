"""Generate consistent pseudonymous replacements for detected entities."""

import unicodedata

from app.config import PLACEHOLDER_PREFIXES
from app.detectors.base import Detection
from app.schemas import Entity


def _normalize(value: str) -> str:
    """Lowercase, collapse whitespace, and trim boundary punctuation."""
    normalized = " ".join(value.lower().split())
    start, end = 0, len(normalized)
    while start < end and _is_boundary_character(normalized[start]):
        start += 1
    while end > start and _is_boundary_character(normalized[end - 1]):
        end -= 1
    return normalized[start:end]


def _is_boundary_character(character: str) -> bool:
    """Return whether a character is whitespace or Unicode punctuation."""
    return character.isspace() or unicodedata.category(character).startswith("P")


class Pseudonymizer:
    """Keep placeholder mappings and counters for one request."""

    def __init__(self) -> None:
        """Initialize request-local placeholder state."""
        self._mappings: dict[tuple[str, str], str] = {}
        self._counters: dict[str, int] = {}

    def pseudonymize(
        self,
        text: str,
        detections: list[Detection | Entity],
    ) -> tuple[str, list[Entity]]:
        """Replace sorted spans and return entity records at original positions."""
        ordered = sorted(
            detections,
            key=lambda item: (item.start, item.end, item.entity_type),
        )
        entities: list[Entity] = []
        for detection in ordered:
            label = detection.entity_type
            prefix = _placeholder_prefix(label)
            normalized = _normalize(text[detection.start : detection.end])
            key = (prefix, normalized)
            if key not in self._mappings:
                self._counters[prefix] = self._counters.get(prefix, 0) + 1
                self._mappings[key] = f"{prefix}_{self._counters[prefix]}"
            confidence = (
                detection.score
                if isinstance(detection, Detection)
                else detection.confidence
            )
            entities.append(
                Entity(
                    entity_type=label,
                    original_value=text[detection.start : detection.end],
                    replacement=self._mappings[key],
                    start=detection.start,
                    end=detection.end,
                    confidence=confidence,
                )
            )

        anonymized = text
        for entity in reversed(entities):
            anonymized = (
                anonymized[: entity.start]
                + entity.replacement
                + anonymized[entity.end :]
            )
        return anonymized, entities


def _placeholder_prefix(label: str) -> str:
    """Return the configured placeholder prefix or report an unknown label."""
    try:
        return PLACEHOLDER_PREFIXES[label]
    except KeyError as error:
        raise ValueError(f"No placeholder prefix configured for {label!r}") from error


def pseudonymize_entities(
    text: str, entities: list[Entity]
) -> tuple[str, list[Entity]]:
    """Apply one numbered placeholder per normalized value and entity type."""
    return Pseudonymizer().pseudonymize(text, entities)


def pseudonymize(text: str, entities: list[Entity]) -> tuple[str, list[Entity]]:
    """Backward-compatible shorthand for pseudonymize_entities."""
    return pseudonymize_entities(text, entities)


def replace_entities(text: str, entities: list[Entity]) -> tuple[str, list[Entity]]:
    """Apply pseudonyms to text while preserving the entity metadata."""
    return pseudonymize_entities(text, entities)
