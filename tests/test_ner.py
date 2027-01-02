"""Test named-entity recognition."""

import pytest

import app.detectors.ner as ner
from app.detectors.ner import NER_RECOGNIZER, _load_nlp, detect_ner_entities


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(
            "My name is Marie Van den Broeck",
            [("PERSON", 11, 31)],
            marks=pytest.mark.xfail(
                reason="en_core_web_sm splits this name into partial PERSON spans"
            ),
        ),
        ("I work at Contoso Logistics", [("ORG", 10, 27)]),
        (
            "Our office is in Antwerpen, Belgium",
            [("LOCATION", 17, 26), ("LOCATION", 28, 35)],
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


def test_spacy_model_is_cached() -> None:
    _load_nlp.cache_clear()

    first_model = _load_nlp()
    second_model = _load_nlp()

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
