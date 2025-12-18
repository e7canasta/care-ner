"""NERClient - Business adapter (unifies + parses + handles exceptions)."""

from typing import Iterator, Optional
from pathlib import Path
import json

from .http_client import HTTPClient
from .project import Project
from .dataset import Dataset
from .sentence import Sentence
from .models import Entity
from .exceptions import APIError


class NERClient:
    """
    Business Adapter - unifies HTTPClient calls, parses JSON to domain, handles exceptions.
    
    This is the ADAPTER between HTTPClient (API contract) and Domain objects.
    
    Responsibilities:
    1. **Unify** (wrapper): Call HTTPClient methods with correct parameters
    2. **Parse** (hydrate): Convert JSON → Domain objects (Sentence, AnnotationDraft)
    3. **Handle exceptions**: Catch and unify errors from HTTPClient
    
    HTTPClient knows: OpenAPI endpoints, payloads, HTTP
    NERClient knows: How to convert API responses → Domain objects
    
    Domain objects (Active Record) speak business language to this client.
    This client delegates to HTTPClient, then parses responses.
    
    Usage:
        >>> with NERClient("http://localhost:8080") as client:
        ...     for sentence in client.sentences(project_id, dataset_id):
        ...         draft = sentence.create_annotation("manual")
        ...         draft.add_entity(0, 4, "PER").save()  # ← speaks to client, not HTTP
    
    Internal flow:
        draft.save() → client.save_annotation() → http.save_annotation()
                       [prepare payload]           [POST /annotations]
                       [handle exceptions]
    """

    def __init__(self, base_url: str, chunk_size: int = 100):
        """
        Initialize NER client.

        Args:
            base_url: Base URL of the NER API (e.g., "http://localhost:8080")
            chunk_size: Number of sentences to fetch per paginated request
        """
        self._http = HTTPClient(base_url)
        self._chunk_size = chunk_size

    def __enter__(self) -> 'NERClient':
        """Enter context manager."""
        self._http.__enter__()
        return self

    def __exit__(self, *args) -> None:
        """Exit context manager."""
        self._http.__exit__(*args)

    def close(self) -> None:
        """Close client."""
        self._http.close()

    def get_project(self, project_id: str) -> Project:
        """
        Get project (business operation).
        
        Fetches project from backend and creates Project object.
        The project contains dataset_ref (1:1 relationship).
        
        Args:
            project_id: Project UUID
        
        Returns:
            Project object with dataset_ref loaded from backend
        
        Raises:
            APIError: If backend fetch fails
        
        Examples:
            >>> project = client.get_project("proj-123")  # Fetches from backend
            >>> project.dataset_ref  # "ds-456" (from backend)
            >>> dataset = project.get_dataset()  # Uses dataset_ref, no param needed
            >>> for sentence in dataset.sentences():
            ...     print(sentence.text)
        """
        # 1. Unify: Call HTTPClient to fetch project
        try:
            project_data = self._http.get_project(project_id)
        except APIError:
            # 3. Handle exceptions: Re-raise
            raise
        
        # 2. Parse: JSON → Domain object (Project)
        return Project(
            id=project_data['id'],
            name=project_data.get('name'),
            dataset_ref=project_data.get('dataset_ref'),
            entity_classes=project_data.get('entity_classes', []),
            client=self
        )

    def get_dataset(self, project_id: str, dataset_id: str) -> Dataset:
        """
        Get dataset (business operation).
        
        Fetches dataset from backend and creates Dataset object.
        
        Args:
            project_id: Project UUID (for context)
            dataset_id: Dataset UUID
        
        Returns:
            Dataset object ready for operations
        
        Raises:
            APIError: If backend fetch fails
        
        Examples:
            >>> dataset = client.get_dataset("proj-123", "ds-456")
            >>> for sentence in dataset.sentences():
            ...     print(sentence.text)
        """
        # 1. Unify: Call HTTPClient to fetch dataset
        try:
            dataset_data = self._http.get_dataset(dataset_id)
        except APIError:
            # 3. Handle exceptions: Re-raise
            raise
        
        # 2. Parse: JSON → Domain object (Dataset)
        return Dataset(
            id=dataset_data['id'],
            project_id=project_id,
            name=dataset_data.get('name'),
            lines_count=dataset_data.get('lines_count'),
            client=self
        )

    def sentences(
        self,
        project_id: str,
        dataset_id: str,
        offset: int = 0,
        limit: int = None
    ) -> Iterator[Sentence]:
        """
        Get sentences from dataset (business operation).
        
        INTERNAL - Called by Dataset.sentences().
        Users should use: dataset.sentences() instead of client.sentences().
        
        Lazy iterator that yields Sentence domain objects.
        
        Responsibilities:
        1. Unify: Call http_client.get_sentences() with correct params
        2. Parse: Convert JSON list → Sentence domain objects
        3. Handle exceptions: Catch APIError from http_client

        Args:
            project_id: Project UUID
            dataset_id: Dataset UUID
            offset: Start index for pagination
            limit: Max sentences to fetch (None = all)

        Yields:
            Sentence domain objects with embedded client context

        Raises:
            APIError: If API call fails (unified exception from http_client)
        """
        current_offset = offset
        total_fetched = 0

        while True:
            # Determine chunk size for this iteration
            if limit is not None:
                remaining = limit - total_fetched
                if remaining <= 0:
                    break
                chunk = min(self._chunk_size, remaining)
            else:
                chunk = self._chunk_size

            # 1. Unify: Call HTTPClient with params
            try:
                sentences_data = self._http.get_sentences_chunk(
                    dataset_id=dataset_id,
                    offset=current_offset,
                    limit=chunk
                )
            except APIError:
                # 3. Handle exceptions: Re-raise (already unified by http_client)
                raise
            
            if not sentences_data:
                break

            # 2. Parse: JSON → Domain objects (hydrate)
            for s in sentences_data:
                yield Sentence(
                    index=s['index'],
                    text=s['text'],
                    project_id=project_id,
                    client=self  # Inject self for Active Record
                )
                total_fetched += 1
            
            current_offset += chunk

    def get_annotation(
        self, project_id: str, source: str, sentence_index: int
    ) -> Optional[dict]:
        """
        Get annotation for a sentence (business operation).
        
        Called by domain objects (Sentence.get_annotation).
        
        Responsibilities:
        1. Unify: Call http_client.get_annotation() with params
        2. Parse: Return raw JSON (domain will hydrate AnnotationDraft)
        3. Handle exceptions: Catch APIError from http_client
        
        Args:
            project_id: Project UUID
            source: Annotation source (e.g., "manual", "ml-spacy")
            sentence_index: Sentence index in dataset

        Returns:
            Annotation data as dict (JSON), or None if not found

        Raises:
            APIError: If API call fails (unified exception from http_client)
        """
        # 1. Unify: Call HTTPClient
        try:
            return self._http.get_annotation(
                project_id=project_id,
                source=source,
                sentence_index=sentence_index
            )
        except APIError:
            # 3. Handle exceptions: Re-raise (already unified)
            raise

    def save_annotation(
        self, project_id: str, source: str, sentence_index: int, entities: list[Entity]
    ) -> None:
        """
        Save annotation (business operation).
        
        Called by domain objects (AnnotationDraft.save).
        
        Responsibilities:
        1. Unify: Prepare payload, call http_client.save_annotation()
        2. Parse: Convert Entity domain objects → JSON payload
        3. Handle exceptions: Catch APIError from http_client
        
        Args:
            project_id: Project UUID
            source: Annotation source
            sentence_index: Sentence index
            entities: List of Entity domain objects

        Raises:
            APIError: If API call fails (unified exception from http_client)
        """
        # 2. Parse: Domain → JSON (serialize)
        payload = {
            "source": source,
            "sentence_index": sentence_index,
            "entities": [e.model_dump() for e in entities]  # Pydantic v2
        }
        
        # 1. Unify: Call HTTPClient
        try:
            self._http.save_annotation(
                project_id=project_id,
                payload=payload
            )
        except APIError:
            # 3. Handle exceptions: Re-raise (already unified)
            raise

    def upload_dataset_file(
        self,
        dataset_id: str,
        project_id: str,
        file_path: str | Path
    ) -> dict:
        """
        Upload sentences from file (auto-detect format).
        
        Called by domain objects (Dataset.upload_from_file).
        
        Responsibilities:
        1. Unify: Open file, call http_client methods
        2. Parse: Detect format (.txt → text/plain, .json → application/json)
        3. Handle: File errors (FileNotFoundError, UnicodeDecodeError)
        
        Supported formats:
        - .txt: Raw text, 1 sentence per line (UTF-8)
        - .json: JSON with "sentences" array
        
        Args:
            dataset_id: Dataset UUID
            project_id: Project UUID (for context)
            file_path: Path to file
        
        Returns:
            Response dict: {"lines_added": int, "lines_count": int}
        
        Raises:
            FileNotFoundError: File doesn't exist
            ValueError: Invalid UTF-8 encoding or unsupported format
            APIError: HTTP request fails
        
        Examples:
            >>> result = client.upload_dataset_file("ds-123", "proj-456", "corpus.txt")
            >>> print(result)
            {"lines_added": 100, "lines_count": 100}
        """
        file_path = Path(file_path)
        
        # 3. HANDLE: Validate file exists (fail fast!)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        try:
            # 2. PARSE: Detect format and read file
            if file_path.suffix == '.txt':
                # Raw text format (text/plain)
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # 1. UNIFY: Call HTTPClient
                return self._http.upload_dataset_raw(
                    dataset_id=dataset_id,
                    content=content,
                    content_type="text/plain"
                )
            
            elif file_path.suffix == '.json':
                # JSON format (application/json)
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # 1. UNIFY: Call HTTPClient
                return self._http.upload_dataset_json(
                    dataset_id=dataset_id,
                    payload=data
                )
            
            else:
                # Unsupported format
                raise ValueError(
                    f"Unsupported file format: {file_path.suffix}. "
                    f"Supported formats: .txt (text/plain), .json (application/json)"
                )
        
        except UnicodeDecodeError as e:
            # 3. HANDLE: Encoding errors (fail fast!)
            raise ValueError(f"Invalid UTF-8 encoding in {file_path}: {e}")
        
        except APIError:
            # 3. HANDLE: Re-raise API errors (already unified)
            raise

    def upload_dataset_sentences(
        self,
        dataset_id: str,
        project_id: str,
        sentences: list[str]
    ) -> dict:
        """
        Upload sentences from list (backwards compatible).
        
        Called by domain objects (Dataset.upload_sentences).
        
        Responsibilities:
        1. Unify: Call http_client.upload_dataset_json()
        2. Parse: Build JSON payload {"sentences": [...]}
        3. Handle: Catch APIError from http_client
        
        Args:
            dataset_id: Dataset UUID
            project_id: Project UUID (for context)
            sentences: List of sentence strings
        
        Returns:
            Response dict: {"lines_added": int, "lines_count": int}
        
        Raises:
            APIError: If HTTP request fails
        
        Examples:
            >>> sentences = ["Sentence 1.", "Sentence 2."]
            >>> result = client.upload_dataset_sentences("ds-123", "proj-456", sentences)
            >>> print(result)
            {"lines_added": 2, "lines_count": 2}
        """
        # 2. PARSE: Build JSON payload
        payload = {"sentences": sentences}
        
        # 1. UNIFY: Call HTTPClient
        try:
            return self._http.upload_dataset_json(
                dataset_id=dataset_id,
                payload=payload
            )
        except APIError:
            # 3. HANDLE: Re-raise (already unified)
            raise

