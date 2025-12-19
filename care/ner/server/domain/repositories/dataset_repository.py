"""
Dataset Repository Interface - Port for dataset persistence.
"""

from abc import ABC, abstractmethod
from typing import Optional

from ..aggregates.dataset import Dataset
from ..value_objects import DatasetId


class DatasetRepository(ABC):
    """
    Abstract repository interface for Dataset entity.
    
    Implementations should handle:
    - Saving metadata.json and sentences.txt
    - Loading dataset from filesystem
    - Append-only sentence operations
    """
    
    @abstractmethod
    def save(self, dataset: Dataset) -> None:
        """
        Save dataset to storage.
        
        Args:
            dataset: Dataset to save
        """
        pass
    
    @abstractmethod
    def find_by_id(self, dataset_id: DatasetId) -> Optional[Dataset]:
        """
        Find dataset by ID.
        
        Args:
            dataset_id: Dataset identifier
            
        Returns:
            Dataset if found, None otherwise
        """
        pass
    
    @abstractmethod
    def list_all(self) -> list[Dataset]:
        """
        List all datasets.
        
        Returns:
            List of all datasets (metadata only, not sentences)
        """
        pass
    
    @abstractmethod
    def append_sentences(self, dataset_id: DatasetId, sentences: list[str]) -> int:
        """
        Append sentences to dataset.
        
        Args:
            dataset_id: Dataset identifier
            sentences: Sentences to append
            
        Returns:
            Number of sentences added
        """
        pass
    
    @abstractmethod
    def get_sentences(
        self, 
        dataset_id: DatasetId, 
        offset: int = 0, 
        limit: Optional[int] = None
    ) -> list[tuple[int, str]]:
        """
        Get sentences with pagination.
        
        Args:
            dataset_id: Dataset identifier
            offset: Starting index (0-based)
            limit: Maximum number of sentences
            
        Returns:
            List of (line_number, sentence) tuples
        """
        pass
    
    @abstractmethod
    def delete(self, dataset_id: DatasetId) -> bool:
        """
        Delete dataset.
        
        Args:
            dataset_id: Dataset identifier
            
        Returns:
            True if deleted, False if not found
        """
        pass
