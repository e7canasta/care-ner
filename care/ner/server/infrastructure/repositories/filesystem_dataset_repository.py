"""
FileSystem Dataset Repository - File-based implementation.

Stores datasets in:
    projects/{project-id}/
        sentences.txt   # Sentences (1 per line, UTF-8)
        
Note: In this simplified version, datasets are stored within projects.
Future versions may support shared datasets in a separate directory.
"""

from pathlib import Path
from typing import Optional

from ...domain.aggregates.dataset import Dataset
from ...domain.repositories.dataset_repository import DatasetRepository
from ...domain.value_objects import DatasetId, DatasetState
from ...domain.exceptions import StorageError, ResourceNotFound

from ..storage.filesystem import FileSystemAdapter


class FileSystemDatasetRepository(DatasetRepository):
    """
    File-based implementation of DatasetRepository.
    
    For MVP, datasets are embedded in projects:
        {base_path}/projects/{project-id}/sentences.txt
    """
    
    PROJECTS_DIR = "projects"
    SENTENCES_FILE = "sentences.txt"
    METADATA_FILE = "dataset.json"
    
    def __init__(self, fs: FileSystemAdapter):
        """
        Initialize repository.
        
        Args:
            fs: FileSystem adapter for I/O operations
        """
        self.fs = fs
    
    def _dataset_dir(self, dataset_id: DatasetId) -> Path:
        """Get path to dataset directory (project directory for MVP)."""
        return self.fs.resolve(self.PROJECTS_DIR, str(dataset_id))
    
    def _sentences_path(self, dataset_id: DatasetId) -> Path:
        """Get path to sentences.txt file."""
        return self._dataset_dir(dataset_id) / self.SENTENCES_FILE
    
    def _metadata_path(self, dataset_id: DatasetId) -> Path:
        """Get path to dataset metadata file."""
        return self._dataset_dir(dataset_id) / self.METADATA_FILE
    
    def save(self, dataset: Dataset) -> None:
        """Save dataset to filesystem."""
        dataset_dir = self._dataset_dir(dataset.id)
        
        # Ensure directory exists
        self.fs.ensure_directory(dataset_dir)
        
        # Write sentences.txt
        sentences_path = self._sentences_path(dataset.id)
        self.fs.write_text(sentences_path, dataset.to_text())
        
        # Write metadata
        metadata_path = self._metadata_path(dataset.id)
        self.fs.write_json(metadata_path, dataset.to_dict())
    
    def find_by_id(self, dataset_id: DatasetId) -> Optional[Dataset]:
        """Find dataset by ID."""
        metadata_path = self._metadata_path(dataset_id)
        sentences_path = self._sentences_path(dataset_id)
        
        if not self.fs.exists(metadata_path):
            return None
        
        try:
            # Load metadata
            metadata = self.fs.read_json(metadata_path)
            
            # Load sentences
            sentences = []
            if self.fs.exists(sentences_path):
                text = self.fs.read_text(sentences_path)
                sentences = Dataset.sentences_from_text(text)
            
            return Dataset.from_dict(metadata, sentences)
            
        except StorageError:
            return None
    
    def list_all(self) -> list[Dataset]:
        """List all datasets (metadata only)."""
        datasets = []
        projects_dir = self.fs.resolve(self.PROJECTS_DIR)
        
        if not self.fs.exists(projects_dir):
            return datasets
        
        for project_dir_name in self.fs.list_subdirectories(projects_dir):
            metadata_path = projects_dir / project_dir_name / self.METADATA_FILE
            
            if self.fs.exists(metadata_path):
                try:
                    metadata = self.fs.read_json(metadata_path)
                    # Don't load sentences for listing
                    datasets.append(Dataset.from_dict(metadata, []))
                except StorageError:
                    continue
        
        return datasets
    
    def append_sentences(self, dataset_id: DatasetId, sentences: list[str]) -> int:
        """Append sentences to dataset."""
        dataset = self.find_by_id(dataset_id)
        
        if dataset is None:
            raise ResourceNotFound("Dataset", str(dataset_id))
        
        # Append sentences
        count = dataset.append_sentences(sentences)
        
        # Save updated dataset
        self.save(dataset)
        
        return count
    
    def get_sentences(
        self, 
        dataset_id: DatasetId, 
        offset: int = 0, 
        limit: Optional[int] = None
    ) -> list[tuple[int, str]]:
        """Get sentences with pagination."""
        sentences_path = self._sentences_path(dataset_id)
        
        if not self.fs.exists(sentences_path):
            raise ResourceNotFound("Dataset", str(dataset_id))
        
        lines = self.fs.read_lines(sentences_path)
        
        # Apply pagination
        start = offset
        end = offset + limit if limit else len(lines)
        
        return [
            (i + 1, lines[i])  # 1-indexed line numbers
            for i in range(start, min(end, len(lines)))
        ]
    
    def delete(self, dataset_id: DatasetId) -> bool:
        """Delete dataset files."""
        sentences_path = self._sentences_path(dataset_id)
        metadata_path = self._metadata_path(dataset_id)
        
        deleted = False
        
        if self.fs.exists(sentences_path):
            self.fs.delete(sentences_path)
            deleted = True
        
        if self.fs.exists(metadata_path):
            self.fs.delete(metadata_path)
            deleted = True
        
        return deleted
