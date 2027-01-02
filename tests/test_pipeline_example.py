"""Test the Appendix A end-to-end example."""

import app.pipeline as pipeline
from app.pipeline import anonymize
from app.detectors.base import Detection
from app.schemas import AnonymizeRequest
from tests.helpers import entity_comparison_issues


APPENDIX_A_TEXT = """Hello, I'm John Doe, Data Scientist at Ordina.
Email: john.doe@ordina.be, Phone: 015 29 58 58
Address: Blarenberglaan 3b, 2800 Mechelen
Website: https://www.ordina.com/
Studied at Harvard University
Invoice €50.000 on 2022-12-27 08:26:49.21 to BE68 5390 0754 7034
SSN: 82.05.30-025.56"""


def test_anonymize_appendix_a_example() -> None:
    """Anonymize the reference email exactly as specified."""
    expected_text = """Hello, I'm PERSON_1, JOB_1 at ORG_1.
Email: EMAIL_1, Phone: PHONE_NUMBER_1
Address: LOCATION_1
Website: URL_1
Studied at UNIVERSITY_1
Invoice AMOUNT_1 on DATE_TIME_1 to IBAN_1
SSN: SSN_1"""

    response = anonymize(AnonymizeRequest(text=APPENDIX_A_TEXT))
    assert response.anonymized_text == expected_text


def test_appendix_a_entities_do_not_span_line_breaks() -> None:
    response = anonymize(AnonymizeRequest(text=APPENDIX_A_TEXT))

    assert entity_comparison_issues(APPENDIX_A_TEXT, response.entities) == []


def test_allowlisted_org_is_removed_after_resolving_overlaps(monkeypatch) -> None:
    text = "aurelius support services"
    org = Detection(
        entity_type="ORG",
        start=0,
        end=len(text),
        score=0.9,
        recognizer_name="test_org",
    )
    person = Detection(
        entity_type="PERSON",
        start=0,
        end=len("aurelius"),
        score=0.9,
        recognizer_name="test_person",
    )
    monkeypatch.setattr(pipeline, "detect", lambda _: [org, person])

    response = pipeline.anonymize(AnonymizeRequest(text=text))
    assert response.anonymized_text == text
