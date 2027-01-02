"""Test structured entity detection."""

import pytest

from app.detectors.structured import detect_structured_entities


@pytest.mark.parametrize(
    ("text", "entity_type", "start", "end"),
    [
        ("Contact john.doe@ordina.be today.", "EMAIL_ADDRESS", 8, 26),
        ("Email alice@example.com for help.", "EMAIL_ADDRESS", 6, 23),
        ("Send to support+team@aurelius.be now.", "EMAIL_ADDRESS", 8, 32),
        ("Send A.B+tag@MAIL.CO.UK now.", "EMAIL_ADDRESS", 5, 23),
        ("See you @ 5; DM @john.", "EMAIL_ADDRESS", None, None),
        ("Visit https://www.ordina.com/ today.", "URL", 6, 29),
        ("See https://example.org/path?q=1 for details.", "URL", 4, 32),
        ("Browse www.example.net today.", "URL", 7, 22),
        ("Visit contoso-logistics.eu today.", "URL", 6, 26),
        ("Visit https://contoso-logistics.eu today.", "URL", 6, 34),
        ("Go to www.example.com/path?x=1.", "URL", 6, 30),
        ("Email alice@example.com today.", "URL", None, None),
        ("Invoice to BE68 5390 0754 7034.", "IBAN", 11, 30),
        ("Transfer to BE68539007547034 today.", "IBAN", 12, 28),
        ("Use DE89370400440532013000 for payment.", "IBAN", 4, 26),
        ("Transfer FR1420041010050500013M02606 now.", "IBAN", 9, 36),
        ("Order code 12345678901234567890.", "IBAN", None, None),
        ("SSN: 82.05.30-025.56.", "SSN", 5, 20),
        ("National number: 90.01.01-123.45.", "SSN", 17, 32),
        ("ID is 85.12.31-456.78.", "SSN", 6, 21),
        ("National number 90.01.02-123.45.", "SSN", 16, 31),
        ("Call 015 29 58 58 today.", "SSN", None, None),
        ("Call 015 29 58 58 today.", "PHONE_NUMBER", 5, 17),
        ("Call +32 2 555 01 23 today.", "PHONE_NUMBER", 5, 20),
        ("Phone 0470 12 34 56 today.", "PHONE_NUMBER", 6, 19),
        ("Call 0475/12.34.56 now.", "PHONE_NUMBER", 5, 18),
        ("Shipment ID 8831.", "PHONE_NUMBER", None, None),
        ("Transfer to BE68 5390 0754 7034.", "PHONE_NUMBER", None, None),
        ("Sent 2026-01-09T17:02:00+01:00.", "DATE_TIME", 5, 30),
        ("Sent on 9 januari 2026.", "DATE_TIME", 8, 22),
        ("Sent on 9 janvier 2026.", "DATE_TIME", 8, 22),
        ("2026", "DATE_TIME", None, None),
        ("Version 1.2.3", "DATE_TIME", None, None),
        ("Invoice 50.000 euro today.", "AMOUNT", 8, 19),
        ("Invoice €5.249,99 due.", "AMOUNT", 8, 17),
        ("Invoice 5 249,99 € due.", "AMOUNT", 8, 18),
        ("Invoice 5\u00a0249,99\u00a0€ due.", "AMOUNT", 8, 18),
        ("Total 1 200 EUR.", "AMOUNT", 6, 15),
        ("2026", "AMOUNT", None, None),
        ("Version 1.2.3", "AMOUNT", None, None),
        ("Charge €50.000 today.", "AMOUNT", 7, 14),
        ("Paid EUR 50.000 today.", "AMOUNT", 5, 15),
        ("Paid 50.000 EUR today.", "AMOUNT", 5, 15),
        ("Total: €1,234.56 due.", "AMOUNT", 7, 16),
        ("Paid USD 250.00 yesterday.", "AMOUNT", 5, 15),
        ("Charge EUR 1,200.50 now.", "AMOUNT", 7, 19),
        ("Year 2026; quantity 3 boxes.", "AMOUNT", None, None),
        ("Sent 2022-12-27 08:26:49.21.", "DATE_TIME", 5, 27),
        ("Deadline: 17/01/2026.", "DATE_TIME", 10, 20),
        ("Deadline: 2023-01-15.", "DATE_TIME", 10, 20),
        ("Meeting on 15/01/2024 at noon.", "DATE_TIME", 11, 21),
        ("Deadline 17 Jan 2026.", "DATE_TIME", 9, 20),
        ("Version 1.2.3 and ratio 3/4.", "DATE_TIME", None, None),
    ],
)
def test_detects_structured_entity_at_exact_span(
    text: str, entity_type: str, start: int | None, end: int | None
) -> None:
    """Detect each structured value with its original-text offsets."""
    entities = detect_structured_entities(text)

    matches = [entity for entity in entities if entity.entity_type == entity_type]
    if start is None:
        assert matches == []
    else:
        assert end is not None
        assert any(entity.start == start and entity.end == end for entity in matches)


def test_does_not_report_phone_number_in_ordinary_text() -> None:
    """Avoid reporting a phone number when the text contains none."""
    entities = detect_structured_entities("There is nothing sensitive in this sentence.")

    assert all(entity.entity_type != "PHONE_NUMBER" for entity in entities)


@pytest.mark.parametrize(
    "phone_number",
    [
        "0471/22.33.44",
        "0471 22 33 44",
        "+32 471 22 33 44",
        "015 29 58 58",
    ],
)
def test_detects_requested_phone_formats_at_exact_span(phone_number: str) -> None:
    text = f"Call {phone_number} now."
    start = text.index(phone_number)
    end = start + len(phone_number)

    entities = detect_structured_entities(text)

    assert any(
        entity.entity_type == "PHONE_NUMBER"
        and entity.start == start
        and entity.end == end
        for entity in entities
    )


@pytest.mark.parametrize(
    "text",
    [
        "Reference 8831.",
        "Transfer to BE68539007547034.",
        "Transfer to BE68 5390 0754 7034.",
    ],
)
def test_ignores_short_numbers_and_iban_digits(text: str) -> None:
    entities = detect_structured_entities(text)

    assert all(entity.entity_type != "PHONE_NUMBER" for entity in entities)


def test_does_not_report_email_domain_as_url() -> None:
    """Do not treat the domain portion of an email address as a URL."""
    entities = detect_structured_entities("Contact alice@example.com today.")

    assert any(entity.entity_type == "EMAIL_ADDRESS" for entity in entities)
    assert all(entity.entity_type != "URL" for entity in entities)


def test_iban_checksum_increases_score_without_rejecting_invalid_match() -> None:
    """Use checksum validity to increase confidence, not to filter IBAN matches."""
    entities = detect_structured_entities(
        "Valid BE68 5390 0754 7034; invalid BE68 5390 0754 7035."
    )
    valid = next(entity for entity in entities if entity.original_value == "BE68 5390 0754 7034")
    invalid = next(entity for entity in entities if entity.original_value == "BE68 5390 0754 7035")

    assert valid.confidence > invalid.confidence


def test_iban_digits_are_detected_as_iban_not_phone_number() -> None:
    """Keep the numeric part of an unspaced IBAN from matching as a phone."""
    entities = detect_structured_entities("Transfer to BE68539007547034 today.")

    assert any(entity.entity_type == "IBAN" for entity in entities)
    assert all(entity.entity_type != "PHONE_NUMBER" for entity in entities)


@pytest.mark.parametrize(
    "context",
    [
        "Rijksregisternummer",
        "rijksregister",
        "numéro national",
        "registre national",
        "national number",
        "SSN",
        "national ID",
    ],
)
def test_ssn_context_words_raise_confidence(context: str) -> None:
    text = f"{context}: 93.07.14-321.98"

    entities = detect_structured_entities(text)
    ssn = next(entity for entity in entities if entity.entity_type == "SSN")

    assert text[ssn.start : ssn.end] == "93.07.14-321.98"
    assert ssn.confidence > 0.97


def test_detects_ssn_with_invalid_checksum_by_format() -> None:
    text = "93.07.14-321.98"

    entities = detect_structured_entities(text)

    assert any(
        entity.entity_type == "SSN"
        and (entity.start, entity.end) == (0, len(text))
        for entity in entities
    )


def test_detects_supplied_ssn_example() -> None:
    text = "82.05.30-025.56"

    entities = detect_structured_entities(text)

    assert any(
        entity.entity_type == "SSN"
        and (entity.start, entity.end) == (0, len(text))
        for entity in entities
    )
