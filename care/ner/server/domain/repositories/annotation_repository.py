"""
Annotation Repository Interface - Port for annotation persistence.
"""

from abc import ABC, abstractmethod
from typing import Optional

from ..aggregates.annotation_version import AnnotationVersion, Annotation
from ..value_objects import ProjectId


class AnnotationRepository(ABC):
    """
    Abstract repository interface for AnnotationVersion aggregate.
    
    Implementations should handle:
    - JSONL file operations with metadata headers
    - Draft and finalized version management
    - Symlink management for "latest" pointers
    """
    
    @abstractmethod
    def save_draft(self, project_id: ProjectId, version: AnnotationVersion) -> None:
        """
        Save draft annotation version.
        
        Args:
            project_id: Project identifier
            version: Draft version to save
        """
        pass
    
    @abstractmethod
    def save_annotation(
        self, 
        project_id: ProjectId, 
        source: str, 
        annotation: Annotation
    ) -> None:
        """
        Save single annotation to draft.
        
        Args:
            project_id: Project identifier
            source: Annotation source (e.g., "manual")
            annotation: Annotation to save
        """
        pass
    
    @abstractmethod
    def finalize_version(
        self, 
        project_id: ProjectId, 
        source: str,
        version_name: Optional[str] = None
    ) -> AnnotationVersion:
        """
        Finalize draft version.
        
        Args:
            project_id: Project identifier
            source: Annotation source
            version_name: Name for finalized version (auto-generated if None)
            
        Returns:
            Finalized AnnotationVersion
        """
        pass
    
    @abstractmethod
    def find_version(
        self, 
        project_id: ProjectId, 
        source: str, 
        version: str
    ) -> Optional[AnnotationVersion]:
        """
        Find specific annotation version.
        
        Args:
            project_id: Project identifier
            source: Annotation source
            version: Version name (e.g., "v1", "draft", "latest")
            
        Returns:
            AnnotationVersion if found, None otherwise
        """
        pass
    
    @abstractmethod
    def find_draft(
        self, 
        project_id: ProjectId, 
        source: str
    ) -> Optional[AnnotationVersion]:
        """
        Find draft version for source.
        
        Args:
            project_id: Project identifier
            source: Annotation source
            
        Returns:
            Draft AnnotationVersion if exists, None otherwise
        """
        pass
    
    @abstractmethod
    def list_sources(self, project_id: ProjectId) -> list[str]:
        """
        List all annotation sources for project.
        
        Args:
            project_id: Project identifier
            
        Returns:
            List of source names
        """
        pass
    
    @abstractmethod
    def list_versions(self, project_id: ProjectId, source: str) -> list[str]:
        """
        List all versions for a source.
        
        Args:
            project_id: Project identifier
            source: Annotation source
            
        Returns:
            List of version names
        """
        pass
    
    @abstractmethod
    def get_latest_version(
        self, 
        project_id: ProjectId, 
        source: str
    ) -> Optional[str]:
        """
        Get latest finalized version name.
        
        Args:
            project_id: Project identifier
            source: Annotation source
            
        Returns:
            Latest version name, or None if no finalized versions
        """
        pass
    
    @abstractmethod
    def delete_draft(self, project_id: ProjectId, source: str) -> bool:
        """
        Delete draft version.
        
        Args:
            project_id: Project identifier
            source: Annotation source
            
        Returns:
            True if deleted, False if not found
        """
        pass
    
    @abstractmethod
    def save_version(
        self, 
        project_id: ProjectId, 
        version: AnnotationVersion
    ) -> None:
        """
        Save a finalized annotation version directly.
        
        Used for ML imports where versions are created already finalized.
        
        Args:
            project_id: Project identifier
            version: Finalized version to save
        """
        pass
