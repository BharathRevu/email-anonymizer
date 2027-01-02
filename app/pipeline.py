"""Coordinate the email anonymization processing steps."""

from uuid import uuid4

from app.config import CONFIG_VERSION
from app.detectors.registry import detect
from app.normalize import normalize_for_detection
from app.pseudonymizer import Pseudonymizer
from app.resolver import apply_allowlist, resolve
from app.schemas import AnonymizeRequest, AnonymizeResponse


def anonymize(request: AnonymizeRequest) -> AnonymizeResponse:
    """Create a pseudonymizer, normalize, detect, resolve, allowlist, replace,
    then return the result with the configuration version and a UUID4 request ID.
    """
    pseudonymizer = Pseudonymizer()
    text = request.text
    if not text.strip():
        return AnonymizeResponse(
            anonymized_text=text,
            entities=[],
            config_version=CONFIG_VERSION,
            request_id=str(uuid4()),
        )

    normalized_text = normalize_for_detection(text)
    detections = detect(normalized_text)
    resolved = resolve(detections)
    allowed = apply_allowlist(text, resolved)
    anonymized_text, entities = pseudonymizer.pseudonymize(text, allowed)
    return AnonymizeResponse(
        anonymized_text=anonymized_text,
        entities=entities,
        config_version=CONFIG_VERSION,
        request_id=str(uuid4()),
    )
