"""Configure application settings, thresholds, priorities, and version."""


ENTITY_LABELS: tuple[str, ...] = (
    "PERSON",
    "ORG",
    "JOB",
    "EMAIL_ADDRESS",
    "LOCATION",
    "AMOUNT",
    "DATE_TIME",
    "UNIVERSITY",
    "PHONE_NUMBER",
    "URL",
    "IBAN",
    "SSN",
)

PLACEHOLDER_PREFIXES: dict[str, str] = {
    "PERSON": "PERSON",
    "ORG": "ORG",
    "JOB": "JOB",
    "EMAIL_ADDRESS": "EMAIL",
    "LOCATION": "LOCATION",
    "AMOUNT": "AMOUNT",
    "DATE_TIME": "DATE_TIME",
    "UNIVERSITY": "UNIVERSITY",
    "PHONE_NUMBER": "PHONE_NUMBER",
    "URL": "URL",
    "IBAN": "IBAN",
    "SSN": "SSN",
}

TYPE_PRIORITY: tuple[str, ...] = (
    "EMAIL_ADDRESS",
    "URL",
    "IBAN",
    "SSN",
    "PHONE_NUMBER",
    "DATE_TIME",
    "AMOUNT",
    "UNIVERSITY",
    "ORG",
    "JOB",
    "LOCATION",
    "PERSON",
)

DEFAULT_SCORE_THRESHOLDS: dict[str, float] = {
    "PERSON": 0.5,
    "ORG": 0.5,
    "JOB": 0.5,
    "EMAIL_ADDRESS": 0.5,
    "LOCATION": 0.5,
    "AMOUNT": 0.5,
    "DATE_TIME": 0.5,
    "UNIVERSITY": 0.5,
    "PHONE_NUMBER": 0.5,
    "URL": 0.5,
    "IBAN": 0.5,
    "SSN": 0.5,
}

ORG_ALLOWLIST: frozenset[str] = frozenset({
    "Aurelius",
    "Aurelius Support Services",
    "Aurelius Support Services NV",
})

COUNTRY_NAMES: tuple[str, ...] = (
    "Belgium",
    "Belgique",
    "België",
    "Netherlands",
    "France",
    "Germany",
    "Luxembourg",
    "United Kingdom",
)

CONFIG_VERSION: str = "1.0.4"
NER_SCORE: float = 0.6
