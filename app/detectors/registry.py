"""Build and run the application's Presidio entity recognizers."""

from functools import lru_cache
import logging
import re

from presidio_analyzer import AnalyzerEngine, RecognizerRegistry, RecognizerResult
from presidio_analyzer.nlp_engine import SpacyNlpEngine

from app.config import (
    DEFAULT_SCORE_THRESHOLDS,
    ENTITY_LABELS,
    NER_RECOGNIZER_NAME,
)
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
from app.resolver import refine_statistical_spans

LOGGER = logging.getLogger(__name__)
_LINE_BREAKS = frozenset("\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029")
_UNIVERSITY_ORG_CONTEXT = re.compile(
    r"(?:affiliation|collaborating with|billing contact is)\s*:?\s*$",
    re.IGNORECASE,
)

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


def _to_detection(
    result: RecognizerResult, recognizer_name: str, text: str
) -> Detection:
    """Convert a Presidio result to the application's detection model."""
    entity_type = result.entity_type
    if (
        entity_type == "UNIVERSITY"
        and _UNIVERSITY_ORG_CONTEXT.search(text[: result.start].rsplit("\n", 1)[-1])
    ):
        entity_type = "ORG"
    return Detection(
        entity_type=entity_type,
        start=result.start,
        end=result.end,
        score=result.score,
        recognizer_name=recognizer_name,
        original_value=text[result.start : result.end],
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
                    _to_detection(
                        result,
                        recognizer.name or type(recognizer).__name__,
                        text,
                    )
                )

    retained: list[Detection] = []
    dropped_by_label: dict[str, int] = {}
    for detection in detections:
        matched_text = text[detection.start : detection.end]
        if any(character in _LINE_BREAKS for character in matched_text):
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

    refined = refine_statistical_spans(retained)
    return sorted(
        refined,
        key=lambda detection: (
            detection.start,
            detection.end,
            detection.entity_type,
            detection.recognizer_name,
        ),
    )
