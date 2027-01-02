"""Detect structured entities including emails, URLs, identifiers, amounts, and dates."""

from typing import Any

from presidio_analyzer import Pattern, PatternRecognizer, RecognizerResult

from app.detectors.phone import detect_phone_numbers
from app.schemas import Entity


# Match common local-part punctuation and a dot-separated email domain.
EMAIL_RECOGNIZER = PatternRecognizer(
    supported_entity="EMAIL",
    name="email_addresses",
    patterns=[
        Pattern(
            name="email_address",
            regex=r"(?<![\w])[\w.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?",
            score=0.98,
        )
    ],
)

# Match links with optional schemes and paths, including bare domains but not email domains.
URL_RECOGNIZER = PatternRecognizer(
    supported_entity="URL",
    name="urls",
    patterns=[
        Pattern(
            name="url",
            regex=r"(?<![\w@.-])(?:https?://)?(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,}(?![\w.-])(?:[/?#][^\s<>()[\]]*)?",
            score=0.98,
        )
    ],
)

# Match Belgian national numbers in their dotted-and-dashed format.
SSN_RECOGNIZER = PatternRecognizer(
    supported_entity="SSN",
    name="national_numbers",
    patterns=[
        Pattern(
            name="ssn",
            regex=r"\b\d{2}\.\d{2}\.\d{2}-\d{3}\.\d{2}\b",
            score=0.97,
        )
    ],
)

# Match grouped or decimal amounts only when a currency symbol or code is present.
AMOUNT_RECOGNIZER = PatternRecognizer(
    supported_entity="AMOUNT",
    name="amounts",
    patterns=[
        Pattern(
            name="amount",
            regex=r"(?<![\w])(?:€\s*(?:\d{1,3}(?:[.,' ]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)|(?:EUR|USD|CHF|GBP)\s+(?:\d{1,3}(?:[.,' ]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)|(?:\d{1,3}(?:[.,' ]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)\s*(?:€|\b(?:EUR|USD|CHF|GBP)\b|\beuros?\b))(?![\w])",
            score=0.94,
        )
    ],
)

# Match numeric dates, named January dates, and ISO timestamps with fractional seconds.
DATE_TIME_RECOGNIZER = PatternRecognizer(
    supported_entity="DATE_TIME",
    name="date_times",
    patterns=[
        Pattern(
            name="date_time",
            regex=r"\b(?:\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)?|\d{1,2}/\d{1,2}/\d{4}(?:[ T]\d{2}:\d{2})?|\d{1,2}-\d{1,2}-\d{4}(?:[ T]\d{2}:\d{2})?|\d{1,2} Jan(?:uary)? \d{4}(?:[ T]\d{2}:\d{2})?|Jan(?:uary)? \d{1,2}, \d{4}|\d{4}/\d{2}/\d{2})\b",
            score=0.94,
        )
    ],
)

# Match 15-34 character IBANs in four-character groups; checksum validation stays separate.
def _has_valid_iban_checksum(value: str) -> bool:
    normalized = "".join(value.split()).upper()
    rearranged = normalized[4:] + normalized[:4]
    digits = "".join(
        str(ord(character) - ord("A") + 10) if character.isalpha() else character
        for character in rearranged
    )
    return int(digits) % 97 == 1


class IbanRecognizer(PatternRecognizer):
    """Recognize IBANs and raise their score when the checksum is valid."""

    def __init__(self) -> None:
        """Initialize the IBAN pattern recognizer."""
        super().__init__(
            supported_entity="IBAN",
            name="ibans",
            patterns=[
                Pattern(
                    name="iban",
                    regex=r"\b[A-Z]{2}\d{2}(?:(?: ?[A-Z0-9]{4}){2} ?[A-Z0-9]{3,4}|(?: ?[A-Z0-9]{4}){3,6} ?[A-Z0-9]{1,4}|(?: ?[A-Z0-9]{4}){7} ?[A-Z0-9]{1,2})\b",
                    score=0.97,
                )
            ],
        )

    def analyze(
        self,
        text: str,
        entities: list[str],
        nlp_artifacts: Any = None,
        regex_flags: int | None = None,
    ) -> list[RecognizerResult]:
        """Return all IBAN matches and boost checksum-valid results."""
        results = super().analyze(text, entities, nlp_artifacts, regex_flags)
        return [
            RecognizerResult(
                result.entity_type,
                result.start,
                result.end,
                min(result.score + 0.02, 1.0)
                if _has_valid_iban_checksum(text[result.start : result.end])
                else result.score,
            )
            for result in results
        ]


IBAN_RECOGNIZER = IbanRecognizer()


def detect_structured_entities(text: str) -> list[Entity]:
    """Detect structured values with conservative regular expressions."""
    entities = [
        Entity(
            entity_type="EMAIL_ADDRESS",
            replacement="",
            start=result.start,
            end=result.end,
            confidence=result.score,
            original_value=text[result.start : result.end],
        )
        for result in EMAIL_RECOGNIZER.analyze(text, entities=["EMAIL"])
    ]
    for result in IBAN_RECOGNIZER.analyze(text, entities=["IBAN"]):
        original_value = text[result.start : result.end]
        entities.append(
            Entity(
                entity_type="IBAN",
                replacement="",
                start=result.start,
                end=result.end,
                confidence=result.score,
                original_value=original_value,
            )
        )
    for result in URL_RECOGNIZER.analyze(text, entities=["URL"]):
        original_value = text[result.start : result.end]
        trimmed = original_value.rstrip(".,")
        entities.append(
            Entity(
                entity_type="URL",
                replacement="",
                start=result.start,
                end=result.start + len(trimmed),
                confidence=result.score,
                original_value=trimmed,
            )
        )
    for result in SSN_RECOGNIZER.analyze(text, entities=["SSN"]):
        original_value = text[result.start : result.end]
        entities.append(
            Entity(
                entity_type="SSN",
                replacement="",
                start=result.start,
                end=result.end,
                confidence=result.score,
                original_value=original_value,
            )
        )
    for result in AMOUNT_RECOGNIZER.analyze(text, entities=["AMOUNT"]):
        original_value = text[result.start : result.end]
        entities.append(
            Entity(
                entity_type="AMOUNT",
                replacement="",
                start=result.start,
                end=result.end,
                confidence=result.score,
                original_value=original_value,
            )
        )
    for result in DATE_TIME_RECOGNIZER.analyze(text, entities=["DATE_TIME"]):
        original_value = text[result.start : result.end]
        entities.append(
            Entity(
                entity_type="DATE_TIME",
                replacement="",
                start=result.start,
                end=result.end,
                confidence=result.score,
                original_value=original_value,
            )
        )

    entities.extend(
        Entity(
            entity_type=detection.entity_type,
            replacement="",
            start=detection.start,
            end=detection.end,
            confidence=detection.score,
            original_value=text[detection.start : detection.end],
        )
        for detection in detect_phone_numbers(text)
    )

    return sorted(entities, key=lambda entity: (entity.start, entity.end))
