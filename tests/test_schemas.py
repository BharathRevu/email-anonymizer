"""Test API data models."""

import pytest
from pydantic import ValidationError

from app.schemas import AnonymizeRequest, Entity


def test_anonymize_request_accepts_text_only() -> None:
    """Allow a request containing only the required text."""
    request = AnonymizeRequest(text="Hello")

    assert request.text == "Hello"
    assert request.subject is None
    assert request.options is None


def test_anonymize_request_rejects_missing_text() -> None:
    """Reject a request without the required text."""
    with pytest.raises(ValidationError):
        AnonymizeRequest()

    with pytest.raises(ValidationError):
        AnonymizeRequest(text="")


def test_entity_uses_entity_type_field() -> None:
    """Expose the entity label under the entity_type field."""
    entity = Entity(
        entity_type="PERSON",
        replacement="PERSON_1",
        start=0,
        end=4,
        confidence=0.9,
    )

    assert entity.model_dump()["entity_type"] == "PERSON"
