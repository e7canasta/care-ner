"""
API Dependencies - Dependency injection for FastAPI.
"""

import os
from pathlib import Path
from functools import lru_cache

from ..infrastructure.storage.filesystem import FileSystemAdapter
from ..infrastructure.storage.jsonl_storage import JSONLStorage
from ..infrastructure.repositories.filesystem_project_repository import FileSystemProjectRepository
from ..infrastructure.repositories.filesystem_dataset_repository import FileSystemDatasetRepository
from ..infrastructure.repositories.filesystem_annotation_repository import FileSystemAnnotationRepository


@lru_cache()
def get_base_path() -> Path:
    """Get base path for storage from environment or default."""
    base_path = os.environ.get("NER_BASE_PATH", "./data")
    return Path(base_path)


@lru_cache()
def get_filesystem_adapter() -> FileSystemAdapter:
    """Get filesystem adapter singleton."""
    return FileSystemAdapter(get_base_path())


@lru_cache()
def get_jsonl_storage() -> JSONLStorage:
    """Get JSONL storage singleton."""
    return JSONLStorage(get_base_path())


def get_project_repository() -> FileSystemProjectRepository:
    """Get project repository."""
    return FileSystemProjectRepository(get_filesystem_adapter())


def get_dataset_repository() -> FileSystemDatasetRepository:
    """Get dataset repository."""
    return FileSystemDatasetRepository(get_filesystem_adapter())


def get_annotation_repository() -> FileSystemAnnotationRepository:
    """Get annotation repository."""
    return FileSystemAnnotationRepository(
        get_filesystem_adapter(),
        get_jsonl_storage()
    )
