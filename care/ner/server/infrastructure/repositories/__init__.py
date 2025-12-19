"""
Repository Implementations - Adapters for file-based persistence.
"""

from .filesystem_project_repository import FileSystemProjectRepository
from .filesystem_dataset_repository import FileSystemDatasetRepository
from .filesystem_annotation_repository import FileSystemAnnotationRepository

__all__ = [
    "FileSystemProjectRepository",
    "FileSystemDatasetRepository",
    "FileSystemAnnotationRepository",
]
