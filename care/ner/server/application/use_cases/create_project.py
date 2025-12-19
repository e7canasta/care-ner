"""
Create Project Use Case - Handles project creation workflow.
"""

from dataclasses import dataclass
from typing import Optional

from ...domain.aggregates.project import Project
from ...domain.aggregates.dataset import Dataset
from ...domain.value_objects import ProjectId, DatasetId, EntityClass
from ...domain.repositories.project_repository import ProjectRepository
from ...domain.repositories.dataset_repository import DatasetRepository
from ...domain.exceptions import DuplicateResource, ValidationError


@dataclass
class CreateProjectCommand:
    """Command to create a new project."""
    name: str
    entity_classes: list[dict]
    description: Optional[str] = None
    sentences: Optional[list[str]] = None  # Optional initial sentences


class CreateProjectUseCase:
    """
    Use case for creating a new NER annotation project.
    
    Creates:
    - Project with entity classes
    - Dataset with optional initial sentences
    - Directory structure on filesystem
    """
    
    def __init__(
        self, 
        project_repo: ProjectRepository,
        dataset_repo: DatasetRepository
    ):
        self.project_repo = project_repo
        self.dataset_repo = dataset_repo
    
    def execute(self, command: CreateProjectCommand) -> Project:
        """
        Execute project creation.
        
        Args:
            command: Creation command with project details
            
        Returns:
            Created Project
            
        Raises:
            DuplicateResource: If project name already exists
            ValidationError: If entity classes are invalid
        """
        # Check for duplicate name
        existing = self.project_repo.find_by_name(command.name)
        if existing:
            raise DuplicateResource("Project", command.name)
        
        # Parse entity classes
        entity_classes = [
            EntityClass.from_dict(ec) for ec in command.entity_classes
        ]
        
        # Generate IDs
        project_id = ProjectId.generate()
        
        # Create project
        project = Project(
            id=project_id,
            name=command.name,
            entity_classes=entity_classes,
            description=command.description,
        )
        
        # Create dataset if sentences provided
        if command.sentences:
            dataset = Dataset(
                id=DatasetId(str(project_id)),  # Use same ID for simplicity
                name=f"{command.name}-dataset",
            )
            dataset.append_sentences(command.sentences)
            
            # Link dataset to project
            project.link_dataset("sentences.txt")
            
            # Save dataset
            self.dataset_repo.save(dataset)
        
        # Save project
        self.project_repo.save(project)
        
        return project
