"""Shared detection result model."""

from dataclasses import dataclass


@dataclass
class Detection:
    """Represent a detected entity span and its confidence score."""

    entity_type: str
    start: int
    end: int
    score: float
