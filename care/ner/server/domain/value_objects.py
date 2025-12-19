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


# ============================================================
# SpaCy Format Value Objects
# ============================================================

@dataclass(frozen=True)
class SpacyExample:
    """
    Single training example in SpaCy format.
    
    Represents one annotated sentence with entities.
    """
    text: str
    entities: tuple  # Immutable list of (start, end, label)
    line: Optional[int] = None  # Original line number for reference
    
    def to_dict(self) -> dict:
        """Serialize to SpaCy-compatible dictionary."""
        result = {
            "text": self.text,
            "entities": [list(e) for e in self.entities]
        }
        if self.line is not None:
            result["_line"] = self.line
        return result
    
    @classmethod
    def from_dict(cls, data: dict) -> "SpacyExample":
        """Deserialize from dictionary."""
        entities = tuple(
            tuple(e) for e in data.get("entities", [])
        )
        return cls(
            text=data["text"],
            entities=entities,
            line=data.get("_line")
        )


import json as _json

@dataclass(frozen=True)
class SpacyFormat:
    """
    SpaCy training data format.
    
    Contains examples and metadata for ML training.
    Supports round-trip serialization (to_json/from_json).
    """
    examples: tuple  # Tuple of SpacyExample
    meta: dict = field(default_factory=dict)
    
    @property
    def example_count(self) -> int:
        """Get number of examples."""
        return len(self.examples)
    
    @property
    def entity_count(self) -> int:
        """Get total number of entities across all examples."""
        return sum(len(ex.entities) for ex in self.examples)
    
    def to_dict(self) -> dict:
        """Serialize to dictionary."""
        return {
            "examples": [ex.to_dict() for ex in self.examples],
            "meta": dict(self.meta)
        }
    
    def to_json(self, pretty: bool = False) -> str:
        """Serialize to JSON string."""
        data = self.to_dict()
        if pretty:
            return _json.dumps(data, ensure_ascii=False, indent=2)
        return _json.dumps(data, ensure_ascii=False)
    
    @classmethod
    def from_dict(cls, data: dict) -> "SpacyFormat":
        """Deserialize from dictionary."""
        examples = tuple(
            SpacyExample.from_dict(ex) 
            for ex in data.get("examples", [])
        )
        return cls(examples=examples, meta=data.get("meta", {}))
    
    @classmethod
    def from_json(cls, json_str: str) -> "SpacyFormat":
        """Parse from JSON string (round-trip support)."""
        data = _json.loads(json_str)
        return cls.from_dict(data)
    
    @classmethod
    def empty(cls) -> "SpacyFormat":
        """Create an empty SpaCy format."""
        return cls(examples=(), meta={})


# ============================================================
# Manifest Value Objects
# ============================================================

@dataclass(frozen=True)
class SourceMetadata:
    """Metadata for a single annotation source."""
    source: str
    versions: tuple  # Immutable list of version names
    latest: Optional[str]
    has_draft: bool
    
    def to_dict(self) -> dict:
        """Serialize to dictionary."""
        return {
            "source": self.source,
            "versions": list(self.versions),
            "latest": self.latest,
            "has_draft": self.has_draft,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "SourceMetadata":
        """Deserialize from dictionary."""
        return cls(
            source=data["source"],
            versions=tuple(data.get("versions", [])),
            latest=data.get("latest"),
            has_draft=data.get("has_draft", False),
        )


@dataclass(frozen=True)
class Manifest:
    """
    Version registry for a project's annotation sources.
    
    The manifest is a derived artifact that can be regenerated
    from JSONL headers at any time.
    """
    sources: tuple  # Tuple of SourceMetadata
    updated_at: datetime = field(default_factory=datetime.now)
    
    def get_source(self, source_name: str) -> Optional["SourceMetadata"]:
        """Get metadata for a specific source."""
        for source in self.sources:
            if source.source == source_name:
                return source
        return None
    
    def list_sources(self) -> list[str]:
        """Get list of all source names."""
        return [s.source for s in self.sources]
    
    def to_dict(self) -> dict:
        """Serialize to dictionary for JSON storage."""
        return {
            "sources": {s.source: s.to_dict() for s in self.sources},
            "updated_at": self.updated_at.isoformat(),
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "Manifest":
        """Deserialize from dictionary."""
        sources_data = data.get("sources", {})
        sources = tuple(
            SourceMetadata(
                source=name,
                versions=tuple(meta.get("versions", [])),
                latest=meta.get("latest"),
                has_draft=meta.get("has_draft", False),
            )
            for name, meta in sources_data.items()
        )
        
        updated_at = datetime.now()
        if data.get("updated_at"):
            try:
                updated_at = datetime.fromisoformat(data["updated_at"])
            except (ValueError, TypeError):
                pass
        
        return cls(sources=sources, updated_at=updated_at)
    
    @classmethod
    def empty(cls) -> "Manifest":
        """Create an empty manifest."""
        return cls(sources=())
