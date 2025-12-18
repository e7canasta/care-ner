"""
Value Objects - Immutable domain primitives.

Value objects are identified by their attributes, not by identity.
They are immutable and can be freely shared.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
import re
import uuid

from .exceptions import ValidationError


# ============================================================
# Enums (State Machines)
# ============================================================

class ProjectState(str, Enum):
    """Project lifecycle states."""
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class DatasetState(str, Enum):
    """Dataset lifecycle states."""
    MUTABLE = "mutable"
    FROZEN = "frozen"


class AnnotationState(str, Enum):
    """Annotation version lifecycle states."""
    DRAFT = "draft"
    FINALIZED = "finalized"


class EntityState(str, Enum):
    """Entity class lifecycle states."""
    ACTIVE = "active"
    DEPRECATED = "deprecated"


# ============================================================
# Identity Value Objects
# ============================================================

@dataclass(frozen=True)
class ProjectId:
    """Unique project identifier."""
    value: str
    
    def __post_init__(self):
        if not self.value or not self.value.strip():
            raise ValidationError("Project ID cannot be empty", field="id")
    
    @classmethod
    def generate(cls) -> "ProjectId":
        """Generate a new unique project ID."""
        return cls(f"proj-{uuid.uuid4().hex[:12]}")
    
    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class DatasetId:
    """Unique dataset identifier."""
    value: str
    
    def __post_init__(self):
        if not self.value or not self.value.strip():
            raise ValidationError("Dataset ID cannot be empty", field="id")
    
    @classmethod
    def generate(cls) -> "DatasetId":
        """Generate a new unique dataset ID."""
        return cls(f"ds-{uuid.uuid4().hex[:12]}")
    
    def __str__(self) -> str:
        return self.value


# ============================================================
# Domain Value Objects
# ============================================================

@dataclass(frozen=True)
class EntityClass:
    """
    Entity class definition for NER annotation schema.
    
    Immutable once created. State can transition from active to deprecated.
    """
    code: str
    label: str
    color: str
    state: EntityState = EntityState.ACTIVE
    description: Optional[str] = None
    
    def __post_init__(self):
        # Validate code
        if not self.code or len(self.code) < 2:
            raise ValidationError(
                "Entity code must be at least 2 characters", 
                field="code", 
                value=self.code
            )
        if not re.match(r'^[A-Z][A-Z0-9_]*$', self.code):
            raise ValidationError(
                "Entity code must be uppercase alphanumeric starting with letter",
                field="code",
                value=self.code
            )
        
        # Validate label
        if not self.label or not self.label.strip():
            raise ValidationError("Entity label cannot be empty", field="label")
        
        # Validate color (hex format)
        if not re.match(r'^#[0-9A-Fa-f]{6}$', self.color):
            raise ValidationError(
                "Color must be hex format (#RRGGBB)",
                field="color",
                value=self.color
            )
    
    def deprecate(self) -> "EntityClass":
        """Create a deprecated copy of this entity class."""
        return EntityClass(
            code=self.code,
            label=self.label,
            color=self.color,
            state=EntityState.DEPRECATED,
            description=self.description
        )
    
    def to_dict(self) -> dict:
        """Serialize to dictionary."""
        result = {
            "code": self.code,
            "label": self.label,
            "color": self.color,
            "state": self.state.value
        }
        if self.description:
            result["description"] = self.description
        return result
    
    @classmethod
    def from_dict(cls, data: dict) -> "EntityClass":
        """Deserialize from dictionary."""
        return cls(
            code=data["code"],
            label=data["label"],
            color=data["color"],
            state=EntityState(data.get("state", "active")),
            description=data.get("description")
        )


@dataclass(frozen=True)
class EntityTuple:
    """
    Single entity annotation within a sentence.
    
    Represents a span of text identified as a named entity.
    """
    start: int
    end: int
    label: str
    
    def __post_init__(self):
        if self.start < 0:
            raise ValidationError(
                "Start offset cannot be negative",
                field="start",
                value=self.start
            )
        if self.end <= self.start:
            raise ValidationError(
                "End offset must be greater than start offset",
                field="end",
                value=self.end
            )
        if not self.label or not self.label.strip():
            raise ValidationError("Entity label cannot be empty", field="label")
    
    def validate_against_text(self, text: str) -> None:
        """Validate that offsets are within text bounds."""
        if self.start >= len(text):
            raise ValidationError(
                f"Start offset {self.start} exceeds text length {len(text)}",
                field="start",
                value=self.start
            )
        if self.end > len(text):
            raise ValidationError(
                f"End offset {self.end} exceeds text length {len(text)}",
                field="end",
                value=self.end
            )
    
    def extract_text(self, text: str) -> str:
        """Extract the entity text from the source sentence."""
        self.validate_against_text(text)
        return text[self.start:self.end]
    
    def to_tuple(self) -> tuple[int, int, str]:
        """Convert to SpaCy-compatible tuple format."""
        return (self.start, self.end, self.label)
    
    @classmethod
    def from_tuple(cls, data: tuple[int, int, str]) -> "EntityTuple":
        """Create from SpaCy-compatible tuple format."""
        return cls(start=data[0], end=data[1], label=data[2])
    
    @classmethod
    def from_list(cls, data: list) -> "EntityTuple":
        """Create from list format [start, end, label]."""
        if len(data) != 3:
            raise ValidationError(
                "Entity tuple must have exactly 3 elements [start, end, label]",
                field="entity",
                value=data
            )
        return cls(start=data[0], end=data[1], label=data[2])


@dataclass(frozen=True)
class VersionMetadata:
    """
    Metadata for an annotation version.
    
    Stored in JSONL header as _meta object.
    """
    source: str
    version: str
    created_at: datetime
    state: AnnotationState
    created_by: Optional[str] = None
    description: Optional[str] = None
    model_name: Optional[str] = None
    model_version: Optional[str] = None
    parameters: Optional[dict] = None
    stats: Optional[dict] = None
    
    def to_dict(self) -> dict:
        """Serialize to dictionary for JSONL header."""
        result = {
            "source": self.source,
            "version": self.version,
            "created_at": self.created_at.isoformat(),
            "state": self.state.value
        }
        if self.created_by:
            result["created_by"] = self.created_by
        if self.description:
            result["description"] = self.description
        if self.model_name:
            result["model_name"] = self.model_name
        if self.model_version:
            result["model_version"] = self.model_version
        if self.parameters:
            result["parameters"] = self.parameters
        if self.stats:
            result["stats"] = self.stats
        return result
    
    @classmethod
    def from_dict(cls, data: dict) -> "VersionMetadata":
        """Deserialize from dictionary."""
        return cls(
            source=data["source"],
            version=data["version"],
            created_at=datetime.fromisoformat(data["created_at"]),
            state=AnnotationState(data["state"]),
            created_by=data.get("created_by"),
            description=data.get("description"),
            model_name=data.get("model_name"),
            model_version=data.get("model_version"),
            parameters=data.get("parameters"),
            stats=data.get("stats")
        )
