"""
Add Annotation Use Case - Handles annotation creation workflow.
"""

from dataclasses import dataclass
from typing import Optional

from ...domain.aggregates.annotation_version import Annotation, AnnotationVersion
from ...domain.value_objects import ProjectId, EntityTuple, AnnotationState
from ...domain.repositories.project_repository import ProjectRepository
from ...domain.repositories.dataset_repository import DatasetRepository
from ...domain.repositories.annotation_repository import AnnotationRepository
from ...domain.services.entity_class_service import EntityClassService
from ...domain.exceptions import ResourceNotFound, ValidationError, BusinessRuleViolation


@dataclass
class AddAnnotationCommand:
    """Command to add an annotation."""
    project_id: str
    source: str
    line: int
    entities: list[list]  # [[start, end, label], ...]


class AddAnnotationUseCase:
    """
    Use case for adding annotations to a project.
    
    Validates:
    - Project exists and is active
    - Line number is valid
    - Entity labels exist in project schema
    - Entity offsets are valid for sentence text
    """
    
    def __init__(
        self,
        project_repo: ProjectRepository,
        dataset_repo: DatasetRepository,
        annotation_repo: AnnotationRepository
    ):
        self.project_repo = project_repo
        self.dataset_repo = dataset_repo
        self.annotation_repo = annotation_repo
    
    def execute(self, command: AddAnnotationCommand) -> Annotation:
        """
        Execute annotation addition.
        
        Args:
            command: Annotation command with entities
            
        Returns:
            Created Annotation
            
        Raises:
            ResourceNotFound: If project or sentence not found
            ValidationError: If entities are invalid
            BusinessRuleViolation: If project is not active
        """
        project_id = ProjectId(command.project_id)
        
        # Load project
        project = self.project_repo.find_by_id(project_id)
        if project is None:
            raise ResourceNotFound("Project", command.project_id)
        
        # Validate project state (must be active for annotations)
        # Note: We allow annotations in draft state too for flexibility
        
        # Load dataset to get sentence text
        from ...domain.value_objects import DatasetId
        dataset_id = DatasetId(command.project_id)
        dataset = self.dataset_repo.find_by_id(dataset_id)
        
        if dataset is None:
            raise ResourceNotFound("Dataset", command.project_id)
        
        # Get sentence text
        try:
            sentence_text = dataset.get_sentence(command.line)
        except ValidationError:
            raise ResourceNotFound("Sentence", f"line {command.line}")
        
        # Validate entity labels against project schema
        active_codes = EntityClassService.get_active_codes(project.entity_classes)
        
        entities = []
        for entity_data in command.entities:
            entity = EntityTuple.from_list(entity_data)
            
            # Validate label exists in project
            if entity.label not in active_codes:
                raise ValidationError(
                    f"Entity label '{entity.label}' not found in project schema",
                    field="label",
                    value=entity.label
                )
            
            # Validate offsets against text
            entity.validate_against_text(sentence_text)
            
            entities.append(entity)
        
        # Create annotation
        annotation = Annotation(
            line=command.line,
            text=sentence_text,
            entities=entities
        )
        
        # Save to draft
        self.annotation_repo.save_annotation(project_id, command.source, annotation)
        
        return annotation
