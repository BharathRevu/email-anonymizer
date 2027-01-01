"""Generate consistent pseudonymous replacements for detected entities."""

import re

from app.schemas import Entity


def _normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().lower()


def pseudonymize_entities(
    text: str, entities: list[Entity]
) -> tuple[str, list[Entity]]:
    """Apply one numbered placeholder per normalized value and entity type."""
    counters: dict[str, int] = {}
    mappings: dict[tuple[str, str], str] = {}
    pseudonyms: list[Entity] = []

    for entity in sorted(entities, key=lambda item: (item.start, item.end)):
        original = entity.original_value or text[entity.start : entity.end]
        key = (entity.entity_type, _normalize(original))
        if key not in mappings:
            counters[entity.entity_type] = counters.get(entity.entity_type, 0) + 1
            label = "EMAIL" if entity.entity_type == "EMAIL_ADDRESS" else entity.entity_type
            mappings[key] = f"{label}_{counters[entity.entity_type]}"

        pseudonyms.append(
            entity.model_copy(
                update={
                    "replacement": mappings[key],
                    "original_value": original if entity.original_value is not None else None,
                }
            )
        )

    result = text
    for entity in sorted(pseudonyms, key=lambda item: item.start, reverse=True):
        result = result[: entity.start] + entity.replacement + result[entity.end :]

    return result, pseudonyms


def pseudonymize(text: str, entities: list[Entity]) -> tuple[str, list[Entity]]:
    """Backward-compatible shorthand for pseudonymize_entities."""
    return pseudonymize_entities(text, entities)


def replace_entities(text: str, entities: list[Entity]) -> tuple[str, list[Entity]]:
    """Apply pseudonyms to text while preserving the entity metadata."""
    return pseudonymize_entities(text, entities)
