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
    "EMAIL": "EMAIL",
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
    "EMAIL",
    "URL",
    "IBAN",
    "SSN",
    "PHONE_NUMBER",
    "DATE_TIME",
    "AMOUNT",
    "UNIVERSITY",
    "JOB",
    "ORG",
    "LOCATION",
    "PERSON",
)

DEFAULT_SCORE_THRESHOLDS: dict[str, float] = {
    "EMAIL": 0.5,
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

ALLOWLIST: frozenset[str] = frozenset({
    "Aurelius Support",
    "Aurelius Support Services",
})

COMPANY_SUFFIXES: tuple[str, ...] = (
    "BV",
    "B.V.",
    "BVBA",
    "NV",
    "N.V.",
    "SA",
    "SRL",
    "SPRL",
    "VZW",
    "ASBL",
    "Ltd",
    "LLC",
    "Inc",
    "GmbH",
    "AG",
)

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

NER_IGNORE_TERMS: frozenset[str] = frozenset({
    "Email", "email", "EMAIL",
    "Phone", "phone", "PHONE",
    "Address", "address", "ADDRESS",
    "Website", "website", "WEBSITE",
    "SSN", "ssn", "Ssn",
    "Invoice", "invoice", "INVOICE",
    "Subject", "subject", "SUBJECT",
    "From", "from", "FROM",
    "To", "to", "TO",
    "Date", "date", "DATE",
    "Tel", "tel", "TEL",
    "Mobile", "mobile", "MOBILE",
    "Adres", "adres", "ADRES",
    "Telefoon", "telefoon", "TELEFOON",
    "Adresse", "adresse", "ADRESSE",
    "Téléphone", "téléphone", "TÉLÉPHONE",
    "Courriel", "courriel", "COURRIEL",
    "Onderwerp", "onderwerp", "ONDERWERP",
    "Objet", "objet", "OBJET",
    "Bonjour", "bonjour", "BONJOUR",
    "Cordialement", "cordialement", "CORDIALEMENT",
    "Geachte", "geachte", "GEACHTE",
    "Met vriendelijke groeten", "met vriendelijke groeten",
    "MET VRIENDELIJKE GROETEN",
    "Rijksregisternummer", "rijksregisternummer", "RIJKSREGISTERNUMMER",
    "Hello", "hello", "HELLO",
    "Regards", "regards", "REGARDS",
    "Timestamp", "timestamp", "TIMESTAMP",
})

SPAN_TRIM_TERMS: frozenset[str] = frozenset({
    "hello",
    "hi",
    "hey",
    "dear",
    "regards",
    "thanks",
    "hallo",
    "beste",
    "geachte",
    "goedendag",
    "bonjour",
    "bonsoir",
    "cher",
    "chère",
    "madame",
    "monsieur",
    "mr",
    "mrs",
    "ms",
    "dr",
    "mevrouw",
    "meneer",
    "de heer",
})

NAME_PARTICLES: frozenset[str] = frozenset({
    "van",
    "von",
    "de",
    "den",
    "der",
    "di",
    "da",
    "du",
    "des",
    "del",
    "della",
    "le",
    "la",
    "ten",
    "ter",
    "el",
    "al",
})

CONFIG_VERSION: str = "1.0.19"
NER_SCORE: float = 0.6
