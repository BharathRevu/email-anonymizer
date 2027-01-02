"""Detect postal addresses in email text."""

import re
from typing import Any

from presidio_analyzer import Pattern, PatternRecognizer, RecognizerResult

from app.config import COUNTRY_NAMES
from app.schemas import Entity


LETTER = r"[^\W\d_]"
CAPITALIZED_WORD = rf"[A-ZÀ-ÖØ-Þ]{LETTER}*(?:[-'’]{LETTER}+)*"
WORD_SEPARATOR = r"[ -]"
STREET_SUFFIX = (
    r"straat|laan|lei|weg|plein|steenweg|dreef|baan|singel|avenue|rue|"
    r"boulevard|street|road|square"
)
STREET_CONNECTOR = r"de|la|le|van|der|den|du|des|del|da|di"
STREET_PREFIX = r"Rue|Avenue|Boulevard|Chaussée|Place|Allée|Quai|Impasse"
GENERIC_STREET_NAME = (
    rf"{CAPITALIZED_WORD}(?:{WORD_SEPARATOR}(?:{STREET_CONNECTOR}|"
    rf"{CAPITALIZED_WORD}|(?i:{STREET_SUFFIX})))*"
)
PREFIXED_STREET_NAME = (
    rf"(?:{STREET_PREFIX}){WORD_SEPARATOR}"
    rf"(?:{STREET_CONNECTOR}{WORD_SEPARATOR})?{CAPITALIZED_WORD}"
    rf"(?:{WORD_SEPARATOR}(?:{STREET_CONNECTOR}{WORD_SEPARATOR})?"
    rf"{CAPITALIZED_WORD})*"
)
STREET_NAME = rf"(?:{PREFIXED_STREET_NAME}|{GENERIC_STREET_NAME})"
HOUSE_NUMBER = rf"\d+{LETTER}?(?:/\d+)?"
CITY_CONNECTOR = rf"(?i:{STREET_CONNECTOR})"
CITY_NAME = (
    rf"(?:{CAPITALIZED_WORD}{WORD_SEPARATOR}{CAPITALIZED_WORD}"
    rf"{WORD_SEPARATOR}{CAPITALIZED_WORD}|"
    rf"{CAPITALIZED_WORD}{WORD_SEPARATOR}{CITY_CONNECTOR}"
    rf"{WORD_SEPARATOR}{CAPITALIZED_WORD}|"
    rf"{CAPITALIZED_WORD}{WORD_SEPARATOR}{CAPITALIZED_WORD}|"
    rf"{CAPITALIZED_WORD})"
)
CITY_END = r"(?![ -][A-ZÀ-ÖØ-Þ])"
POSTAL_CODE = r"\d{4}"
COUNTRY_PATTERN = "|".join(re.escape(country) for country in COUNTRY_NAMES)
CURRENCY_WORD = r"euro|eur|dollars?|usd|pounds?|gbp|francs?|chf|yen|jpy"

# A full street address contains the street, house number, Belgian postal code,
# and city, with a country name optionally following the city.
FULL_ADDRESS_PATTERN = (
    rf"(?<!\w){STREET_NAME} {HOUSE_NUMBER},[ ]?{POSTAL_CODE} "
    rf"(?!(?i:{CURRENCY_WORD})(?!\w)){CITY_NAME}{CITY_END}"
    rf"(?:,[ ]?(?i:{COUNTRY_PATTERN}))?(?!\w)"
)

# The shorter pattern catches Belgian postal code and city pairs without a street.
POSTAL_CITY_PATTERN = (
    rf"(?<!\w){POSTAL_CODE} (?!(?i:{CURRENCY_WORD})(?!\w))"
    rf"{CITY_NAME}{CITY_END}(?!\w)"
)
US_ADDRESS_PATTERN = (
    rf"(?<!\w)\d{{1,6}} {CAPITALIZED_WORD}"
    rf"(?:[ -]{CAPITALIZED_WORD})*, \d{{5}} {CAPITALIZED_WORD}"
    rf"(?:[ -]{CAPITALIZED_WORD})*, [A-Z]{{2}}(?!\w)"
)
US_STATE_ADDRESS_PATTERN = (
    rf"(?<!\w)\d{{1,6}} {CAPITALIZED_WORD}"
    rf"(?:[ -]{CAPITALIZED_WORD})*, {CAPITALIZED_WORD}"
    rf"(?:[ -]{CAPITALIZED_WORD})*, [A-Z]{{2}} \d{{5}}(?!\w)"
)


class BelgianAddressRecognizer(PatternRecognizer):
    """Recognize full Belgian addresses and postal-code/city pairs."""

    def __init__(self) -> None:
        """Set up full-address and lower-confidence postal-city patterns."""
        super().__init__(
            supported_entity="LOCATION",
            name="belgian_addresses",
            patterns=[
                Pattern("full_address", FULL_ADDRESS_PATTERN, 0.85),
                Pattern("us_address", US_ADDRESS_PATTERN, 0.85),
                Pattern("us_state_address", US_STATE_ADDRESS_PATTERN, 0.85),
                Pattern("postal_city", POSTAL_CITY_PATTERN, 0.6),
            ],
            global_regex_flags=0,
        )

    def analyze(
        self,
        text: str,
        entities: list[str],
        nlp_artifacts: Any = None,
        regex_flags: int | None = None,
    ) -> list[RecognizerResult]:
        """Return full addresses preferentially over contained postal-city spans."""
        if "LOCATION" not in entities:
            return []
        results = super().analyze(text, entities, nlp_artifacts, regex_flags)
        full_addresses = [result for result in results if result.score == 0.85]
        return [
            result
            for result in results
            if result.score == 0.85
            or not any(
                full.start <= result.start
                and full.end >= result.end
                and (full.start, full.end) != (result.start, result.end)
                for full in full_addresses
            )
        ]


ADDRESS_RECOGNIZER = BelgianAddressRecognizer()


def detect_address_entities(text: str) -> list[Entity]:
    """Adapt Presidio address results to the application's entity model."""
    return [
        Entity(
            entity_type=result.entity_type,
            replacement="",
            start=result.start,
            end=result.end,
            confidence=result.score,
            original_value=text[result.start : result.end],
        )
        for result in ADDRESS_RECOGNIZER.analyze(text, entities=["LOCATION"])
    ]
