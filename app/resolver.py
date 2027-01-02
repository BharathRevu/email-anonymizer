"""Resolve overlapping and conflicting entity detections."""

from typing import Protocol, TypeVar

from app.config import ALLOWLIST, TYPE_PRIORITY
from app.detectors.base import Detection
from app.schemas import Entity


class _SpannedDetection(Protocol):
    start: int
    end: int


_DetectionT = TypeVar("_DetectionT", bound=_SpannedDetection)
_PRIORITY = {
    entity_type: index
    for index, entity_type in enumerate(TYPE_PRIORITY)
}
_PRIORITY["EMAIL_ADDRESS"] = _PRIORITY["EMAIL"]
_NORMALIZED_ALLOWLIST = frozenset(
    " ".join(entry.lower().split()) for entry in ALLOWLIST
)


def apply_allowlist(
    text: str, detections: list[_DetectionT]
) -> list[_DetectionT]:
    """Remove detections whose source span exactly matches a normalized allowlist entry."""
    return [
        detection
        for detection in detections
        if " ".join(text[detection.start : detection.end].lower().split())
        not in _NORMALIZED_ALLOWLIST
    ]


def resolve(detections: list[Detection]) -> list[Detection]:
    """Prefer longer spans, then type priority, higher score, alphabetical
    label, and earlier start. Break remaining ties by end and recognizer name;
    keep non-overlapping spans (touching is allowed) and return start-sorted.
    """
    ordered = sorted(
        detections,
        key=lambda detection: (
            -(detection.end - detection.start),
            _PRIORITY.get(detection.label, len(TYPE_PRIORITY)),
            -detection.score,
            detection.label,
            detection.start,
            detection.end,
            detection.recognizer_name,
        ),
    )
    selected: list[Detection] = []
    for detection in ordered:
        if not any(
            detection.start < kept.end and kept.start < detection.end
            for kept in selected
        ):
            selected.append(detection)

    return sorted(
        selected,
        key=lambda detection: (
            detection.start,
            detection.end,
            detection.label,
            detection.recognizer_name,
        ),
    )


def resolve_entities(entities: list[Entity]) -> list[Entity]:
    """Keep non-overlapping entities in deterministic preference order."""
    ordered = sorted(
        entities,
        key=lambda entity: (
            -(entity.end - entity.start),
            _PRIORITY.get(entity.entity_type, len(_PRIORITY)),
            -entity.confidence,
            entity.entity_type,
            entity.start,
            entity.end,
            entity.original_value or "",
            entity.replacement,
        ),
    )
    remaining: list[Entity] = []
    for entity in ordered:
        if not any(
            entity.start < accepted.end and accepted.start < entity.end
            for accepted in remaining
        ):
            remaining.append(entity)

    return sorted(remaining, key=lambda entity: (entity.start, entity.end, entity.entity_type))
