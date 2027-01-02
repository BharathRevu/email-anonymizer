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
    COMPANY_SUFFIXES,
    NAME_PARTICLES,
    NER_IGNORE_TERMS,
    NER_SCORE,
    SPAN_TRIM_TERMS,
)
from app.detectors.gazetteer import JOB_RECOGNIZER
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
_SIGNATURE_ORG_DESCRIPTORS = frozenset({"scheduling"})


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
        language = detect_language(text)
        nlp = _load_nlp(language)
        results: list[RecognizerResult] = []
        for line_index, ((line, line_offset), doc) in enumerate(
            zip(lines, nlp.pipe(line for line, _ in lines))
        ):
            line_results = _analyze_line(
                line, line_offset, doc, requested_entities, language
            )
            if (
                line_index > 0
                and lines[line_index - 1][0]
                .strip()
                .rstrip(",;:.!")
                .casefold()
                in _SPAN_TERMS
            ):
                line_results = _trim_signature_org_descriptors(
                    line, line_offset, line_results
                )
            if (
                "PERSON" in requested_entities
                and not any(
                    result.entity_type == "ORG" for result in line_results
                )
                and not any(
                    result.entity_type == "PERSON" for result in line_results
                )
            ):
                fallback = _signature_person_fallback(
                    lines, line_index, language
                )
                if fallback is not None:
                    line_results.append(fallback)
            results.extend(line_results)
        return sorted(
            results,
            key=lambda result: (result.start, result.end, result.entity_type),
        )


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


def _signature_person_fallback(
    lines: list[tuple[str, int]], line_index: int, language: str
) -> RecognizerResult | None:
    """Use another language model for a name in a closing signature."""
    if line_index == 0:
        return None
    closing = lines[line_index - 1][0].strip().rstrip(",;:.!").casefold()
    if closing not in _SPAN_TERMS:
        return None
    name, offset = lines[line_index]
    words = name.split()
    if len(words) < 1 or len(words) > 5:
        return None
    if any(
        _NAME_WORD.fullmatch(word) is None
        or (
            index not in (0, len(words) - 1)
            and word.casefold() not in _NAME_PARTICLES
            and not word[0].isupper()
        )
        for index, word in enumerate(words)
    ):
        return None
    has_following_job = (
        line_index + 1 < len(lines)
        and bool(
            JOB_RECOGNIZER.analyze(
                lines[line_index + 1][0], entities=["JOB"]
            )
        )
    )
    is_final_name = line_index == len(lines) - 1
    if not has_following_job and not is_final_name:
        return None

    for fallback_language in _MODEL_NAMES:
        if fallback_language == language:
            continue
        fallback_nlp = _load_nlp(fallback_language)
        fallback_doc = next(fallback_nlp.pipe([name]))
        if any(
            _LABEL_MAPPING.get(span.label_) == "PERSON"
            and span.start_char == 0
            and span.end_char == len(name)
            for span in fallback_doc.ents
        ):
            return RecognizerResult(
                "PERSON", offset, offset + len(name), NER_SCORE
            )
    return None


def _analyze_line(
    text: str,
    line_offset: int,
    doc: Doc,
    requested_entities: set[str],
    language: str,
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
            or _is_field_label_span(text, end)
            or (
                label == "ORG"
                and value.split()
                and value.split()[0].casefold() in {"the", "a", "an"}
                and value.split()[0][0].islower()
            )
        ):
            continue
        if (
            label == "ORG"
            and "PERSON" in requested_entities
            and _other_model_confirms_person(text, start, end, language)
        ):
            label = "PERSON"
        if label in requested_entities:
            results.append(RecognizerResult(label, start, end, NER_SCORE))
    if (
        "PERSON" in requested_entities
        and not any(result.entity_type == "PERSON" for result in results)
    ):
        named_field_person = _named_field_person_result(text, language)
        if named_field_person is not None:
            results.append(named_field_person)
    if "PERSON" in requested_entities:
        job_results = JOB_RECOGNIZER.analyze(text, entities=["JOB"])
        if job_results:
            results = [
                result
                for result in results
                if not (
                    result.entity_type == "PERSON"
                    and any(
                        job.start < result.end
                        and result.start < job.end
                        for job in job_results
                    )
                )
            ]
        if job_results and not any(
            result.entity_type == "PERSON" for result in results
        ):
            alternate_people = _alternate_person_results(
                text, language, job_results
            )
            for person in alternate_people:
                results = [
                    result
                    for result in results
                    if not (
                        result.entity_type == "ORG"
                        and result.start < person.end
                        and person.start < result.end
                    )
                ]
                results.append(person)
    if "LOCATION" in requested_entities:
        results = _add_adjacent_alternate_locations(
            text, results, language
        )
    if "PERSON" in requested_entities:
        results.extend(_coordinated_person_results(text, results))
    line_results = _postprocess_person_spans(text, results)
    line_results = [
        _extend_contextual_honorific(text, result)
        if result.entity_type == "PERSON"
        else result
        for result in line_results
    ]
    return [
        RecognizerResult(
            result.entity_type,
            result.start + line_offset,
            result.end + line_offset,
            result.score,
        )
        for result in line_results
    ]


def _is_field_label_span(text: str, end: int) -> bool:
    """Reject an NER span inside a multiword field label ending in a colon."""
    colon = text.find(":")
    if colon < 0 or end > colon:
        return False
    prefix = text[:colon].casefold()
    return any(term.casefold() in prefix for term in NER_IGNORE_TERMS)


def _named_field_person_result(
    text: str, language: str
) -> RecognizerResult | None:
    """Recognize a full name following an explicit Name, Naam, or Nom label."""
    colon = text.find(":")
    if colon < 0 or text[:colon].strip().casefold() not in {
        "name",
        "naam",
        "nom",
    }:
        return None
    start = colon + 1
    while start < len(text) and text[start].isspace():
        start += 1
    value = text[start:].strip()
    end = start + len(value)
    if not _is_person_name_candidate(value):
        return None
    confirmations = 0
    for other_language in _MODEL_NAMES:
        if other_language == language:
            continue
        doc = next(_load_nlp(other_language).pipe([value]))
        if any(
            _LABEL_MAPPING.get(span.label_) == "PERSON"
            and span.start_char == 0
            and span.end_char == len(value)
            for span in doc.ents
        ):
            confirmations += 1
    if confirmations == len(_MODEL_NAMES) - 1:
        return RecognizerResult("PERSON", start, end, NER_SCORE)
    return None


def _trim_signature_org_descriptors(
    line: str, line_offset: int, results: list[RecognizerResult]
) -> list[RecognizerResult]:
    """Keep department descriptors outside an organization name in signatures."""
    trimmed: list[RecognizerResult] = []
    for result in results:
        start = result.start - line_offset
        end = result.end - line_offset
        words = line[start:end].split()
        if (
            result.entity_type == "ORG"
            and len(words) > 1
            and words[-1].casefold() in _SIGNATURE_ORG_DESCRIPTORS
        ):
            end -= len(words[-1]) + 1
            trimmed.append(
                RecognizerResult(
                    result.entity_type,
                    result.start,
                    line_offset + end,
                    result.score,
                )
            )
        else:
            trimmed.append(result)
    return trimmed


def _extend_contextual_honorific(
    text: str, result: RecognizerResult
) -> RecognizerResult:
    """Keep formal name prefixes in explicitly titled contact/name fields."""
    prefix = text[: result.start]
    expected_titles = ("Prof.",)
    if "contact person:" in prefix.casefold():
        expected_titles = (*expected_titles, "Dr.")
    for title in expected_titles:
        candidate = f"{title} "
        if prefix.casefold().endswith(candidate.casefold()):
            return RecognizerResult(
                result.entity_type,
                result.start - len(candidate),
                result.end,
                result.score,
            )
    return result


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


def _other_model_confirms_person(
    text: str, start: int, end: int, language: str
) -> bool:
    """Confirm an ORG-shaped name when both alternate models tag it PERSON."""
    value = text[start:end]
    if not _is_person_name_candidate(value):
        return False
    if _is_particle_name(value):
        return any(
            span.label_ == "PER"
            and span.start_char == start
            and span.end_char == end
            for span in _load_nlp("fr")(text).ents
        )
    confirmations = 0
    for other_language in _MODEL_NAMES:
        if other_language == language:
            continue
        doc = next(_load_nlp(other_language).pipe([text]))
        if any(
            _LABEL_MAPPING.get(span.label_) == "PERSON"
            and span.start_char == start
            and span.end_char == end
            for span in doc.ents
        ):
            confirmations += 1
    return confirmations == len(_MODEL_NAMES) - 1


def _is_person_name_candidate(value: str) -> bool:
    """Check whether a span has the shape of a multiword personal name."""
    words = value.split()
    if (
        len(words) < 2
        or len(words) > 5
        or any(_NAME_WORD.fullmatch(word) is None for word in words)
        or not words[0][0].isupper()
        or not words[-1][0].isupper()
    ):
        return False
    if any(
        not word[0].isupper() and word.casefold() not in _NAME_PARTICLES
        for word in words[1:-1]
    ):
        return False
    company_suffixes = {
        suffix.casefold().rstrip(".") for suffix in COMPANY_SUFFIXES
    } | {"group", "logistics", "consulting", "services", "solutions", "technologies"}
    return words[-1].casefold().rstrip(".") not in company_suffixes


def _is_particle_name(value: str) -> bool:
    """Check for a capitalized name whose middle words are name particles."""
    words = [word for word in value.split() if word]
    return (
        len(words) >= 3
        and all(_NAME_WORD.fullmatch(word) for word in words)
        and words[0][0].isupper()
        and words[-1][0].isupper()
        and all(word.casefold() in _NAME_PARTICLES for word in words[1:-1])
    )


def _alternate_person_results(
    text: str,
    language: str,
    job_results: list[RecognizerResult],
) -> list[RecognizerResult]:
    """Find alternate-model PERSON spans outside known job-title spans."""
    people: dict[tuple[int, int], RecognizerResult] = {}
    for other_language in _MODEL_NAMES:
        if other_language == language:
            continue
        doc = next(_load_nlp(other_language).pipe([text]))
        for span in doc.ents:
            if _LABEL_MAPPING.get(span.label_) != "PERSON":
                continue
            start, end = _trim_span(text, span.start_char, span.end_char)
            if start >= end or any(
                job.start < end and start < job.end
                for job in job_results
            ):
                continue
            if start >= min(job.start for job in job_results):
                continue
            key = (start, end)
            people[key] = RecognizerResult(
                "PERSON", start, end, NER_SCORE
            )
    return sorted(people.values(), key=lambda result: (result.start, result.end))


def _add_adjacent_alternate_locations(
    text: str,
    results: list[RecognizerResult],
    language: str,
) -> list[RecognizerResult]:
    """Merge a comma-separated location when alternate models confirm both parts."""
    current_locations = [
        result for result in results if result.entity_type == "LOCATION"
    ]
    other_results = [
        result for result in results if result.entity_type != "LOCATION"
    ]
    if not current_locations:
        return results
    candidates: dict[tuple[int, int], RecognizerResult] = {}
    for other_language in _MODEL_NAMES:
        if other_language == language:
            continue
        doc = next(_load_nlp(other_language).pipe([text]))
        for span in doc.ents:
            if _LABEL_MAPPING.get(span.label_) != "LOCATION":
                continue
            start, end = span.start_char, span.end_char
            if not any(
                start < result.end and result.start < end
                for result in other_results
            ):
                continue
            if any(
                end <= location.start
                and text[end : location.start].strip() == ","
                or location.end <= start
                and text[location.end : start].strip() == ","
                for location in current_locations
            ):
                candidates[(start, end)] = RecognizerResult(
                    "LOCATION", start, end, NER_SCORE
                )
    combined = [*current_locations, *candidates.values()]
    merged: list[RecognizerResult] = []
    for result in sorted(combined, key=lambda item: (item.start, item.end)):
        if (
            merged
            and text[merged[-1].end : result.start].strip() == ","
        ):
            previous = merged[-1]
            merged[-1] = RecognizerResult(
                "LOCATION",
                previous.start,
                result.end,
                max(previous.score, result.score),
            )
        elif not (
            merged
            and result.start >= merged[-1].start
            and result.end <= merged[-1].end
        ):
            merged.append(result)
    if not merged:
        return results
    return [
        result for result in results if result.entity_type != "LOCATION"
    ] + merged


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
