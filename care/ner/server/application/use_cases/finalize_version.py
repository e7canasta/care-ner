"""
Finalize Version Use Case - Handles draft finalization workflow.
"""

from dataclasses import dataclass
from typing import Optional

from ...domain.aggregates.annotation_version import AnnotationVersion
from ...domain.value_objects import ProjectId
from ...domain.repositories.project_repository import ProjectRepository
from ...domain.repositories.annotation_repository import AnnotationRepository
from ...domain.exceptions import ResourceNotFound, BusinessRuleViolation


@dataclass
class FinalizeVersionCommand:
    """Command to finalize a draft version."""
    project_id: str
    source: str
    version_name: Optional[str] = None  # Auto-generated if None


class FinalizeVersionUseCase:
    """
    Use case for finalizing annotation draft versions.
    
    Converts draft.jsonl → v{N}.jsonl (immutable)
    Updates latest symlink
    Removes draft file
    """
    
    def __init__(
        self,
        project_repo: ProjectRepository,
        annotation_repo: AnnotationRepository
    ):
        self.project_repo = project_repo
        self.annotation_repo = annotation_repo
    
    def execute(self, command: FinalizeVersionCommand) -> AnnotationVersion:
        """
        Execute draft finalization.
        
        Args:
            command: Finalization command
            
        Returns:
            Finalized AnnotationVersion
            
        Raises:
            ResourceNotFound: If project or draft not found
            BusinessRuleViolation: If draft is empty
        """
        project_id = ProjectId(command.project_id)
        
        # Verify project exists
        project = self.project_repo.find_by_id(project_id)
        if project is None:
            raise ResourceNotFound("Project", command.project_id)
        
        # Check draft exists
        draft = self.annotation_repo.find_draft(project_id, command.source)
        if draft is None:
            raise ResourceNotFound("Draft", f"{command.source}/draft")
        
        # Validate draft has annotations
        if draft.annotation_count == 0:
            raise BusinessRuleViolation(
                "Cannot finalize empty draft",
                rule="draft_must_have_annotations"
            )
        
        # Finalize version
        finalized = self.annotation_repo.finalize_version(
            project_id,
            command.source,
            command.version_name
        )
        
        return finalized
