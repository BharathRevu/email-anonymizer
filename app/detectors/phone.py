"""Detect phone numbers in email text."""

from phonenumbers import Leniency, PhoneNumberMatcher, is_valid_number

from app.detectors.base import Detection


DEFAULT_REGION = "BE"


def detect_phone_numbers(text: str) -> list[Detection]:
    """Find possible phone numbers, using validity only to raise their score."""
    detections: list[Detection] = []
    for match in PhoneNumberMatcher(
        text,
        DEFAULT_REGION,
        leniency=Leniency.POSSIBLE,
    ):
        detections.append(
            Detection(
                entity_type="PHONE_NUMBER",
                start=match.start,
                end=match.end,
                score=0.98 if is_valid_number(match.number) else 0.75,
            )
        )
    return detections
