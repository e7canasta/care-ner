"""
FileSystem Project Repository - File-based implementation.

Stores projects in:
    projects/{project-id}/
        project.json    # Project metadata
        annotations/    # Annotation versions (managed by AnnotationRepository)
"""

from pathlib import Path
from typing import Optional

from ...domain.aggregates.project import Project
from ...domain.repositories.project_repository import ProjectRepository
from ...domain.value_objects import ProjectId
from ...domain.exceptions import StorageError, ResourceNotFound

from ..storage.filesystem import FileSystemAdapter


class FileSystemProjectRepository(ProjectRepository):
    """
    File-based implementation of ProjectRepository.
    
    Directory structure:
        {base_path}/projects/{project-id}/
            project.json
            annotations/
    """
    
    PROJECTS_DIR = "projects"
    PROJECT_FILE = "project.json"
    ANNOTATIONS_DIR = "annotations"
    
    def __init__(self, fs: FileSystemAdapter):
        """
        Initialize repository.
        
        Args:
            fs: FileSystem adapter for I/O operations
        """
        self.fs = fs
        self._ensure_projects_dir()
    
    def _ensure_projects_dir(self) -> None:
        """Ensure projects directory exists."""
        self.fs.ensure_directory(self.PROJECTS_DIR)
    
    def _project_path(self, project_id: ProjectId) -> Path:
        """Get path to project directory."""
        return self.fs.resolve(self.PROJECTS_DIR, str(project_id))
    
    def _project_file_path(self, project_id: ProjectId) -> Path:
        """Get path to project.json file."""
        return self._project_path(project_id) / self.PROJECT_FILE
    
    def save(self, project: Project) -> None:
        """Save project to filesystem."""
        project_dir = self._project_path(project.id)
        
        # Ensure project directory exists
        self.fs.ensure_directory(project_dir)
        
        # Ensure annotations directory exists
        self.fs.ensure_directory(project_dir / self.ANNOTATIONS_DIR)
        
        # Write project.json
        project_file = project_dir / self.PROJECT_FILE
        self.fs.write_json(project_file, project.to_dict())
    
    def find_by_id(self, project_id: ProjectId) -> Optional[Project]:
        """Find project by ID."""
        project_file = self._project_file_path(project_id)
        
        if not self.fs.exists(project_file):
            return None
        
        try:
            data = self.fs.read_json(project_file)
            return Project.from_dict(data)
        except StorageError:
            return None
    
    def find_by_name(self, name: str) -> Optional[Project]:
        """Find project by name."""
        for project in self.list_all():
            if project.name == name:
                return project
        return None
    
    def list_all(self) -> list[Project]:
        """List all projects."""
        projects = []
        projects_dir = self.fs.resolve(self.PROJECTS_DIR)
        
        if not self.fs.exists(projects_dir):
            return projects
        
        for project_dir_name in self.fs.list_subdirectories(projects_dir):
            project_file = projects_dir / project_dir_name / self.PROJECT_FILE
            
            if self.fs.exists(project_file):
                try:
                    data = self.fs.read_json(project_file)
                    projects.append(Project.from_dict(data))
                except StorageError:
                    # Skip invalid projects
                    continue
        
        return projects
    
    def delete(self, project_id: ProjectId) -> bool:
        """Delete project and all its contents."""
        project_dir = self._project_path(project_id)
        
        if not self.fs.exists(project_dir):
            return False
        
        return self.fs.delete_recursive(project_dir)
    
    def exists(self, project_id: ProjectId) -> bool:
        """Check if project exists."""
        return self.fs.exists(self._project_file_path(project_id))
