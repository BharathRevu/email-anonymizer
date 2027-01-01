"""Test Belgian phone number detection."""

import pytest

from app.detectors.phone import detect_phone_numbers


@pytest.mark.parametrize(
    ("text", "start", "end"),
    [
        ("Call +32 475 12 34 56 today.", 5, 21),
        ("Call 015 29 58 58 today.", 5, 17),
    ],
)
def test_detects_belgian_phone_number(text: str, start: int, end: int) -> None:
    detections = detect_phone_numbers(text)

    assert any(
        detection.entity_type == "PHONE_NUMBER"
        and detection.start == start
        and detection.end == end
        for detection in detections
    )


def test_ignores_short_number() -> None:
    assert detect_phone_numbers("Reference code 8831.") == []


@pytest.mark.parametrize(
    "text",
    [
        "Transfer to BE68539007547034 today.",
        "Transfer to BE68 5390 0754 7034 today.",
    ],
)
def test_ignores_digits_inside_iban(text: str) -> None:
    assert detect_phone_numbers(text) == []
