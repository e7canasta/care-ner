"""Dataset - Rich domain object (Active Record)."""

from typing import TYPE_CHECKING, Iterator, Optional
from pathlib import Path

if TYPE_CHECKING:
    from .client import NERClient
    from .sentence import Sentence


class Dataset:
    """
    Dataset domain object (Active Record).
    
    Rich object representing a corpus of sentences.
    Provides iteration methods with pagination support.
    
    Examples:
        >>> dataset = project.get_dataset()  # Fetched from backend
        >>> dataset.lines_count
        1000
        >>> for sentence in dataset.sentences(offset=0, limit=100):
        ...     draft = sentence.create_annotation("manual")
        ...     draft.add_entity(0, 4, "PER").save()
    
    Attributes:
        id: Dataset UUID
        project_id: Parent project UUID
        name: Dataset name (from backend)
        lines_count: Total number of sentences (from backend)
    """

    def __init__(
        self,
        id: str,
        project_id: str,
        client: "NERClient",
        name: str = None,
        lines_count: int = None
    ):
        """
        Initialize dataset.
        
        Args:
            id: Dataset UUID
            project_id: Parent project UUID
            client: NER client for operations (Active Record)
            name: Dataset name (from backend)
            lines_count: Total number of sentences (from backend)
        """
        self.id = id
        self.project_id = project_id
        self.name = name
        self.lines_count = lines_count
        self._client = client

    def sentences(self, offset: int = 0, limit: Optional[int] = None) -> Iterator["Sentence"]:
        """
        Lazy iterator over sentences in this dataset (business operation).
        
        Fetches sentences in chunks from backend (GET /datasets/{id}/chunk).
        Speaks business language to client.
        
        Args:
            offset: Start index (default: 0, 0-based)
            limit: Max sentences to fetch (default: None = all remaining)
        
        Yields:
            Sentence objects with embedded context
        
        Examples:
            >>> # Fetch all sentences (chunked automatically)
            >>> for sentence in dataset.sentences():
            ...     print(sentence.text)
            
            >>> # Fetch specific range (pagination)
            >>> for sentence in dataset.sentences(offset=100, limit=50):
            ...     print(sentence.text)
            
            >>> # Process in batches
            >>> batch = list(dataset.sentences(offset=0, limit=100))
            >>> len(batch)  # 100 sentences
        """
        # Business operation: "get sentences" (iteration)
        # Delegates to client which handles chunking via HTTPClient
        return self._client.sentences(
            project_id=self.project_id,
            dataset_id=self.id,
            offset=offset,
            limit=limit
        )

    def upload_from_file(self, file_path: str | Path) -> dict:
        """
        Upload sentences from file (auto-detect format).
        
        Business operation: "upload sentences to this dataset from file".
        Delegates to client (Active Record pattern).
        
        Supported formats:
        - .txt: Raw text, 1 sentence per line (UTF-8) → text/plain
        - .json: JSON with "sentences" array → application/json
        
        Args:
            file_path: Path to file
        
        Returns:
            Response dict: {"lines_added": int, "lines_count": int}
        
        Raises:
            FileNotFoundError: File doesn't exist
            ValueError: Invalid UTF-8 encoding or unsupported format
            APIError: HTTP request fails
        
        Examples:
            >>> # Upload from text file (recommended)
            >>> result = dataset.upload_from_file("corpus.txt")
            >>> print(f"Added {result['lines_added']} sentences")
            Added 100 sentences
            
            >>> # Upload from JSON file
            >>> result = dataset.upload_from_file("corpus.json")
            >>> print(f"Total sentences: {result['lines_count']}")
            Total sentences: 200
        """
        # Business operation: "upload from file"
        # Delegates to client (adapter handles file I/O, format detection)
        return self._client.upload_dataset_file(
            dataset_id=self.id,
            project_id=self.project_id,
            file_path=file_path
        )

    def upload_sentences(self, sentences: list[str]) -> dict:
        """
        Upload sentences from list (backwards compatible).
        
        Business operation: "upload sentences to this dataset from list".
        Delegates to client (Active Record pattern).
        
        Args:
            sentences: List of sentence strings
        
        Returns:
            Response dict: {"lines_added": int, "lines_count": int}
        
        Raises:
            APIError: HTTP request fails
        
        Examples:
            >>> sentences = [
            ...     "First sentence here.",
            ...     "Second sentence here.",
            ...     "Third sentence here."
            ... ]
            >>> result = dataset.upload_sentences(sentences)
            >>> print(f"Added {result['lines_added']} sentences")
            Added 3 sentences
        """
        # Business operation: "upload sentences"
        # Delegates to client (adapter handles JSON serialization)
        return self._client.upload_dataset_sentences(
            dataset_id=self.id,
            project_id=self.project_id,
            sentences=sentences
        )

    def __repr__(self) -> str:
        name_str = f" ({self.name})" if self.name else ""
        return f"<Dataset {self.id}{name_str}>"
