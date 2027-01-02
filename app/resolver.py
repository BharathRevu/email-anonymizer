"""Resolve overlapping and conflicting entity detections."""

from dataclasses import replace
import re
from typing import Protocol, TypeVar

from app.config import ALLOWLIST, NER_RECOGNIZER_NAME, TYPE_PRIORITY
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
_ALPHABETIC_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)


def refine_statistical_spans(detections: list[Detection]) -> list[Detection]:
    """Remove trusted overlaps from spaCy spans, keeping informative leftovers."""
    trusted = [
        detection
        for detection in detections
        if detection.recognizer_name != NER_RECOGNIZER_NAME
    ]
    statistical = [
        detection
        for detection in detections
        if detection.recognizer_name == NER_RECOGNIZER_NAME
    ]

    refined = trusted.copy()
    for detection in statistical:
        fragments = [(detection.start, detection.end)]
        for trusted_detection in sorted(
            trusted, key=lambda item: (item.start, item.end)
        ):
            remaining: list[tuple[int, int]] = []
            for start, end in fragments:
                if (
                    trusted_detection.start >= end
                    or trusted_detection.end <= start
                ):
                    remaining.append((start, end))
                    continue
                if start < trusted_detection.start:
                    remaining.append((start, trusted_detection.start))
                if trusted_detection.end < end:
                    remaining.append((trusted_detection.end, end))
            fragments = remaining
            if not fragments:
                break

        for start, end in fragments:
            start, end, value = _informative_fragment(detection, start, end)
            if start < end:
                refined.append(
                    replace(
                        detection,
                        start=start,
                        end=end,
                        original_value=value,
                    )
                )

    return sorted(
        refined,
        key=lambda detection: (
            detection.start,
            detection.end,
            detection.label,
            detection.recognizer_name,
            detection.score,
        ),
    )


def _informative_fragment(
    detection: Detection, start: int, end: int
) -> tuple[int, int, str | None]:
    """Trim fragment boundaries and reject uninformative text when available."""
    value = detection.original_value
    if value is None:
        return (start, end, None) if end - start >= 3 else (start, start, None)

    value_offset = start - detection.start
    fragment = value[value_offset : value_offset + end - start]
    left = 0
    right = len(fragment)
    while left < right and not fragment[left].isalnum():
        left += 1
    while right > left and not fragment[right - 1].isalnum():
        right -= 1
    fragment = fragment[left:right]
    start += left
    end = start + len(fragment)
    words = _ALPHABETIC_WORD.findall(fragment)
    if (
        len(fragment) < 3
        or not any(character.isalpha() for character in fragment)
        or (words and all(word.islower() for word in words))
    ):
        return (start, start, None)
    return start, end, fragment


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
