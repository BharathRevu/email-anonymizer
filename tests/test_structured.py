"""Test structured entity detection."""

import pytest

from app.detectors.structured import detect_structured_entities


@pytest.mark.parametrize(
    ("text", "entity_type", "start", "end"),
    [
        ("Contact john.doe@ordina.be today.", "EMAIL_ADDRESS", 8, 26),
        ("Email alice@example.com for help.", "EMAIL_ADDRESS", 6, 23),
        ("Send to support+team@aurelius.be now.", "EMAIL_ADDRESS", 8, 32),
        ("Visit https://www.ordina.com/ today.", "URL", 6, 29),
        ("See https://example.org/path?q=1 for details.", "URL", 4, 32),
        ("Browse www.example.net today.", "URL", 7, 22),
        ("Invoice to BE68 5390 0754 7034.", "IBAN", 11, 30),
        ("Transfer to BE68539007547034 today.", "IBAN", 12, 28),
        ("Use DE89370400440532013000 for payment.", "IBAN", 4, 26),
        ("SSN: 82.05.30-025.56.", "SSN", 5, 20),
        ("National number: 90.01.01-123.45.", "SSN", 17, 32),
        ("ID is 85.12.31-456.78.", "SSN", 6, 21),
        ("Call 015 29 58 58 today.", "PHONE_NUMBER", 5, 17),
        ("Call +32 2 555 01 23 today.", "PHONE_NUMBER", 5, 20),
        ("Phone 0470 12 34 56 today.", "PHONE_NUMBER", 6, 19),
        ("Invoice 50.000 euro today.", "AMOUNT", 8, 19),
        ("Total: €1,234.56 due.", "AMOUNT", 7, 16),
        ("Paid USD 250.00 yesterday.", "AMOUNT", 5, 15),
        ("Sent 2022-12-27 08:26:49.21.", "DATE_TIME", 5, 27),
        ("Deadline: 2023-01-15.", "DATE_TIME", 10, 20),
        ("Meeting on 15/01/2024 at noon.", "DATE_TIME", 11, 21),
    ],
)
def test_detects_structured_entity_at_exact_span(
    text: str, entity_type: str, start: int, end: int
) -> None:
    """Detect each structured value with its original-text offsets."""
    entities = detect_structured_entities(text)

    assert any(
        entity.entity_type == entity_type
        and entity.start == start
        and entity.end == end
        for entity in entities
    )


def test_does_not_report_phone_number_in_ordinary_text() -> None:
    """Avoid reporting a phone number when the text contains none."""
    entities = detect_structured_entities("There is nothing sensitive in this sentence.")

    assert all(entity.entity_type != "PHONE_NUMBER" for entity in entities)


def test_iban_digits_are_detected_as_iban_not_phone_number() -> None:
    """Keep the numeric part of an unspaced IBAN from matching as a phone."""
    entities = detect_structured_entities("Transfer to BE68539007547034 today.")

    assert any(entity.entity_type == "IBAN" for entity in entities)
    assert all(entity.entity_type != "PHONE_NUMBER" for entity in entities)
