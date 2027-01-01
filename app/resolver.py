"""Resolve overlapping and conflicting entity detections."""

from app.schemas import Entity


TYPE_PRIORITY = (
    "EMAIL_ADDRESS",
    "URL",
    "IBAN",
    "SSN",
    "PHONE_NUMBER",
    "DATE_TIME",
    "AMOUNT",
    "UNIVERSITY",
    "ORG",
    "JOB",
    "LOCATION",
    "PERSON",
)
_PRIORITY = {entity_type: index for index, entity_type in enumerate(TYPE_PRIORITY)}


def _winner(left: Entity, right: Entity) -> Entity:
    left_rank = _PRIORITY.get(left.entity_type, len(_PRIORITY))
    right_rank = _PRIORITY.get(right.entity_type, len(_PRIORITY))
    if left_rank != right_rank:
        return left if left_rank < right_rank else right
    if left.confidence != right.confidence:
        return left if left.confidence > right.confidence else right
    if left.entity_type != right.entity_type:
        return left if left.entity_type < right.entity_type else right
    if left.original_value != right.original_value:
        return left if (left.original_value or "") < (right.original_value or "") else right
    return left


def resolve_entities(entities: list[Entity]) -> list[Entity]:
    """Resolve containment, overlap, and tie conflicts deterministically."""
    remaining = list(entities)

    changed = True
    while changed:
        changed = False
        remove: set[int] = set()
        for i, left in enumerate(remaining):
            for j in range(i + 1, len(remaining)):
                right = remaining[j]
                left_contains_right = left.start <= right.start and left.end >= right.end
                right_contains_left = right.start <= left.start and right.end >= left.end
                strict_containment = (
                    left_contains_right and (left.start < right.start or left.end > right.end)
                ) or (
                    right_contains_left and (right.start < left.start or right.end > left.end)
                )

                if strict_containment:
                    if left_contains_right:
                        remove.add(j)
                    else:
                        remove.add(i)
                    changed = True
                    break

                overlaps = left.start < right.end and right.start < left.end
                if overlaps:
                    loser = right if _winner(left, right) is left else left
                    remove.add(remaining.index(loser))
                    changed = True
                    break
            if changed:
                break

        if remove:
            remaining = [
                entity
                for index, entity in enumerate(remaining)
                if index not in remove
            ]

    return sorted(remaining, key=lambda entity: (entity.start, entity.end, entity.entity_type))
