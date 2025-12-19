"""
Project Aggregate Root - Core domain entity for NER annotation projects.

The Project is the aggregate root that owns:
- Entity classes (schema definition)
- Annotations (via references)
- Dataset reference

State machine: draft → active → archived
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from ..value_objects import (
    ProjectId,
    ProjectState,
    EntityClass,
    EntityState,
)
from ..exceptions import (
    InvalidStateTransition,
    BusinessRuleViolation,
    DuplicateResource,
    ValidationError,
)
from ..services.entity_class_service import EntityClassService


@dataclass
class Project:
    """
    Project aggregate root.
    
    Manages the lifecycle of an NER annotation project including
    entity class schema and state transitions.
    
    State Machine:
        draft → active → archived
        archived → draft (reopen, edge case)
    
    Business Rules:
        - draft: Can add/edit/delete entity classes
        - active: Can only ADD entity classes (append-only)
        - archived: Read-only, no modifications allowed
    """
    
    id: ProjectId
    name: str
    state: ProjectState = ProjectState.DRAFT
    entity_classes: list[EntityClass] = field(default_factory=list)
    dataset_ref: Optional[str] = None
    description: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        """Validate project on creation."""
        if not self.name or not self.name.strip():
            raise ValidationError("Project name cannot be empty", field="name")
        
        # Validate entity class uniqueness
        if self.entity_classes:
            EntityClassService.validate_uniqueness(self.entity_classes)
    
    # ============================================================
    # State Transitions
    # ============================================================
    
    def activate(self) -> None:
        """
        Transition project from draft to active state.
        
        Preconditions:
            - Must be in draft state
            - Must have at least one entity class
            
        Raises:
            InvalidStateTransition: If not in draft state
            BusinessRuleViolation: If no entity classes defined
        """
        if self.state != ProjectState.DRAFT:
            raise InvalidStateTransition(
                f"Cannot activate project from {self.state.value} state",
                current_state=self.state.value,
                target_state=ProjectState.ACTIVE.value,
                allowed_transitions=["draft → active"]
            )
        
        if not self.entity_classes:
            raise BusinessRuleViolation(
                "Cannot activate project without entity classes",
                rule="project_activation_requires_entity_classes"
            )
        
        self.state = ProjectState.ACTIVE
        self._touch()
    
    def archive(self) -> None:
        """
        Transition project to archived state.
        
        Preconditions:
            - Must be in active state
            
        Raises:
            InvalidStateTransition: If not in active state
        """
        if self.state != ProjectState.ACTIVE:
            raise InvalidStateTransition(
                f"Cannot archive project from {self.state.value} state",
                current_state=self.state.value,
                target_state=ProjectState.ARCHIVED.value,
                allowed_transitions=["active → archived"]
            )
        
        self.state = ProjectState.ARCHIVED
        self._touch()
    
    def reopen(self) -> None:
        """
        Reopen archived project (edge case for corrections).
        
        Preconditions:
            - Must be in archived state
            
        Raises:
            InvalidStateTransition: If not in archived state
        """
        if self.state != ProjectState.ARCHIVED:
            raise InvalidStateTransition(
                f"Cannot reopen project from {self.state.value} state",
                current_state=self.state.value,
                target_state=ProjectState.DRAFT.value,
                allowed_transitions=["archived → draft"]
            )
        
        self.state = ProjectState.DRAFT
        self._touch()
    
    # ============================================================
    # Entity Class Management
    # ============================================================
    
    def add_entity_class(self, entity_class: EntityClass) -> None:
        """
        Add a new entity class to the project.
        
        Allowed in: draft, active states
        Not allowed in: archived state
        
        Args:
            entity_class: Entity class to add
            
        Raises:
            InvalidStateTransition: If project is archived
            DuplicateResource: If code already exists
        """
        if self.state == ProjectState.ARCHIVED:
            raise InvalidStateTransition(
                "Cannot modify archived project",
                current_state=self.state.value,
                target_state=None,
                allowed_transitions=[]
            )
        
        # Check for duplicate code
        EntityClassService.can_add_entity_class(self.entity_classes, entity_class)
        
        self.entity_classes.append(entity_class)
        self._touch()
    
    def update_entity_class(self, code: str, updated: EntityClass) -> None:
        """
        Update an existing entity class.
        
        Allowed in: draft state only
        
        Args:
            code: Code of entity class to update
            updated: New entity class data
            
        Raises:
            InvalidStateTransition: If not in draft state
            ValidationError: If entity class not found
        """
        if self.state != ProjectState.DRAFT:
            raise InvalidStateTransition(
                f"Cannot edit entity classes in {self.state.value} state",
                current_state=self.state.value,
                target_state=None,
                allowed_transitions=["Only allowed in draft state"]
            )
        
        # Find and replace
        for i, ec in enumerate(self.entity_classes):
            if ec.code == code:
                # If code changed, check for duplicates
                if updated.code != code:
                    EntityClassService.can_add_entity_class(
                        [e for e in self.entity_classes if e.code != code],
                        updated
                    )
                self.entity_classes[i] = updated
                self._touch()
                return
        
        raise ValidationError(
            f"Entity class not found: {code}",
            field="code",
            value=code
        )
    
    def remove_entity_class(self, code: str) -> None:
        """
        Remove an entity class from the project.
        
        Allowed in: draft state only
        
        Args:
            code: Code of entity class to remove
            
        Raises:
            InvalidStateTransition: If not in draft state
            ValidationError: If entity class not found
        """
        if self.state != ProjectState.DRAFT:
            raise InvalidStateTransition(
                f"Cannot delete entity classes in {self.state.value} state",
                current_state=self.state.value,
                target_state=None,
                allowed_transitions=["Only allowed in draft state"]
            )
        
        original_count = len(self.entity_classes)
        self.entity_classes = [ec for ec in self.entity_classes if ec.code != code]
        
        if len(self.entity_classes) == original_count:
            raise ValidationError(
                f"Entity class not found: {code}",
                field="code",
                value=code
            )
        
        self._touch()
    
    def deprecate_entity_class(self, code: str) -> None:
        """
        Soft-delete an entity class by marking it deprecated.
        
        Allowed in: draft, active states
        
        Args:
            code: Code of entity class to deprecate
            
        Raises:
            InvalidStateTransition: If project is archived
            ValidationError: If entity class not found
        """
        if self.state == ProjectState.ARCHIVED:
            raise InvalidStateTransition(
                "Cannot modify archived project",
                current_state=self.state.value,
                target_state=None,
                allowed_transitions=[]
            )
        
        self.entity_classes = EntityClassService.deprecate_by_code(
            self.entity_classes, code
        )
        self._touch()
    
    def get_entity_class(self, code: str) -> Optional[EntityClass]:
        """Get entity class by code."""
        return EntityClassService.find_by_code(self.entity_classes, code)
    
    def get_active_entity_classes(self) -> list[EntityClass]:
        """Get only active (non-deprecated) entity classes."""
        return [ec for ec in self.entity_classes if ec.state == EntityState.ACTIVE]
    
    # ============================================================
    # Dataset Management
    # ============================================================
    
    def link_dataset(self, dataset_ref: str) -> None:
        """
        Link a dataset to this project.
        
        Args:
            dataset_ref: Relative path to dataset
            
        Raises:
            InvalidStateTransition: If project is archived
        """
        if self.state == ProjectState.ARCHIVED:
            raise InvalidStateTransition(
                "Cannot modify archived project",
                current_state=self.state.value,
                target_state=None,
                allowed_transitions=[]
            )
        
        self.dataset_ref = dataset_ref
        self._touch()
    
    # ============================================================
    # Serialization
    # ============================================================
    
    def to_dict(self) -> dict:
        """Serialize project to dictionary for JSON storage."""
        return {
            "id": str(self.id),
            "name": self.name,
            "state": self.state.value,
            "entity_classes": [ec.to_dict() for ec in self.entity_classes],
            "dataset_ref": self.dataset_ref,
            "description": self.description,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "Project":
        """Deserialize project from dictionary."""
        return cls(
            id=ProjectId(data["id"]),
            name=data["name"],
            state=ProjectState(data["state"]),
            entity_classes=[
                EntityClass.from_dict(ec) for ec in data.get("entity_classes", [])
            ],
            dataset_ref=data.get("dataset_ref"),
            description=data.get("description"),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
        )
    
    # ============================================================
    # Private Methods
    # ============================================================
    
    def _touch(self) -> None:
        """Update the updated_at timestamp."""
        self.updated_at = datetime.now()
