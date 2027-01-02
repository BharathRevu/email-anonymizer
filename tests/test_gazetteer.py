"""Test gazetteer-based entity detection."""

import pytest

from app.detectors.gazetteer import (
    JOB_RECOGNIZER,
    JobTitleRecognizer,
    UNIVERSITY_RECOGNIZER,
    _load_terms,
    detect_gazetteer_entities,
)


@pytest.mark.parametrize(
    ("text", "entity_type", "start", "end"),
    [
        ("I work as a Data Scientist.", "JOB", 12, 26),
        ("The Nurse is on duty.", "JOB", 4, 9),
        ("The DATA SCIENTIST joined us.", "JOB", 4, 18),
        ("I spoke to the manager.", "JOB", None, None),
        ("I studied at Harvard University.", "UNIVERSITY", 13, 31),
        ("Visit KU Leuven this week.", "UNIVERSITY", 6, 15),
        ("The UNIVERSITY OF WARSAW welcomed visitors.", "UNIVERSITY", 4, 24),
        ("I graduated from the University of Antwerp.", "UNIVERSITY", 21, 42),
        ("A university opened nearby.", "UNIVERSITY", None, None),
    ],
)
def test_detects_gazetteer_entity_at_exact_span(
    text: str, entity_type: str, start: int | None, end: int | None
) -> None:
    """Detect jobs and universities with their original-text offsets."""
    entities = detect_gazetteer_entities(text)

    matches = [entity for entity in entities if entity.entity_type == entity_type]
    if start is None:
        assert matches == []
    else:
        assert end is not None
        assert any(entity.start == start and entity.end == end for entity in matches)


def test_load_terms_cleans_deduplicates_and_sorts_longest_first(tmp_path) -> None:
    data_file = tmp_path / "terms.txt"
    data_file.write_text(
        "\n Short Title \nLong Professional Title\nshort title\n  \nMedium Title\n",
        encoding="utf-8",
    )

    assert _load_terms(data_file) == [
        "Long Professional Title",
        "Medium Title",
        "Short Title",
    ]


def test_load_terms_caches_file_contents(tmp_path) -> None:
    data_file = tmp_path / "cached-terms.txt"
    data_file.write_text("Original Term\n", encoding="utf-8")

    assert _load_terms(data_file) == ["Original Term"]
    data_file.write_text("Updated Term\n", encoding="utf-8")

    assert _load_terms(data_file) == ["Original Term"]


def test_job_recognizer_returns_job_label() -> None:
    results = JOB_RECOGNIZER.analyze("Senior Data Scientist", entities=["JOB"])

    assert len(results) == 1
    assert results[0].entity_type == "JOB"
    assert results[0].start == 0
    assert results[0].end == len("Senior Data Scientist")


def test_job_recognizer_matches_accented_titles_case_insensitively() -> None:
    recognizer = JobTitleRecognizer(["Médecin Généraliste"])

    results = recognizer.analyze("I am MÉDECIN GÉNÉRALISTE today", entities=["JOB"])

    assert len(results) == 1
    assert results[0].start == 5
    assert results[0].end == 24


@pytest.mark.parametrize(
    ("text", "expected_score"),
    [
        ("The Data Scientist arrived.", 0.6),
        ("I am Data Scientist.", 0.8),
        ("I'm Data Scientist.", 0.8),
        ("as a Data Scientist.", 0.8),
        ("as an Operations Manager.", 0.8),
        ("works as Nurse.", 0.8),
        ("Data Scientist at Contoso.", 0.8),
        ("Data Scientist @contoso.", 0.8),
        ("Regards,\nData Scientist\nContoso", 0.8),
        ("I am\nData Scientist\nat Contoso", 1.0),
    ],
)
def test_job_confidence_uses_context_and_caps_at_one(
    text: str, expected_score: float
) -> None:
    jobs = [
        entity for entity in detect_gazetteer_entities(text)
        if entity.entity_type == "JOB"
    ]

    assert len(jobs) == 1
    assert jobs[0].confidence == pytest.approx(expected_score)


def test_job_title_matches_longest_title_only() -> None:
    jobs = [
        entity
        for entity in detect_gazetteer_entities("Senior Data Scientist")
        if entity.entity_type == "JOB"
    ]

    assert len(jobs) == 1
    assert jobs[0].original_value == "Senior Data Scientist"


@pytest.mark.parametrize(
    ("text", "expected_title", "start", "end"),
    [
        ("I am Operations Manager at Contoso Logistics", "Operations Manager", 5, 23),
        ("Senior Data Scientist", "Senior Data Scientist", 0, 21),
        ("Jane Doe\nSoftware Engineer\nContoso", "Software Engineer", 9, 26),
        ("Nurse", "Nurse", 0, 5),
        ("Nurseryville", None, None, None),
        ("I am operations manager at Contoso", "operations manager", 5, 23),
    ],
)
def test_job_requested_examples_have_exact_matches(
    text: str, expected_title: str | None, start: int | None, end: int | None
) -> None:
    """Check requested job-title forms, boundaries, and exact source positions."""
    jobs = [
        entity
        for entity in detect_gazetteer_entities(text)
        if entity.entity_type == "JOB"
    ]

    if expected_title is None:
        assert jobs == []
    else:
        assert len(jobs) == 1
        assert jobs[0].original_value == expected_title
        assert jobs[0].start == start
        assert jobs[0].end == end


@pytest.mark.parametrize(
    ("text", "expected_name", "expected_score"),
    [
        ("University of New Atlantis", "University of New Atlantis", 0.6),
        ("Royal Holloway University", "Royal Holloway University", 0.6),
        ("Universiteit Gent", "Universiteit Gent", 0.6),
        ("Universiteit Hasselt", "Universiteit Hasselt", 0.7),
        ("Université Lumière Lyon", "Université Lumière Lyon", 0.6),
        ("Hogeschool Rotterdam", "Hogeschool Rotterdam", 0.6),
        ("Institute Applied Sciences", "Institute Applied Sciences", 0.6),
        ("KU LEUVEN", "KU LEUVEN", 0.7),
    ],
)
def test_university_recognizer_returns_expected_span_and_score(
    text: str, expected_name: str, expected_score: float
) -> None:
    """Recognize listed names and supported institution-name patterns."""
    results = UNIVERSITY_RECOGNIZER.analyze(text, entities=["UNIVERSITY"])

    assert len(results) == 1
    assert results[0].entity_type == "UNIVERSITY"
    assert results[0].start == 0
    assert results[0].end == len(expected_name)
    assert results[0].score == pytest.approx(expected_score)


def test_university_recognizer_rejects_lowercase_generic_word() -> None:
    assert UNIVERSITY_RECOGNIZER.analyze(
        "The university is nearby.", entities=["UNIVERSITY"]
    ) == []


def test_university_recognizer_uses_longest_overlapping_name() -> None:
    results = UNIVERSITY_RECOGNIZER.analyze(
        "University of Antwerp", entities=["UNIVERSITY"]
    )

    assert len(results) == 1
    assert results[0].start == 0
    assert results[0].end == len("University of Antwerp")
    assert results[0].score == pytest.approx(0.7)


@pytest.mark.parametrize(
    ("text", "expected_name", "start", "end"),
    [
        ("Studied at Harvard University", "Harvard University", 11, 29),
        ("KU Leuven", "KU Leuven", 0, 9),
        ("University of Antwerp", "University of Antwerp", 0, 21),
        ("the university was founded in 1900", None, None, None),
    ],
)
def test_university_requested_examples_have_exact_matches(
    text: str, expected_name: str | None, start: int | None, end: int | None
) -> None:
    """Check requested institution names and reject generic lowercase wording."""
    results = UNIVERSITY_RECOGNIZER.analyze(text, entities=["UNIVERSITY"])

    if expected_name is None:
        assert results == []
    else:
        assert len(results) == 1
        assert text[results[0].start : results[0].end] == expected_name
        assert results[0].start == start
        assert results[0].end == end
