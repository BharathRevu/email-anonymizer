"""Test the pipeline against every provided email fixture."""

from pathlib import Path

import pytest

from app.pipeline import anonymize
from app.schemas import AnonymizeRequest


DATA_DIR = Path(__file__).parent / "data"


def _fixture_pairs() -> list[tuple[Path, Path]]:
    pairs = []
    for input_path in sorted(DATA_DIR.glob("email_*_input.txt")):
        expected_path = input_path.with_name(
            input_path.name.replace("_input.txt", "_expected.txt")
        )
        pairs.append((input_path, expected_path))
    return pairs


@pytest.mark.parametrize(
    ("input_path", "expected_path"),
    _fixture_pairs(),
    ids=lambda path: path.stem if isinstance(path, Path) else None,
)
def test_pipeline_matches_provided_email(input_path: Path, expected_path: Path) -> None:
    """Anonymize each fixture exactly as its expected text specifies."""
    input_text = input_path.read_text(encoding="utf-8")
    expected_text = expected_path.read_text(encoding="utf-8")

    response = anonymize(AnonymizeRequest(text=input_text))
    assert response.anonymized_text == expected_text
