"""
AnnotationVersion Aggregate - Versioned annotation storage.

Manages a collection of annotations for a specific source and version.
Supports draft workflow with finalization to immutable versions.

State machine: draft → finalized
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Any

from ..value_objects import (
    AnnotationState,
    VersionMetadata,
    EntityTuple,
)
from ..exceptions import (
    InvalidStateTransition,
    ValidationError,
    BusinessRuleViolation,
)


@dataclass
class Annotation:
    """
    Single annotation record for a sentence.
    
    Contains the sentence text and identified entities.
    """
    line: int
    text: str
    entities: list[EntityTuple] = field(default_factory=list)
    
    def __post_init__(self):
        """Validate annotation on creation."""
        if self.line < 1:
            raise ValidationError(
                f"Line number must be positive, got {self.line}",
                field="line",
                value=self.line
            )
        
        # Validate all entities against text
        for entity in self.entities:
            entity.validate_against_text(self.text)
    
    def add_entity(self, start: int, end: int, label: str) -> None:
        """
        Add an entity to this annotation.
        
        Args:
            start: Start character offset
            end: End character offset
            label: Entity label (code)
        """
        entity = EntityTuple(start=start, end=end, label=label)
        entity.validate_against_text(self.text)
        self.entities.append(entity)
    
    def remove_entity(self, start: int, end: int, label: str) -> bool:
        """
        Remove an entity from this annotation.
        
        Returns:
            True if entity was found and removed
        """
        for i, entity in enumerate(self.entities):
            if entity.start == start and entity.end == end and entity.label == label:
                self.entities.pop(i)
                return True
        return False
    
    def clear_entities(self) -> None:
        """Remove all entities from this annotation."""
        self.entities = []
    
    def to_dict(self) -> dict:
        """Serialize to dictionary for JSONL storage."""
        return {
            "line": self.line,
            "text": self.text,
            "entities": [e.to_tuple() for e in self.entities]
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "Annotation":
        """Deserialize from dictionary."""
        entities = [
            EntityTuple.from_list(e) if isinstance(e, list) else EntityTuple.from_tuple(e)
            for e in data.get("entities", [])
        ]
        return cls(
            line=data["line"],
            text=data["text"],
            entities=entities
        )


@dataclass
class AnnotationVersion:
    """
    Versioned collection of annotations.
    
    Represents a specific version of annotations from a source
    (e.g., manual/v1, spacy-base/run1).
    
    State Machine:
        draft → finalized
    
    Business Rules:
        - draft: Can add/update/delete annotations
        - finalized: Immutable, no modifications allowed
    """
    
    source: str
    version: str
    state: AnnotationState = AnnotationState.DRAFT
    annotations: dict[int, Annotation] = field(default_factory=dict)  # line -> annotation
    metadata: Optional[VersionMetadata] = None
    created_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        """Validate version on creation."""
        if not self.source or not self.source.strip():
            raise ValidationError("Source cannot be empty", field="source")
        if not self.version or not self.version.strip():
            raise ValidationError("Version cannot be empty", field="version")
    
    @property
    def is_draft(self) -> bool:
        """Check if this is a draft version."""
        return self.state == AnnotationState.DRAFT
    
    @property
    def is_finalized(self) -> bool:
        """Check if this version is finalized."""
        return self.state == AnnotationState.FINALIZED
    
    @property
    def annotation_count(self) -> int:
        """Get number of annotated sentences."""
        return len(self.annotations)
    
    @property
    def entity_count(self) -> int:
        """Get total number of entities across all annotations."""
        return sum(len(ann.entities) for ann in self.annotations.values())
    
    # ============================================================
    # State Transitions
    # ============================================================
    
    def finalize(self, new_version: Optional[str] = None) -> "AnnotationVersion":
        """
        Finalize this draft version.
        
        Creates a new finalized version (immutable).
        
        Args:
            new_version: Version name for finalized version (e.g., "v1")
                        If None, uses current version name
        
        Returns:
            New finalized AnnotationVersion
            
        Raises:
            InvalidStateTransition: If already finalized
        """
        if self.state == AnnotationState.FINALIZED:
            raise InvalidStateTransition(
                "Version is already finalized",
                current_state=self.state.value,
                target_state=AnnotationState.FINALIZED.value,
                allowed_transitions=[]
            )
        
        version_name = new_version or self.version
        
        # Create metadata for finalized version
        metadata = VersionMetadata(
            source=self.source,
            version=version_name,
            created_at=datetime.now(),
            state=AnnotationState.FINALIZED,
            stats={
                "annotation_count": self.annotation_count,
                "entity_count": self.entity_count,
            }
        )
        
        # Create new finalized version
        return AnnotationVersion(
            source=self.source,
            version=version_name,
            state=AnnotationState.FINALIZED,
            annotations=dict(self.annotations),  # Copy annotations
            metadata=metadata,
            created_at=datetime.now(),
        )
    
    # ============================================================
    # Annotation Management
    # ============================================================
    
    def add_annotation(self, annotation: Annotation) -> None:
        """
        Add or update an annotation.
        
        Args:
            annotation: Annotation to add
            
        Raises:
            InvalidStateTransition: If version is finalized
        """
        self._ensure_mutable()
        self.annotations[annotation.line] = annotation
    
    def get_annotation(self, line: int) -> Optional[Annotation]:
        """
        Get annotation for a specific line.
        
        Args:
            line: Line number (1-indexed)
            
        Returns:
            Annotation if exists, None otherwise
        """
        return self.annotations.get(line)
    
    def remove_annotation(self, line: int) -> bool:
        """
        Remove annotation for a specific line.
        
        Args:
            line: Line number
            
        Returns:
            True if annotation was found and removed
            
        Raises:
            InvalidStateTransition: If version is finalized
        """
        self._ensure_mutable()
        
        if line in self.annotations:
            del self.annotations[line]
            return True
        return False
    
    def has_annotation(self, line: int) -> bool:
        """Check if line has an annotation."""
        return line in self.annotations
    
    def get_annotated_lines(self) -> list[int]:
        """Get list of line numbers that have annotations."""
        return sorted(self.annotations.keys())
    
    def iter_annotations(self):
        """
        Iterate over annotations in line order.
        
        Yields:
            Annotation objects
        """
        for line in sorted(self.annotations.keys()):
            yield self.annotations[line]
    
    # ============================================================
    # Serialization
    # ============================================================
    
    def get_metadata_dict(self) -> dict[str, Any]:
        """Get metadata for JSONL header."""
        if self.metadata:
            return self.metadata.to_dict()
        
        return {
            "source": self.source,
            "version": self.version,
            "state": self.state.value,
            "created_at": self.created_at.isoformat(),
            "stats": {
                "annotation_count": self.annotation_count,
                "entity_count": self.entity_count,
            }
        }
    
    def get_annotations_list(self) -> list[dict]:
        """Get annotations as list of dicts for JSONL storage."""
        return [ann.to_dict() for ann in self.iter_annotations()]
    
    @classmethod
    def from_jsonl_data(
        cls, 
        metadata: dict, 
        records: list[dict]
    ) -> "AnnotationVersion":
        """
        Create from JSONL data (metadata header + records).
        
        Args:
            metadata: Metadata from _meta header
            records: List of annotation records
        """
        annotations = {}
        for record in records:
            ann = Annotation.from_dict(record)
            annotations[ann.line] = ann
        
        version_metadata = VersionMetadata.from_dict(metadata) if metadata.get("created_at") else None
        
        return cls(
            source=metadata["source"],
            version=metadata["version"],
            state=AnnotationState(metadata.get("state", "draft")),
            annotations=annotations,
            metadata=version_metadata,
            created_at=datetime.fromisoformat(metadata["created_at"]) if metadata.get("created_at") else datetime.now(),
        )
    
    # ============================================================
    # Private Methods
    # ============================================================
    
    def _ensure_mutable(self) -> None:
        """Ensure version is mutable (draft state)."""
        if self.state == AnnotationState.FINALIZED:
            raise InvalidStateTransition(
                "Cannot modify finalized version",
                current_state=self.state.value,
                target_state=None,
                allowed_transitions=[]
            )
