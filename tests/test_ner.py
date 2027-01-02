"""Test named-entity recognition."""

from collections.abc import Iterable, Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest

import app.detectors.ner as ner
from app.detectors.ner import NER_RECOGNIZER, _load_nlp, detect_ner_entities
from app.pipeline import anonymize
from app.schemas import AnonymizeRequest


def _patch_nlp(
    monkeypatch: pytest.MonkeyPatch,
    spans_by_line: list[list[SimpleNamespace]],
) -> None:
    def load(_language: str) -> SimpleNamespace:
        def pipe(lines: Iterable[str]) -> Iterator[SimpleNamespace]:
            return (
                SimpleNamespace(ents=spans)
                for _, spans in zip(lines, spans_by_line)
            )

        return SimpleNamespace(pipe=pipe)

    monkeypatch.setattr(ner, "_load_nlp", load)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("My name is Marie Van den Broeck", [("PERSON", 11, 31)]),
        ("I work at Contoso Logistics", [("ORG", 10, 27)]),
        (
            "Our office is in Antwerpen, Belgium",
            [("LOCATION", 17, 26)],
        ),
        ("Hello, I'm John Doe", [("PERSON", 11, 19)]),
    ],
)
def test_requested_sentence_entities_have_exact_spans(
    text: str, expected: list[tuple[str, int, int]]
) -> None:
    """Check entity labels and source offsets in the requested sentences."""
    entities = detect_ner_entities(text)

    assert [
        (entity.entity_type, entity.start, entity.end)
        for entity in entities
    ] == expected


@pytest.mark.parametrize(
    ("text", "entity_type", "start", "end"),
    [
        ("Hello, I am John Doe.", "PERSON", 12, 20),
        ("Please contact John Doe.", "PERSON", 15, 23),
        ("I work at Ordina.", "ORG", 10, 16),
        ("The invoice is from Acme Inc.", "ORG", 20, 28),
        ("I live in Mechelen.", "LOCATION", 10, 18),
        ("Visit London today.", "LOCATION", 6, 12),
        ("The Eiffel Tower is beautiful.", "LOCATION", 0, 16),
    ],
)
def test_detects_ner_entity_at_exact_span(
    text: str, entity_type: str, start: int, end: int
) -> None:
    """Detect people, organizations, and locations with exact offsets."""
    entities = detect_ner_entities(text)

    assert any(
        entity.entity_type == entity_type
        and entity.start == start
        and entity.end == end
        for entity in entities
    )


@pytest.mark.parametrize(
    "label",
    [
        "Email",
        "Phone",
        "Address",
        "Website",
        "SSN",
        "Invoice",
        "Subject",
        "From",
        "To",
        "Date",
        "Tel",
        "Mobile",
        "Adres",
        "Telefoon",
        "Adresse",
        "Téléphone",
        "Courriel",
        "Onderwerp",
        "Objet",
    ],
)
def test_field_labels_at_line_start_are_not_ner_entities(label: str) -> None:
    text = f"{label}: Example value"

    entities = detect_ner_entities(text)

    assert not any(
        entity.entity_type in {"PERSON", "ORG", "LOCATION"}
        and entity.start == 0
        and entity.end <= len(label)
        for entity in entities
    )


@pytest.mark.parametrize(
    ("text", "person"),
    [
        (
            "My name is John Smith and I work in customer support today.",
            "John Smith",
        ),
        (
            "Mijn collega heet Jan Jansen en hij werkt vandaag in Amsterdam.",
            "Jan Jansen",
        ),
        (
            "Je m'appelle Julien Dupont et je travaille au service clientèle aujourd'hui.",
            "Julien Dupont",
        ),
    ],
)
def test_detects_people_with_language_specific_models(
    text: str, person: str
) -> None:
    entities = detect_ner_entities(text)
    start = text.index(person)

    assert any(
        entity.entity_type == "PERSON"
        and entity.start == start
        and entity.end == start + len(person)
        for entity in entities
    )


@pytest.mark.parametrize(
    ("text", "greeting"),
    [
        (
            "Bonjour,\nJe suis ravie de vous écrire au sujet de mon dossier.",
            "Bonjour",
        ),
        (
            "Geachte,\nIk schrijf u over mijn dossier en ik wil graag hulp.",
            "Geachte",
        ),
    ],
)
def test_does_not_recognize_greetings_at_line_start(
    text: str, greeting: str
) -> None:
    entities = detect_ner_entities(text)

    assert not any(
        entity.start == 0 and entity.end <= len(greeting)
        for entity in entities
    )


def test_greeting_is_trimmed_before_allowlisting_org() -> None:
    text = "Hello Aurelius Support,\n\nMy name is Marie"

    ner_entities = detect_ner_entities(text)
    response = anonymize(AnonymizeRequest(text=text))

    assert not any(
        entity.entity_type == "ORG"
        and "hello" in (entity.original_value or "").casefold()
        for entity in ner_entities
    )
    assert not any(
        entity.original_value == "Aurelius Support"
        for entity in response.entities
    )


@pytest.mark.parametrize(
    ("text", "person"),
    [
        ("Dear John Smith", "John Smith"),
        ("Bonjour Julien Dupont", "Julien Dupont"),
        ("Geachte Bram Peeters", "Bram Peeters"),
    ],
)
def test_greetings_and_titles_are_trimmed_from_person_spans(
    text: str, person: str
) -> None:
    entities = detect_ner_entities(text)
    start = text.index(person)

    assert any(
        entity.entity_type == "PERSON"
        and entity.start == start
        and entity.end == start + len(person)
        for entity in entities
    )


def test_span_containing_only_a_greeting_is_dropped(monkeypatch) -> None:
    span = SimpleNamespace(label_="PERSON", start_char=0, end_char=4)
    _patch_nlp(monkeypatch, [[span]])

    assert detect_ner_entities("Dear") == []


def test_closing_is_trimmed_from_end_of_ner_span(monkeypatch) -> None:
    text = "John Smith, regards"
    span = SimpleNamespace(label_="PERSON", start_char=0, end_char=len(text))
    _patch_nlp(monkeypatch, [[span]])

    entities = detect_ner_entities(text)

    assert [
        (entity.entity_type, entity.start, entity.end, entity.original_value)
        for entity in entities
    ] == [("PERSON", 0, 10, "John Smith")]


@pytest.mark.parametrize(
    ("text", "person"),
    [
        ("My name is Marie Van den Broeck.", "Marie Van den Broeck"),
        ("Jan van der Meer", "Jan van der Meer"),
        ("Jean de la Fontaine", "Jean de la Fontaine"),
        ("Ludwig von Beethoven", "Ludwig von Beethoven"),
    ],
)
def test_person_spans_keep_name_particles(text: str, person: str) -> None:
    entities = [
        entity
        for entity in detect_ner_entities(text)
        if entity.entity_type == "PERSON"
    ]
    start = text.index(person)

    assert [
        (entity.start, entity.end, entity.original_value)
        for entity in entities
    ] == [(start, start + len(person), person)]


def test_incomplete_person_spans_extend_and_remove_contained_spans(
    monkeypatch,
) -> None:
    text = "Marie van den Broeck"
    spans = [
        SimpleNamespace(label_="PERSON", start_char=0, end_char=5),
        SimpleNamespace(
            label_="PERSON",
            start_char=text.index("Broeck"),
            end_char=len(text),
        ),
    ]
    _patch_nlp(monkeypatch, [spans])

    entities = detect_ner_entities(text)

    assert [
        (entity.start, entity.end, entity.original_value)
        for entity in entities
    ] == [(0, len(text), text)]


def test_person_particle_processing_does_not_cross_line_breaks(
    monkeypatch,
) -> None:
    text = "Marie van\nBroeck"
    spans_by_line = [
        [SimpleNamespace(label_="PERSON", start_char=0, end_char=5)],
        [SimpleNamespace(label_="PERSON", start_char=0, end_char=len("Broeck"))],
    ]
    _patch_nlp(monkeypatch, spans_by_line)

    entities = detect_ner_entities(text)

    assert [
        (entity.start, entity.end, entity.original_value)
        for entity in entities
    ] == [(0, 5, "Marie"), (10, len(text), "Broeck")]


def test_distinct_people_are_not_merged_by_name_particle_handling() -> None:
    text = "Marie and Jan went home"
    entities = [
        entity
        for entity in detect_ner_entities(text)
        if entity.entity_type == "PERSON"
    ]

    assert [
        (entity.start, entity.end, entity.original_value)
        for entity in entities
    ] == [(0, 5, "Marie"), (10, 13, "Jan")]


def test_generic_person_reference_is_not_recognized() -> None:
    entities = [
        entity
        for entity in detect_ner_entities("the person in charge of the team")
        if entity.entity_type == "PERSON"
    ]

    assert entities == []


def test_signature_name_span_ends_at_its_line_boundary() -> None:
    text = (
        Path(__file__).parent / "data" / "email_18_input.txt"
    ).read_text(encoding="utf-8")
    name = "Tom Jacobs"
    start = text.index(name)
    end = text.index("\n", start)

    entities = detect_ner_entities(text)
    person_matches = [
        entity
        for entity in entities
        if entity.entity_type == "PERSON" and entity.start == start
    ]

    assert len(person_matches) == 1
    assert (person_matches[0].start, person_matches[0].end) == (start, end)
    assert all(
        "\n" not in text[entity.start : entity.end]
        and "\r" not in text[entity.start : entity.end]
        for entity in entities
    )


def test_short_signature_lines_are_not_spanned_together() -> None:
    text = "Marie Janssens\nSales Manager"
    entities = detect_ner_entities(text)

    assert all(
        "\n" not in text[entity.start : entity.end]
        and "\r" not in text[entity.start : entity.end]
        for entity in entities
    )


def test_ner_recognizer_uses_fixed_score_and_ignores_other_labels() -> None:
    results = NER_RECOGNIZER.analyze(
        "Google opened in London in 2024.",
        entities=["PERSON", "ORG", "LOCATION"],
    )

    assert [(result.entity_type, result.score) for result in results] == [
        ("ORG", 0.6),
        ("LOCATION", 0.6),
    ]


def test_spacy_pipeline_keeps_only_ner_components() -> None:
    assert set(_load_nlp().pipe_names) == {"tok2vec", "ner"}


@pytest.mark.parametrize("language", ["en", "nl", "fr"])
def test_spacy_model_is_cached(language: str) -> None:
    _load_nlp.cache_clear()

    first_model = _load_nlp(language)
    second_model = _load_nlp(language)

    assert first_model is second_model
    assert _load_nlp.cache_info().misses == 1


def test_model_is_loaded_once_across_two_detection_calls(monkeypatch) -> None:
    _load_nlp.cache_clear()
    original_load = ner.spacy.load
    load_calls = 0

    def counted_load(*args, **kwargs):
        nonlocal load_calls
        load_calls += 1
        return original_load(*args, **kwargs)

    monkeypatch.setattr(ner.spacy, "load", counted_load)

    detect_ner_entities("Hello, I'm John Doe.")
    detect_ner_entities("I work at Contoso Logistics.")

    assert load_calls == 1
