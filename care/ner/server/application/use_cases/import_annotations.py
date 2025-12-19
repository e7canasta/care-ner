"""
Import Annotations Use Case - Handles ML annotation import workflow.

Orchestrates the import of ML-generated annotations into the system.
"""

from dataclasses import dataclass
from typing import Optional
from datetime import datetime

from ...domain.value_objects import ProjectId, AnnotationState, VersionMetadata
from ...domain.aggregates.annotation_version import AnnotationVersion, Annotation
from ...domain.repositories.project_repository import ProjectRepository
from ...domain.repositories.annotation_repository import AnnotationRepository
from ...domain.services.import_service import ImportService
from ...domain.exceptions import ResourceNotFound, ValidationError, BusinessRuleViolation


@dataclass
class ImportAnnotationsCommand:
    """Command for importing ML annotations."""
    project_id: str
    source: str
    content: str  # Raw JSONL content
    version_name: Optional[str] = None
    validate_schema: bool = True


@dataclass
class ImportResult:
    """Result of import operation."""
    source: str
    version: str
    annotation_count: int
    entity_count: int
    warnings: list[str]


class ImportAnnotationsUseCase:
    """
    Use case for importing ML-generated annotations.
    
    Workflow:
    1. Validate JSONL format
    2. Validate against project schema (optional)
    3. Create annotation version
    4. Persist to filesystem
    """
    
    def __init__(
        self,
        project_repo: ProjectRepository,
        annotation_repo: AnnotationRepository,
        import_service: Optional[ImportService] = None
    ):
        self.project_repo = project_repo
        self.annotation_repo = annotation_repo
        self.import_service = import_service or ImportService()
    
    def execute(self, command: ImportAnnotationsCommand) -> ImportResult:
        """
        Execute ML annotation import.
        
        Args:
            command: Import command with content and options
            
        Returns:
            ImportResult with statistics and warnings
            
        Raises:
            ResourceNotFound: If project not found
            ParseError: If JSONL format is invalid
            ValidationError: If schema validation fails critically
        """
        project_id = ProjectId(command.project_id)
        
        # Load project
        project = self.project_repo.find_by_id(project_id)
        if project is None:
            raise ResourceNotFound("Project", command.project_id)
        
        # Validate JSONL format
        metadata, records = self.import_service.validate_jsonl_format(command.content)
        
        # Validate against schema if requested
        warnings = []
        if command.validate_schema:
            warnings = self.import_service.validate_against_schema(
                records, 
                project.entity_classes
            )
        
        # Extract model metadata
        model_meta = self.import_service.extract_model_metadata(metadata)
        
        # Determine version name
        version_name = command.version_name
        if not version_name:
            # Generate from existing versions
            existing = self.annotation_repo.list_versions(project_id, command.source)
            version_name = f"v{len(existing) + 1}"
        
        # Create annotation version
        version_metadata = VersionMetadata(
            source=command.source,
            version=version_name,
            created_at=datetime.now(),
            state=AnnotationState.FINALIZED,
            model_name=model_meta.get("model_name"),
            model_version=model_meta.get("model_version"),
            parameters=model_meta.get("parameters"),
            stats={
                "annotation_count": len(records),
                "entity_count": sum(len(r["entities"]) for r in records),
            }
        )
        
        # Build annotations
        annotations = {}
        for record in records:
            from ...domain.value_objects import EntityTuple
            
            entities = [
                EntityTuple(start=e[0], end=e[1], label=e[2])
                for e in record["entities"]
            ]
            
            annotation = Annotation(
                line=record["line"],
                text=record["text"],
                entities=entities
            )
            annotations[annotation.line] = annotation
        
        # Create finalized version (ML imports are always finalized)
        version = AnnotationVersion(
            source=command.source,
            version=version_name,
            state=AnnotationState.FINALIZED,
            annotations=annotations,
            metadata=version_metadata,
            created_at=datetime.now(),
        )
        
        # Save to repository
        self.annotation_repo.save_version(project_id, version)
        
        return ImportResult(
            source=command.source,
            version=version_name,
            annotation_count=len(annotations),
            entity_count=sum(len(a.entities) for a in annotations.values()),
            warnings=warnings
        )
