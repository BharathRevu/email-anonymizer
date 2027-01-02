"""Test the pipeline against every provided email fixture."""

import json
from pathlib import Path
from typing import Any

import pytest

from app.pipeline import anonymize
from app.schemas import AnonymizeRequest
from tests.helpers import split_input_file


DATA_DIR = Path(__file__).parent / "data"
MANIFEST = json.loads((DATA_DIR / "manifest.json").read_text(encoding="utf-8"))
MANIFEST_BY_ID: dict[str, dict[str, Any]] = {
    record["id"]: record for record in MANIFEST
}


def _input_paths() -> list[Path]:
    return sorted(DATA_DIR.glob("email_*_input.txt"))


@pytest.mark.parametrize(
    "input_path",
    _input_paths(),
    ids=lambda path: path.stem,
)
def test_pipeline_matches_provided_email(input_path: Path) -> None:
    """Check each header/body fixture against expected text and entity spans."""
    input_text = input_path.read_text(encoding="utf-8")
    subject, sender, timestamp, body = split_input_file(input_text)
    record = MANIFEST_BY_ID[input_path.stem.replace("_input", "")]
    expected = record["expected"]

    assert body == record["input"]["body"]
    assert (subject, sender, timestamp) == (
        record["input"]["subject"],
        record["input"]["from"],
        record["input"]["timestamp"],
    )

    response = anonymize(
        AnonymizeRequest(
            text=body,
            subject=subject,
            sender=sender,
            timestamp=timestamp,
        )
    )

    actual_entities = [
        {
            "entity_type": entity.entity_type,
            "original": entity.original_value,
            "replacement": entity.replacement,
            "start": entity.start,
            "end": entity.end,
        }
        for entity in response.entities
    ]
    assert response.anonymized_text == expected["anonymized_text"]
    assert actual_entities == expected["entities"]
