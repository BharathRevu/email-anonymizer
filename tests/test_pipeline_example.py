"""Test the Appendix A end-to-end example."""

from app.pipeline import anonymize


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
