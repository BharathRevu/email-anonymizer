"""Detect structured entities including emails, URLs, identifiers, amounts, and dates."""

import re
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
class UrlRecognizer(PatternRecognizer):
    """Recognize URLs without including sentence-ending punctuation."""

    def __init__(self) -> None:
        """Initialize the URL pattern."""
        super().__init__(
            supported_entity="URL",
            name="urls",
            patterns=[
                Pattern(
                    name="url",
                    regex=r"(?<![\w@.-])(?:https?://)?(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,}(?![\w-]|\.[A-Za-z0-9])(?:[/?#][^\s<>()[\]]*)?",
                    score=0.98,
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
        """Return URL spans trimmed of terminal punctuation."""
        results: list[RecognizerResult] = []
        for result in super().analyze(
            text, entities, nlp_artifacts, regex_flags
        ):
            end = result.end
            while end > result.start and text[end - 1] in ".,":
                end -= 1
            if end > result.start:
                results.append(
                    RecognizerResult(
                        result.entity_type,
                        result.start,
                        end,
                        result.score,
                    )
                )
        return results


URL_RECOGNIZER = UrlRecognizer()

# Match Belgian national numbers by format; checksums never reject a match.
SSN_PATTERN = r"\b\d{2}\.\d{2}\.\d{2}-\d{3}\.\d{2}\b"
SSN_SCORE = 0.97
SSN_CONTEXT_PATTERN = re.compile(
    r"(?<!\w)(?:Rijksregisternummer|rijksregister|numéro national|"
    r"registre national|national number|SSN|national ID)(?!\w)\s*:?\s*$",
    re.IGNORECASE,
)


class SsnRecognizer(PatternRecognizer):
    """Recognize Belgian national numbers and boost labeled matches."""

    def __init__(self) -> None:
        """Initialize the format pattern and base confidence."""
        super().__init__(
            supported_entity="SSN",
            name="national_numbers",
            patterns=[Pattern("ssn", SSN_PATTERN, SSN_SCORE)],
        )

    def analyze(
        self,
        text: str,
        entities: list[str],
        nlp_artifacts: Any = None,
        regex_flags: int | None = None,
    ) -> list[RecognizerResult]:
        """Return format matches and raise confidence after known context labels."""
        results = super().analyze(text, entities, nlp_artifacts, regex_flags)
        return [
            RecognizerResult(
                result.entity_type,
                result.start,
                result.end,
                min(result.score + 0.03, 1.0)
                if _has_ssn_context(text, result.start)
                else result.score,
            )
            for result in results
        ]


def _has_ssn_context(text: str, start: int) -> bool:
    """Check whether a supported label appears directly before the number."""
    return SSN_CONTEXT_PATTERN.search(text[:start]) is not None


SSN_RECOGNIZER = SsnRecognizer()

# Match grouped or decimal amounts only when a currency symbol or code is present.
CURRENCY_CODES = r"EUR|USD|CHF|GBP"
AMOUNT_SPACE = r"[ \u00a0\u202f]"
AMOUNT_GROUP_SEPARATOR = r"[.,' \u00a0\u202f]"
AMOUNT_NUMBER = (
    rf"(?:\d{{1,3}}(?:{AMOUNT_GROUP_SEPARATOR}\d{{3}})+(?:[.,]\d{{1,2}})?"
    rf"|\d+(?:[.,]\d{{1,2}})?)"
)
AMOUNT_RECOGNIZER = PatternRecognizer(
    supported_entity="AMOUNT",
    name="amounts",
    patterns=[
        Pattern(
            name="amount",
            regex=(
                rf"(?<![\w])(?:€{AMOUNT_SPACE}*{AMOUNT_NUMBER}|"
                rf"(?:{CURRENCY_CODES}){AMOUNT_SPACE}+{AMOUNT_NUMBER}|"
                rf"{AMOUNT_NUMBER}{AMOUNT_SPACE}*"
                rf"(?:€|\b(?:{CURRENCY_CODES})\b|\beuros?\b))(?![\w])"
            ),
            score=0.94,
        )
    ],
)

# Match numeric dates, named January dates, and ISO timestamps with fractional seconds.
MONTH_NAMES = (
    r"January|February|March|April|May|June|July|August|September|October|"
    r"November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec|"
    r"januari|februari|maart|april|mei|juni|juli|augustus|september|"
    r"oktober|november|december|janvier|février|mars|avril|mai|juin|"
    r"juillet|août|septembre|octobre|novembre|décembre"
)
ISO_DATE_TIME = (
    r"\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}"
    r"(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?)?"
)
DATE_TIME_PATTERN = (
    rf"\b(?:{ISO_DATE_TIME}|"
    rf"\d{{1,2}}:\d{{2}}|"
    rf"\d{{1,2}}/\d{{1,2}}/\d{{4}}(?:[ T]\d{{2}}:\d{{2}})?|"
    rf"\d{{1,2}}-\d{{1,2}}-\d{{4}}(?:[ T]\d{{2}}:\d{{2}})?|"
    rf"\d{{1,2}} (?i:{MONTH_NAMES}) \d{{4}}(?:[ T]\d{{2}}:\d{{2}})?|"
    rf"(?i:{MONTH_NAMES}) \d{{1,2}}, \d{{4}}|"
    rf"\d{{4}}/\d{{2}}/\d{{2}})\b"
)
DATE_TIME_RECOGNIZER = PatternRecognizer(
    supported_entity="DATE_TIME",
    name="date_times",
    patterns=[
        Pattern("date_time", DATE_TIME_PATTERN, 0.94)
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
                    regex=r"\b(?-i:[A-Z]{2}\d{2})(?:(?: ?(?-i:[A-Z0-9]{4})){2} ?(?-i:[A-Z0-9]{3,4})|(?: ?(?-i:[A-Z0-9]{4})){3,6} ?(?-i:[A-Z0-9]{1,4})|(?: ?(?-i:[A-Z0-9]{4})){7} ?(?-i:[A-Z0-9]{1,2}))\b(?! ?[A-Z0-9]{4}\b)",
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
