"""Detect people, organizations, and locations with spaCy NER."""

from functools import lru_cache
import re
import unicodedata

import spacy
from presidio_analyzer import EntityRecognizer, RecognizerResult
from presidio_analyzer.nlp_engine import NlpArtifacts
from spacy.language import Language
from spacy.tokens import Doc

from app.config import (
    NAME_PARTICLES,
    NER_IGNORE_TERMS,
    NER_SCORE,
    SPAN_TRIM_TERMS,
)
from app.language import detect_language
from app.schemas import Entity


_LABEL_MAPPING = {
    "PERSON": "PERSON",
    "PER": "PERSON",
    "ORG": "ORG",
    "GPE": "LOCATION",
    "LOC": "LOCATION",
    "FAC": "LOCATION",
}
_MODEL_NAMES = {
    "en": "en_core_web_sm",
    "nl": "nl_core_news_sm",
    "fr": "fr_core_news_sm",
}
_NORMALIZED_IGNORE_TERMS = frozenset(term.casefold() for term in NER_IGNORE_TERMS)
_SPAN_TERMS = tuple(
    sorted(
        {term.casefold() for term in NER_IGNORE_TERMS | SPAN_TRIM_TERMS},
        key=len,
        reverse=True,
    )
)
_NAME_PARTICLES = frozenset(particle.casefold() for particle in NAME_PARTICLES)
_NAME_WORD = re.compile(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*")
_COORDINATOR = re.compile(r" +and +", re.IGNORECASE)


@lru_cache(maxsize=3)
def _load_nlp(language: str = "en") -> Language:
    """Load and cache the small spaCy model for a supported language."""
    model_name = _MODEL_NAMES[language]
    nlp = spacy.load(model_name)
    needed_components = {"tok2vec", "transformer", "ner"}
    for component in tuple(nlp.pipe_names):
        if component not in needed_components:
            nlp.disable_pipe(component)
    return nlp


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
        del nlp_artifacts
        lines = _nonempty_lines(text)
        if not lines:
            return []
        nlp = _load_nlp(detect_language(text))
        results: list[RecognizerResult] = []
        for (line, line_offset), doc in zip(
            lines,
            nlp.pipe(line for line, _ in lines),
        ):
            results.extend(
                _analyze_line(line, line_offset, doc, requested_entities)
            )
        return results


NER_RECOGNIZER = SpacyEntityRecognizer()


def _nonempty_lines(text: str) -> list[tuple[str, int]]:
    """Split text into non-empty lines with their original starting offsets."""
    lines: list[tuple[str, int]] = []
    offset = 0
    line_breaks = "\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029"
    for raw_line in text.splitlines(keepends=True):
        if raw_line.endswith("\r\n"):
            line = raw_line[:-2]
        elif raw_line and raw_line[-1] in line_breaks:
            line = raw_line[:-1]
        else:
            line = raw_line
        if line.strip():
            lines.append((line, offset))
        offset += len(raw_line)
    return lines


def _analyze_line(
    text: str,
    line_offset: int,
    doc: Doc,
    requested_entities: set[str],
) -> list[RecognizerResult]:
    """Map, trim, and post-process one line before restoring source offsets."""
    results: list[RecognizerResult] = []
    for span in doc.ents:
        label = _LABEL_MAPPING.get(span.label_)
        if label is None:
            continue
        start, end = _trim_span(text, span.start_char, span.end_char)
        if start >= end:
            continue
        value = text[start:end]
        # A single word immediately before a colon is a field label, not an entity.
        if (
            value.casefold() in _NORMALIZED_IGNORE_TERMS
            or (len(value.split()) == 1 and text[end : end + 1] == ":")
        ):
            continue
        if (
            label == "ORG"
            and "PERSON" in requested_entities
            and _is_particle_name(value)
            and _french_model_confirms_person(text, start, end)
        ):
            label = "PERSON"
        if label in requested_entities:
            results.append(RecognizerResult(label, start, end, NER_SCORE))
    if "PERSON" in requested_entities:
        results.extend(_coordinated_person_results(text, results))
    line_results = _postprocess_person_spans(text, results)
    return [
        RecognizerResult(
            result.entity_type,
            result.start + line_offset,
            result.end + line_offset,
            result.score,
        )
        for result in line_results
    ]


def _is_trim_character(character: str) -> bool:
    """Return whether a character is whitespace or Unicode punctuation."""
    return character.isspace() or unicodedata.category(character).startswith("P")


def _trim_span(text: str, start: int, end: int) -> tuple[int, int]:
    """Trim configured boundary terms and punctuation, preserving source offsets."""
    while start < end:
        while start < end and _is_trim_character(text[start]):
            start += 1
        length = _trim_term_length(text, start, end, leading=True)
        if not length:
            break
        start += length
    while start < end:
        while end > start and _is_trim_character(text[end - 1]):
            end -= 1
        length = _trim_term_length(text, start, end, leading=False)
        if not length:
            break
        end -= length
    return start, end


def _trim_term_length(
    text: str, start: int, end: int, *, leading: bool
) -> int:
    """Return the length of a configured term at a span boundary, if any."""
    for term in _SPAN_TERMS:
        length = len(term)
        if leading:
            term_end = start + length
            if (
                term_end <= end
                and text[start:term_end].casefold() == term
                and (
                    term_end == end
                    or _is_trim_character(text[term_end])
                )
            ):
                return length
        else:
            term_start = end - length
            if (
                term_start >= start
                and text[term_start:end].casefold() == term
                and (
                    term_start == start
                    or _is_trim_character(text[term_start - 1])
                )
            ):
                return length
    return 0


def _is_particle_name(value: str) -> bool:
    """Check for a capitalized name whose middle words are name particles."""
    if "\n" in value or "\r" in value:
        return False
    words = [word for word in value.split(" ") if word]
    return (
        len(words) >= 3
        and all(_NAME_WORD.fullmatch(word) for word in words)
        and words[0][0].isupper()
        and words[-1][0].isupper()
        and all(word.casefold() in _NAME_PARTICLES for word in words[1:-1])
    )


def _french_model_confirms_person(text: str, start: int, end: int) -> bool:
    """Use French NER as a fallback for particle-bearing ORG false positives."""
    return any(
        span.label_ == "PER"
        and span.start_char == start
        and span.end_char == end
        for span in _load_nlp("fr")(text).ents
    )


def _coordinated_person_results(
    text: str, results: list[RecognizerResult]
) -> list[RecognizerResult]:
    """Recover coordinated proper-name tokens attached to a recognized PERSON."""
    people = [result for result in results if result.entity_type == "PERSON"]
    if not people:
        return []
    additions: list[RecognizerResult] = []
    for person in people:
        coordinator = _COORDINATOR.match(text, person.end)
        if coordinator is None:
            continue
        match = _NAME_WORD.match(text, coordinator.end())
        if (
            match is not None
            and match.group()[0].isupper()
            and not any(
                result.entity_type != "PERSON"
                and result.start < match.end()
                and match.start() < result.end
                for result in results
            )
        ):
            additions.append(
                RecognizerResult(
                    "PERSON",
                    match.start(),
                    match.end(),
                    NER_SCORE,
                )
            )
    return additions


def _extend_person_span(
    text: str, result: RecognizerResult
) -> RecognizerResult:
    """Extend a PERSON span through following particles and a capitalized word."""
    cursor = result.end
    found_particle = False
    while cursor < len(text):
        word_start = cursor
        while word_start < len(text) and text[word_start] == " ":
            word_start += 1
        if word_start == cursor:
            break
        match = _NAME_WORD.match(text, word_start)
        if match is None:
            break
        word = match.group()
        if word.casefold() in _NAME_PARTICLES:
            found_particle = True
            cursor = match.end()
            continue
        if found_particle and word[0].isupper():
            return RecognizerResult(
                "PERSON",
                result.start,
                match.end(),
                result.score,
            )
        break
    return result


def _only_name_particles(text: str, start: int, end: int) -> bool:
    """Return whether a same-line span contains only spaces and name particles."""
    gap = text[start:end]
    if not gap or any(
        character != " " and not character.isalpha() for character in gap
    ):
        return False
    particles = gap.split()
    return bool(particles) and all(
        particle.casefold() in _NAME_PARTICLES for particle in particles
    )


def _postprocess_person_spans(
    text: str, results: list[RecognizerResult]
) -> list[RecognizerResult]:
    """Extend and merge PERSON spans separated only by configured name particles."""
    other_results = [result for result in results if result.entity_type != "PERSON"]
    people = sorted(
        (
            _extend_person_span(text, result)
            for result in results
            if result.entity_type == "PERSON"
        ),
        key=lambda result: (result.start, result.end),
    )
    merged: list[RecognizerResult] = []
    for person in people:
        if (
            merged
            and person.start >= merged[-1].start
            and person.end <= merged[-1].end
        ):
            continue
        if merged and _only_name_particles(text, merged[-1].end, person.start):
            previous = merged[-1]
            merged[-1] = RecognizerResult(
                "PERSON",
                previous.start,
                person.end,
                max(previous.score, person.score),
            )
        else:
            merged.append(person)
    return sorted(
        [*other_results, *merged],
        key=lambda result: (result.start, result.end, result.entity_type),
    )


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
