"""Project - Rich domain object (Aggregate Root, Active Record)."""

from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from .client import NERClient
    from .dataset import Dataset


class Project:
    """
    Project domain object (Aggregate Root, Active Record).
    
    Rich object representing a NER annotation project.
    A Project has ONE dataset (via dataset_ref from backend).
    
    Backend Architecture:
    - Project (Aggregate Root) → 1 Dataset (via dataset_ref)
    - Dataset → N Sentences
    - Project → N Annotations (multi-source: manual, ml-suggest, etc.)
    
    Examples:
        >>> project = client.get_project("proj-123")  # Fetches from backend
        >>> project.id
        'proj-123'
        >>> project.dataset_ref
        'ds-456'
        
        >>> # Get THE dataset of this project (no parameter needed)
        >>> dataset = project.get_dataset()
        >>> for sentence in dataset.sentences():
        ...     print(sentence.text)
    
    Attributes:
        id: Project UUID
        name: Project name (from backend)
        dataset_ref: Dataset UUID reference (from backend)
        entity_classes: List of entity classes (from backend)
    """

    def __init__(
        self,
        id: str,
        client: "NERClient",
        name: str = None,
        dataset_ref: str = None,
        entity_classes: list = None
    ):
        """
        Initialize project.
        
        Args:
            id: Project UUID
            client: NER client for navigation operations (Active Record)
            name: Project name (from backend)
            dataset_ref: Dataset UUID reference (from backend)
            entity_classes: List of entity classes (from backend)
        """
        self.id = id
        self.name = name
        self.dataset_ref = dataset_ref
        self.entity_classes = entity_classes or []
        self._client = client
        self._dataset: Optional["Dataset"] = None  # Lazy load cache

    @property
    def dataset(self) -> "Dataset":
        """
        Get THE dataset of this project (lazy property).
        
        A Project has ONE dataset (via dataset_ref from backend).
        This property lazy-loads the dataset on first access.
        
        Returns:
            Dataset object bound to this project
        
        Raises:
            ValueError: If dataset_ref not set
        
        Examples:
            >>> dataset = project.dataset  # Lazy load
            >>> for sentence in dataset.sentences():
            ...     print(sentence.text)
        """
        if self._dataset is None:
            self._dataset = self.get_dataset()
        return self._dataset

    def get_dataset(self) -> "Dataset":
        """
        Get THE dataset of this project (explicit method).
        
        Factory method that fetches and creates the Dataset object.
        A Project has ONE dataset (not multiple) - comes from dataset_ref.
        
        Returns:
            Dataset object ready for operations
        
        Raises:
            ValueError: If dataset_ref not set (project not loaded from backend)
        
        Examples:
            >>> dataset = project.get_dataset()  # Fetches dataset from backend
            >>> for sentence in dataset.sentences():
            ...     print(sentence.text)
        """
        if not self.dataset_ref:
            raise ValueError(
                f"Project {self.id} has no dataset_ref set. "
                "Make sure project was loaded from backend (client.get_project)."
            )
        
        from .dataset import Dataset
        
        # Business operation: "get dataset" (fetches from backend)
        return self._client.get_dataset(
            project_id=self.id,
            dataset_id=self.dataset_ref
        )

    def __repr__(self) -> str:
        name_str = f" ({self.name})" if self.name else ""
        return f"<Project {self.id}{name_str}>"
