"""Shared detection result model."""

from dataclasses import dataclass


@dataclass
class Detection:
    """Represent a detected entity span and its confidence score."""

    entity_type: str
    start: int
    end: int
    score: float
    recognizer_name: str
    original_value: str | None = None

    @property
    def label(self) -> str:
        """Return the entity label."""
        return self.entity_type
