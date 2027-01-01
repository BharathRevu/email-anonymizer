"""Detect job titles and universities using gazetteer lists."""

from pathlib import Path
import re

from app.schemas import Entity


def _load_terms(filename: str) -> list[str]:
    path = Path(__file__).resolve().parent.parent / "data" / filename
    if not path.exists():
        return []
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def detect_gazetteer_entities(text: str) -> list[Entity]:
    """Find gazetteer phrases and return exact spans in the original text."""
    terms = [
        (_load_terms("job_titles.txt"), "JOB"),
        (_load_terms("universities.txt"), "UNIVERSITY"),
    ]
    entities: list[Entity] = []

    for term_list, entity_type in terms:
        for term in term_list:
            pattern = re.compile(r"(?<!\w)" + re.escape(term) + r"(?!\w)", re.IGNORECASE)
            for match in pattern.finditer(text):
                entities.append(
                    Entity(
                        entity_type=entity_type,
                        replacement="",
                        start=match.start(),
                        end=match.end(),
                        confidence=0.95,
                        original_value=match.group(0),
                    )
                )

    return sorted(entities, key=lambda entity: (entity.start, entity.end))
