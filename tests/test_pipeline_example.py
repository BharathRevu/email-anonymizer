"""Test the Appendix A end-to-end example."""

import app.pipeline as pipeline
from app.pipeline import anonymize
from app.schemas import Entity


def test_anonymize_appendix_a_example() -> None:
    """Anonymize the reference email exactly as specified."""
    input_text = """Hello, I'm John Doe, Data Scientist at Ordina.
Email: john.doe@ordina.be, Phone: 015 29 58 58
Address: Blarenberglaan 3b, 2800 Mechelen
Website: https://www.ordina.com/
Studied at Harvard University
Invoice 50.000 euro (written with the euro sign) on 2022-12-27 08:26:49.21 to BE68 5390 0754 7034
SSN: 82.05.30-025.56"""
    expected_text = """Hello, I'm PERSON_1, JOB_1 at ORG_1.
Email: EMAIL_1, Phone: PHONE_NUMBER_1
Address: LOCATION_1
Website: URL_1
Studied at UNIVERSITY_1
Invoice AMOUNT_1 on DATE_TIME_1 to IBAN_1
SSN: SSN_1"""

    assert anonymize(input_text) == expected_text


def test_allowlisted_org_is_removed_after_resolving_overlaps(monkeypatch) -> None:
    text = "aurelius support services"
    org = Entity(
        entity_type="ORG",
        replacement="",
        start=0,
        end=len(text),
        confidence=0.9,
        original_value=text,
    )
    person = Entity(
        entity_type="PERSON",
        replacement="",
        start=0,
        end=len("aurelius"),
        confidence=0.9,
        original_value="aurelius",
    )
    monkeypatch.setattr(pipeline, "detect_structured_entities", lambda _: [])
    monkeypatch.setattr(pipeline, "detect_address_entities", lambda _: [])
    monkeypatch.setattr(pipeline, "detect_gazetteer_entities", lambda _: [])
    monkeypatch.setattr(pipeline, "detect_ner_entities", lambda _: [])
    monkeypatch.setattr(pipeline, "_add_context_entities", lambda _: [org, person])

    assert pipeline.anonymize(text) == text
