"""Detect people, organizations, and locations with spaCy NER."""

from functools import lru_cache
import unicodedata

import spacy
from presidio_analyzer import EntityRecognizer, RecognizerResult
from presidio_analyzer.nlp_engine import NlpArtifacts
from spacy.language import Language

from app.config import NER_IGNORE_TERMS, NER_SCORE
from app.schemas import Entity


_LABEL_MAPPING = {
    "PERSON": "PERSON",
    "ORG": "ORG",
    "LOCATION": "LOCATION",
    "GPE": "LOCATION",
    "LOC": "LOCATION",
    "FAC": "LOCATION",
}
_DISABLED_COMPONENTS = ["tagger", "parser", "attribute_ruler", "lemmatizer"]
_NORMALIZED_IGNORE_TERMS = frozenset(term.casefold() for term in NER_IGNORE_TERMS)


@lru_cache(maxsize=1)
def _load_nlp() -> Language:
    """Load the configured small English NER model once on first use."""
    return spacy.load("en_core_web_sm", disable=_DISABLED_COMPONENTS)


class SpacyEntityRecognizer(EntityRecognizer):
    """Recognize PERSON, ORG, and LOCATION entities with spaCy."""

    def __init__(self) -> None:
        """Initialize the recognizer with its supported Presidio labels."""
        super().__init__(
            supported_entities=["PERSON", "ORG", "LOCATION"],
            name="spacy_en_core_web_sm",
            supported_language="en",
        )

    def analyze(
        self,
        text: str,
        entities: list[str],
        nlp_artifacts: NlpArtifacts | None = None,
    ) -> list[RecognizerResult]:
        """Return mapped spaCy entities with trimmed original-text offsets."""
        requested_entities = set(entities)
        results: list[RecognizerResult] = []
        spans = (
            nlp_artifacts.entities
            if nlp_artifacts is not None
            else _load_nlp()(text).ents
        )
        for span in spans:
            label = _LABEL_MAPPING.get(span.label_)
            if label is None or label not in requested_entities:
                continue
            start, end = _trim_span(text, span.start_char, span.end_char)
            if start < end:
                value = text[start:end]
                # A single word immediately before a colon is a field label, not an entity.
                if (
                    value.casefold() in _NORMALIZED_IGNORE_TERMS
                    or (len(value.split()) == 1 and text[end : end + 1] == ":")
                ):
                    continue
                results.append(RecognizerResult(label, start, end, NER_SCORE))
        return results


NER_RECOGNIZER = SpacyEntityRecognizer()


def _is_trim_character(character: str) -> bool:
    """Return whether a character is whitespace or Unicode punctuation."""
    return character.isspace() or unicodedata.category(character).startswith("P")


def _trim_span(text: str, start: int, end: int) -> tuple[int, int]:
    """Trim punctuation and whitespace while preserving source offsets."""
    while start < end and _is_trim_character(text[start]):
        start += 1
    while end > start and _is_trim_character(text[end - 1]):
        end -= 1
    return start, end


def detect_ner_entities(text: str) -> list[Entity]:
    """Adapt Presidio results for the application's entity-processing pipeline."""
    # The pipeline consumes Entity models, so convert Presidio's standard result type here.
    return [
        Entity(
            entity_type=result.entity_type,
            replacement="",
            start=result.start,
            end=result.end,
            confidence=result.score,
            original_value=text[result.start : result.end],
        )
        for result in NER_RECOGNIZER.analyze(
            text,
            entities=["PERSON", "ORG", "LOCATION"],
        )
    ]
