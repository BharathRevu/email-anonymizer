"""Build and run the application's Presidio entity recognizers."""

from functools import lru_cache
import logging

from presidio_analyzer import AnalyzerEngine, RecognizerRegistry, RecognizerResult
from presidio_analyzer.nlp_engine import SpacyNlpEngine

from app.config import DEFAULT_SCORE_THRESHOLDS, ENTITY_LABELS
from app.detectors.address import ADDRESS_RECOGNIZER
from app.detectors.base import Detection
from app.detectors.gazetteer import JOB_RECOGNIZER, UNIVERSITY_RECOGNIZER
from app.detectors.ner import NER_RECOGNIZER, _load_nlp
from app.detectors.org_context import ORG_CONTEXT_RECOGNIZER
from app.detectors.phone import PHONE_RECOGNIZER
from app.detectors.structured import (
    AMOUNT_RECOGNIZER,
    DATE_TIME_RECOGNIZER,
    EMAIL_RECOGNIZER,
    IBAN_RECOGNIZER,
    SSN_RECOGNIZER,
    URL_RECOGNIZER,
)

LOGGER = logging.getLogger(__name__)

_ENTITY_LABELS = tuple(
    "EMAIL" if entity_type == "EMAIL_ADDRESS" else entity_type
    for entity_type in ENTITY_LABELS
)
_RECOGNIZERS = (
    EMAIL_RECOGNIZER,
    URL_RECOGNIZER,
    IBAN_RECOGNIZER,
    SSN_RECOGNIZER,
    PHONE_RECOGNIZER,
    DATE_TIME_RECOGNIZER,
    AMOUNT_RECOGNIZER,
    JOB_RECOGNIZER,
    UNIVERSITY_RECOGNIZER,
    ORG_CONTEXT_RECOGNIZER,
    NER_RECOGNIZER,
    ADDRESS_RECOGNIZER,
)


@lru_cache(maxsize=1)
def _get_analyzer() -> AnalyzerEngine:
    """Create the analyzer once with only project recognizers and the small model."""
    registry = RecognizerRegistry(supported_languages=["en"])
    for recognizer in _RECOGNIZERS:
        registry.add_recognizer(recognizer)

    nlp_engine = SpacyNlpEngine(
        models=[{"lang_code": "en", "model_name": "en_core_web_sm"}]
    )
    nlp_engine.nlp = {"en": _load_nlp()}
    return AnalyzerEngine(
        registry=registry,
        nlp_engine=nlp_engine,
        supported_languages=["en"],
    )


def _to_detection(result: RecognizerResult, recognizer_name: str) -> Detection:
    """Convert a Presidio result to the application's detection model."""
    return Detection(
        entity_type=result.entity_type,
        start=result.start,
        end=result.end,
        score=result.score,
        recognizer_name=recognizer_name,
    )


def detect(text: str) -> list[Detection]:
    """Run all registered recognizers and keep results meeting their thresholds."""
    analyzer = _get_analyzer()
    nlp_artifacts = analyzer.nlp_engine.process_text(text, language="en")
    detections: list[Detection] = []

    # Presidio 2.2.366 removes duplicate and contained same-label results in analyze().
    # Call each recognizer directly so overlapping candidates remain for our resolver.
    for recognizer in analyzer.registry.recognizers:
        if not recognizer.is_loaded:
            recognizer.load()
            recognizer.is_loaded = True
        results = recognizer.analyze(
            text,
            entities=list(_ENTITY_LABELS),
            nlp_artifacts=nlp_artifacts,
        )
        for result in results:
            threshold = DEFAULT_SCORE_THRESHOLDS[result.entity_type]
            if result.score >= threshold:
                detections.append(
                    _to_detection(result, recognizer.name or type(recognizer).__name__)
                )

    retained: list[Detection] = []
    dropped_by_label: dict[str, int] = {}
    for detection in detections:
        matched_text = text[detection.start : detection.end]
        if "\n" in matched_text or "\r" in matched_text:
            dropped_by_label[detection.label] = (
                dropped_by_label.get(detection.label, 0) + 1
            )
        else:
            retained.append(detection)
    if dropped_by_label:
        counts = ", ".join(
            f"{label}={count}"
            for label, count in sorted(dropped_by_label.items())
        )
        LOGGER.info("Dropped detections spanning line breaks by label: %s", counts)

    return sorted(
        retained,
        key=lambda detection: (
            detection.start,
            detection.end,
            detection.entity_type,
            detection.recognizer_name,
        ),
    )
