"""Detect job titles and universities using gazetteer lists."""

from functools import lru_cache
from pathlib import Path
import re
from typing import Any

from presidio_analyzer import Pattern, PatternRecognizer, RecognizerResult

from app.schemas import Entity


@lru_cache(maxsize=None)
def _read_terms(path: Path) -> tuple[str, ...]:
    if not path.exists():
        return ()

    terms: list[str] = []
    seen: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        term = line.strip()
        normalized = term.casefold()
        if term and normalized not in seen:
            terms.append(term)
            seen.add(normalized)
    return tuple(sorted(terms, key=len, reverse=True))


def _load_terms(filename: str | Path) -> list[str]:
    """Load unique, cleaned terms sorted longest first."""
    path = Path(filename)
    if not path.is_absolute():
        path = Path(__file__).resolve().parent.parent / "data" / path
    return list(_read_terms(path.resolve()))


class JobTitleRecognizer(PatternRecognizer):
    """Recognize job-title gazetteer terms with longest-match precedence."""

    def __init__(self, terms: list[str]) -> None:
        """Initialize case-insensitive whole-title patterns."""
        super().__init__(
            supported_entity="JOB",
            name="job_titles",
            patterns=[Pattern("job_titles", r"(?!)", 0.6)],
        )
        self._term_patterns = tuple(
            re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.IGNORECASE)
            for term in sorted(terms, key=len, reverse=True)
        )

    def analyze(
        self,
        text: str,
        entities: list[str],
        nlp_artifacts: Any = None,
        regex_flags: Any = None,
    ) -> list[RecognizerResult]:
        """Return non-overlapping longest title matches with their source spans."""
        if "JOB" not in entities:
            return []
        results = [
            RecognizerResult("JOB", match.start(), match.end(), 0.6)
            for pattern in self._term_patterns
            for match in pattern.finditer(text)
        ]
        return [
            RecognizerResult(
                "JOB",
                result.start,
                result.end,
                _job_score(text, result),
            )
            for result in _longest_job_matches(results)
        ]


JOB_RECOGNIZER = JobTitleRecognizer(_load_terms("job_titles.txt"))


class UniversityRecognizer(PatternRecognizer):
    """Recognize listed institutions and common university-name patterns."""

    _WORD = r"[^\W\d_]+"

    def __init__(self, terms: list[str]) -> None:
        """Initialize list and name-pattern matching for universities."""
        super().__init__(
            supported_entity="UNIVERSITY",
            name="universities",
            patterns=[Pattern("university_names", r"(?!)", 0.7)],
        )
        alternatives = "|".join(re.escape(term) for term in terms)
        self._term_pattern = (
            re.compile(rf"(?<!\w)(?:{alternatives})(?!\w)", re.IGNORECASE)
            if alternatives
            else None
        )
        self._name_patterns = (
            re.compile(
                rf"(?<!\w)University\s+of\s+(?P<words>{self._WORD}(?:\s+{self._WORD}){{0,2}})",
                re.IGNORECASE,
            ),
            re.compile(
                rf"(?<!\w)(?P<words>{self._WORD}(?:\s+{self._WORD}){{0,2}})\s+University(?!\w)"
            ),
            re.compile(
                rf"(?<!\w)(?:Universiteit|Université|Hogeschool|Institute)\s+"
                rf"(?P<words>{self._WORD}(?:\s+{self._WORD}){{0,2}})",
                re.IGNORECASE,
            ),
        )

    def analyze(
        self,
        text: str,
        entities: list[str],
        nlp_artifacts: Any = None,
        regex_flags: Any = None,
    ) -> list[RecognizerResult]:
        """Return longest list or pattern matches with original-text offsets."""
        if "UNIVERSITY" not in entities:
            return []

        results = self._listed_matches(text)
        results.extend(self._pattern_matches(text))
        return _longest_results(results)

    def _listed_matches(self, text: str) -> list[RecognizerResult]:
        """Find whole-name, case-insensitive matches from the institution list."""
        if self._term_pattern is None:
            return []
        return [
            RecognizerResult("UNIVERSITY", match.start(), match.end(), 0.7)
            for match in self._term_pattern.finditer(text)
        ]

    def _pattern_matches(self, text: str) -> list[RecognizerResult]:
        """Find configured forms whose institution names are capitalized."""
        results: list[RecognizerResult] = []
        for pattern_index, pattern in enumerate(self._name_patterns):
            for match in pattern.finditer(text):
                words = self._capitalized_prefix(match.group("words"))
                if words:
                    if (
                        pattern_index == 1
                        and words != match.group("words")
                    ):
                        continue
                    if pattern_index == 1:
                        start = match.start()
                        end = match.end()
                    elif pattern_index == 0:
                        start = match.start()
                        end = match.start("words") + len(words)
                    else:
                        start = match.start()
                        end = match.start("words") + len(words)
                    results.append(
                        RecognizerResult(
                            "UNIVERSITY",
                            start,
                            end,
                            0.6,
                        )
                    )
        return results

    @staticmethod
    def _capitalized_prefix(value: str) -> str:
        """Return the leading sequence of capitalized words, up to three."""
        accepted: list[str] = []
        for word in value.split()[:3]:
            if not word[0].isupper() or (len(word) > 1 and not word[1:].islower()):
                break
            accepted.append(word)
        return " ".join(accepted)


UNIVERSITY_RECOGNIZER = UniversityRecognizer(_load_terms("universities.txt"))


def _has_job_prefix(text: str, start: int) -> bool:
    """Check for an approved phrase immediately before a job title."""
    prefix = text[:start]
    return re.search(
        r"(?<!\w)(?:I am|I'm|as an|as a|works as)\s+$",
        prefix,
        re.IGNORECASE,
    ) is not None


def _has_job_suffix(text: str, end: int) -> bool:
    """Check for an organization introduced by at or an at-sign."""
    suffix = text[end:]
    return re.match(r"(?:\s+at\s+\w+|\s*@\s*\w+)", suffix, re.IGNORECASE) is not None


def _is_standalone_line(text: str, start: int, end: int) -> bool:
    """Check whether a title is the only non-whitespace content on its line."""
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    if line_end < 0:
        line_end = len(text)
    return not text[line_start:start].strip() and not text[end:line_end].strip()


def _job_score(text: str, result: RecognizerResult) -> float:
    """Apply contextual score bonuses while keeping scores at or below one."""
    bonuses = (
        _has_job_prefix(text, result.start),
        _has_job_suffix(text, result.end),
        _is_standalone_line(text, result.start, result.end),
    )
    return min(result.score + 0.2 * sum(bonuses), 1.0)


def _longest_job_matches(results: list[RecognizerResult]) -> list[RecognizerResult]:
    """Discard a title match when a longer title contains the same span."""
    return _longest_results(results)


def _longest_results(results: list[RecognizerResult]) -> list[RecognizerResult]:
    """Keep non-overlapping matches, preferring longer spans and higher scores."""
    selected: list[RecognizerResult] = []
    for result in sorted(
        results,
        key=lambda item: (-(item.end - item.start), -item.score, item.start),
    ):
        if not any(
            result.start < other.end and other.start < result.end
            for other in selected
        ):
            selected.append(result)
    return sorted(selected, key=lambda item: (item.start, item.end))


def _entity_from_span(
    text: str, entity_type: str, start: int, end: int, confidence: float
) -> Entity:
    """Build an entity while retaining the detected source offsets."""
    return Entity(
        entity_type=entity_type,
        replacement="",
        start=start,
        end=end,
        confidence=confidence,
        original_value=text[start:end],
    )


def detect_gazetteer_entities(text: str) -> list[Entity]:
    """Find gazetteer phrases and return exact spans in the original text."""
    job_results = _longest_job_matches(
        JOB_RECOGNIZER.analyze(text, entities=["JOB"])
    )
    entities = [
        _entity_from_span(
            text,
            "JOB",
            result.start,
            result.end,
            result.score,
        )
        for result in job_results
    ]
    entities.extend(
        _entity_from_span(
            text,
            "UNIVERSITY",
            result.start,
            result.end,
            result.score,
        )
        for result in UNIVERSITY_RECOGNIZER.analyze(text, entities=["UNIVERSITY"])
    )

    return sorted(entities, key=lambda entity: (entity.start, entity.end))
