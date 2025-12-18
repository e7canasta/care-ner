"""Domain models for NER annotations."""

from pydantic import BaseModel, Field, field_validator


class Entity(BaseModel):
    """
    Entity annotation (start, end, label).

    Represents a single NER entity span within a sentence.
    Immutable and validated at runtime via Pydantic.

    Attributes:
        start: Start character index (inclusive, >= 0)
        end: End character index (exclusive, must be > start)
        label: Entity class label (e.g., "PER", "ORG", "LOC")

    Examples:
        >>> entity = Entity(start=0, end=4, label="PER")
        >>> entity.start
        0
        >>> entity.label
        'PER'

        >>> # Validation ensures end > start
        >>> Entity(start=5, end=5, label="PER")
        Traceback (most recent call last):
            ...
        ValueError: end (5) must be greater than start (5)
    """

    start: int = Field(..., ge=0, description="Start character index (inclusive)")
    end: int = Field(..., gt=0, description="End character index (exclusive)")
    label: str = Field(..., min_length=1, description="Entity class label")

    @field_validator('end')
    @classmethod
    def end_must_be_greater_than_start(cls, v: int, info) -> int:
        """Validate that end > start."""
        if 'start' in info.data and v <= info.data['start']:
            raise ValueError(f"end ({v}) must be greater than start ({info.data['start']})")
        return v

    class Config:
        frozen = True  # Immutable
        extra = 'forbid'  # Fail on unknown fields

