"""
Project Repository Interface - Port for project persistence.
"""

from abc import ABC, abstractmethod
from typing import Optional

from ..aggregates.project import Project
from ..value_objects import ProjectId


class ProjectRepository(ABC):
    """
    Abstract repository interface for Project aggregate.
    
    Implementations should handle:
    - Saving project.json with atomic writes
    - Loading project from filesystem
    - Listing all projects
    """
    
    @abstractmethod
    def save(self, project: Project) -> None:
        """
        Save project to storage.
        
        Args:
            project: Project to save
        """
        pass
    
    @abstractmethod
    def find_by_id(self, project_id: ProjectId) -> Optional[Project]:
        """
        Find project by ID.
        
        Args:
            project_id: Project identifier
            
        Returns:
            Project if found, None otherwise
        """
        pass
    
    @abstractmethod
    def find_by_name(self, name: str) -> Optional[Project]:
        """
        Find project by name.
        
        Args:
            name: Project name
            
        Returns:
            Project if found, None otherwise
        """
        pass
    
    @abstractmethod
    def list_all(self) -> list[Project]:
        """
        List all projects.
        
        Returns:
            List of all projects
        """
        pass
    
    @abstractmethod
    def delete(self, project_id: ProjectId) -> bool:
        """
        Delete project.
        
        Args:
            project_id: Project identifier
            
        Returns:
            True if deleted, False if not found
        """
        pass
    
    @abstractmethod
    def exists(self, project_id: ProjectId) -> bool:
        """
        Check if project exists.
        
        Args:
            project_id: Project identifier
            
        Returns:
            True if exists
        """
        pass
