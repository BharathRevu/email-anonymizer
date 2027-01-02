"""Define request, response, and entity data models."""

from pydantic import BaseModel


class AnonymizeOptions(BaseModel):
    """Configure optional anonymization behavior."""

    cross_email_pseudonymization: bool = False
    include_original_values: bool = False


class AnonymizeRequest(BaseModel):
    """Represent a request to anonymize email content."""

    text: str
    subject: str | None = None
    sender: str | None = None
    timestamp: str | None = None
    options: AnonymizeOptions | None = None


class Entity(BaseModel):
    """Represent an entity detected in the original text."""

    entity_type: str
    replacement: str
    start: int
    end: int
    confidence: float
    original_value: str | None = None


class AnonymizeResponse(BaseModel):
    """Represent anonymized content and its processing metadata."""

    anonymized_text: str
    subject: str | None = None
    sender: str | None = None
    timestamp: str | None = None
    anonymized_subject: str | None = None
    anonymized_sender: str | None = None
    entities: list[Entity]
    config_version: str
    request_id: str
