"""Coordinate the email anonymization processing steps."""

from datetime import datetime
from uuid import uuid4

from app.config import CONFIG_VERSION
from app.detectors.base import Detection
from app.detectors.registry import detect
from app.normalize import normalize_for_detection
from app.pseudonymizer import Pseudonymizer
from app.resolver import apply_allowlist, resolve
from app.schemas import AnonymizeRequest, AnonymizeResponse, Entity


def _anonymize_text(
    text: str, pseudonymizer: Pseudonymizer
) -> tuple[str, list[Entity]]:
    """Detect, resolve, allowlist, and pseudonymize one text field."""
    if not text.strip():
        return text, []

    detections: list[Detection] = detect(normalize_for_detection(text))
    resolved = resolve(detections)
    allowed = apply_allowlist(text, resolved)
    return pseudonymizer.pseudonymize(text, allowed)


def _generalize_timestamp(timestamp: str | None) -> str | None:
    """Round a parseable ISO timestamp down to the hour, preserving its offset."""
    if timestamp is None:
        return None
    try:
        parsed = datetime.fromisoformat(timestamp)
    except ValueError:
        return None
    if "T" not in timestamp and " " not in timestamp:
        return parsed.date().isoformat()
    return parsed.replace(minute=0, second=0, microsecond=0).isoformat(
        timespec="minutes"
    )


def anonymize(request: AnonymizeRequest) -> AnonymizeResponse:
    """Process body and metadata with shared pseudonymization state; generalize time.
    """
    pseudonymizer = Pseudonymizer()
    anonymized_text, entities = _anonymize_text(request.text, pseudonymizer)
    anonymized_subject = (
        _anonymize_text(request.subject, pseudonymizer)[0]
        if request.subject is not None
        else None
    )
    anonymized_sender = (
        _anonymize_text(request.sender, pseudonymizer)[0]
        if request.sender is not None
        else None
    )
    return AnonymizeResponse(
        anonymized_text=anonymized_text,
        entities=entities,
        anonymized_subject=anonymized_subject,
        anonymized_sender=anonymized_sender,
        timestamp=_generalize_timestamp(request.timestamp),
        config_version=CONFIG_VERSION,
        request_id=str(uuid4()),
    )
