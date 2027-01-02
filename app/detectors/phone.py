"""Detect phone numbers in email text."""

import re

from phonenumbers import Leniency, PhoneNumberMatcher, is_valid_number
from presidio_analyzer import EntityRecognizer, RecognizerResult

from app.detectors.base import Detection


DEFAULT_REGION = "BE"
_DATE_LIKE_PHONE_NUMBER = re.compile(
    r"(?:\d{4}[-/]\d{2}[-/]\d{2}|\d{1,2}[-/]\d{1,2}[-/]\d{4})"
)


def detect_phone_numbers(text: str) -> list[Detection]:
    """Find possible phone numbers, using validity only to raise their score."""
    detections: list[Detection] = []
    for match in PhoneNumberMatcher(
        text,
        DEFAULT_REGION,
        leniency=Leniency.POSSIBLE,
    ):
        if _DATE_LIKE_PHONE_NUMBER.fullmatch(match.raw_string.strip()):
            continue
        detections.append(
            Detection(
                entity_type="PHONE_NUMBER",
                start=match.start,
                end=match.end,
                score=0.98 if is_valid_number(match.number) else 0.75,
                recognizer_name="phone_numbers",
            )
        )
    return detections


class PhoneNumberRecognizer(EntityRecognizer):
    """Expose phone-number matches through the Presidio recognizer interface."""

    def __init__(self) -> None:
        """Initialize support for phone-number entities."""
        super().__init__(
            supported_entities=["PHONE_NUMBER"],
            name="phone_numbers",
            supported_language="en",
        )

    def analyze(
        self,
        text: str,
        entities: list[str],
        nlp_artifacts: object | None = None,
    ) -> list[RecognizerResult]:
        """Return phone matches as Presidio recognition results."""
        if "PHONE_NUMBER" not in entities:
            return []
        return [
            RecognizerResult(
                detection.entity_type,
                detection.start,
                detection.end,
                detection.score,
            )
            for detection in detect_phone_numbers(text)
        ]


PHONE_RECOGNIZER = PhoneNumberRecognizer()
