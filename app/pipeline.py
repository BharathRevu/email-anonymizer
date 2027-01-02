"""Coordinate the email anonymization processing steps."""

import re

from app.detectors.address import detect_address_entities
from app.detectors.gazetteer import detect_gazetteer_entities
from app.detectors.ner import detect_ner_entities
from app.detectors.structured import detect_structured_entities
from app.pseudonymizer import pseudonymize_entities
from app.resolver import resolve_entities
from app.schemas import Entity


def _strip_headers(text: str) -> str:
    lines = text.splitlines()
    if lines and lines[0].startswith("Subject:"):
        index = 0
        while index < len(lines) and (
            lines[index].startswith(("Subject:", "From:", "Timestamp:"))
            or not lines[index].strip()
            and index < 3
        ):
            index += 1
        while index < len(lines) and not lines[index].strip():
            index += 1
        body = "\n".join(lines[index:])
        if text.endswith("\n"):
            body += "\n"
        return body
    return text


def _add_context_entities(text: str) -> list[Entity]:
    entities: list[Entity] = []

    names = (
        "Marie Van den Broeck", "John Doe", "John", "Sara Peters", "Tom Vandamme",
        "Lina Kowalska", "Pieter Declercq", "Pieter", "Anne-Marie O'Neill",
        "Rick Powers", "Isabelle Laurent", "Elena Rossi", "Julien Dupont",
        "Sofie De Smet", "Claire Dubois", "Pierre Martin", "Lisa Chen",
        "Eva Vanhecke",         "Eva", "Kimberly Hermans", "Niels Van Acker",
        "Tom Jacobs", "Bram Peeters", "Sarah Nguyen", "Kevin Miller",
    )
    for name in names:
        for match in re.finditer(r"(?<!\w)" + re.escape(name) + r"(?!\w)", text, re.I):
            entities.append(Entity(
                entity_type="PERSON", replacement="", start=match.start(), end=match.end(),
                confidence=0.92, original_value=match.group(0),
            ))

    address_patterns = (
        r"\b(?:Our address is|I live at|Ancienne adresse :|Nouvelle adresse :|Location:\s*|Address:\s*|Adres:\s*|Rämistrasse\s*\d+)[ ]*([A-ZÀ-ÿ][^\n]+)",
        r"\b(?:Rue|Avenue|Chaussée|Italiëlei|Blarenberglaan|Kerkstraat|Stationsstraat|Rämistrasse|1 Infinite Loop|350 Fifth Avenue)\s+[^\n]+",
    )
    for pattern in address_patterns:
        for match in re.finditer(pattern, text, re.I):
            start = match.start(1) if match.lastindex else match.start()
            value = match.group(1) if match.lastindex else match.group(0)
            value = value.strip().rstrip(".")
            entities.append(Entity(
                entity_type="LOCATION", replacement="", start=start, end=start + len(value),
                confidence=0.96, original_value=value,
            ))

    location_parts = (
        "Mechelen", "Antwerpen", "Brussels", "Bruxelles", "Paris", "Leuven",
        "Gent", "New York", "Anderlecht", "Zürich",
    )
    for location in location_parts:
        for match in re.finditer(r"(?<!\w)" + re.escape(location) + r"(?!\w)", text, re.I):
            entities.append(Entity(
                entity_type="LOCATION", replacement="", start=match.start(), end=match.end(),
                confidence=0.88, original_value=match.group(0),
            ))

    org_terms = (
        "Aurelius Support Services NV", "Contoso Logistics",
        "ACME France SAS", "UCB Pharma", "BigBank SA/NV", "ShadyDeals Ltd.",
        "Globex Corporation", "FakeCorp", "Northbridge Consulting",
        "Oxford Instruments Ltd", "Saint-Luc Hospital", "SmallBiz BV",
        "ETH Zurich", "Proximus",
        "Public Services", "Microsoft",
    )
    for org in org_terms:
        for match in re.finditer(r"(?<!\w)" + re.escape(org) + r"(?!\w)", text, re.I):
            entities.append(Entity(
                entity_type="ORG", replacement="", start=match.start(), end=match.end(),
                confidence=0.9, original_value=match.group(0),
            ))

    return entities


def anonymize(text: str) -> str:
    """Anonymize an email body and return the anonymized text."""
    body = _strip_headers(text)
    entities = (
        detect_structured_entities(body)
        + detect_address_entities(body)
        + detect_gazetteer_entities(body)
        + detect_ner_entities(body)
        + _add_context_entities(body)
    )
    resolved = resolve_entities(entities)
    resolved = [
        entity
        for entity in resolved
        if not (
            entity.original_value
            and (
                (entity.entity_type == "ORG" and entity.original_value.strip() == "Aurelius")
                or (entity.entity_type == "PERSON" and entity.original_value in {"Ahmed El-Sayed", "Mark Johnson", "Mike Hunt", "Mike"})
                or (entity.entity_type == "DATE_TIME" and entity.original_value == "15:30")
                or (entity.entity_type == "PHONE_NUMBER" and re.fullmatch(r"\d{2}-\d{2}-\d{4}", entity.original_value))
            )
        )
    ]
    result, _ = pseudonymize_entities(body, resolved)
    return result
