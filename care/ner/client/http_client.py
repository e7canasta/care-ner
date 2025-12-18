"""HTTPClient - API Client (knows OpenAPI spec, endpoints, payloads)."""

from typing import Optional
import requests

from .exceptions import APIError


class HTTPClient:
    """
    API Client - knows OpenAPI specification, endpoints, payloads.
    
    Each method corresponds to ONE OpenAPI endpoint.
    Knows URLs, HTTP methods, request/response formats.
    
    This is the CONTRACT with the backend API.
    If API spec changes (new endpoint, different payload), change HERE.
    
    Responsibilities:
    - Know all API endpoints (OpenAPI spec)
    - HTTP session management
    - HTTP request/response handling
    - Return raw JSON (dict/list)
    
    Does NOT:
    - Parse JSON to domain objects (that's NERClient's job)
    - Validate business rules
    - Know about domain concepts (Sentence, AnnotationDraft)
    
    Example (internal usage by NERClient):
        >>> http = HTTPClient("http://localhost:8080")
        >>> sentences = http.get_sentences("dataset-123", offset=0, limit=100)
        >>> type(sentences)
        <class 'list'>  # Raw JSON - NERClient parses to Sentence objects
    """

    def __init__(self, base_url: str):
        """
        Initialize API client.
        
        Args:
            base_url: Base URL of the API (e.g., "http://localhost:8080")
        """
        self._base_url = base_url.rstrip('/')
        self._session: Optional[requests.Session] = None

    def __enter__(self) -> 'HTTPClient':
        """Enter context manager - creates HTTP session."""
        self._session = requests.Session()
        return self

    def __exit__(self, *args) -> None:
        """Exit context manager - closes HTTP session."""
        if self._session:
            self._session.close()
            self._session = None

    def _ensure_session(self) -> requests.Session:
        """Ensure session exists."""
        if self._session is None:
            self._session = requests.Session()
        return self._session

    def close(self) -> None:
        """Close HTTP session."""
        if self._session:
            self._session.close()
            self._session = None

    # =========================================================================
    # OpenAPI Endpoints - Each method = 1 endpoint
    # =========================================================================

    def get_project(self, project_id: str) -> dict:
        """
        GET /projects/{project_id}
        
        Fetch project details from backend.
        
        Args:
            project_id: Project UUID
        
        Returns:
            Project dict: {"id": str, "name": str, "dataset_ref": str, "entity_classes": [...], ...}
        
        Raises:
            APIError: If HTTP request fails
        """
        session = self._ensure_session()
        
        try:
            response = session.get(
                f"{self._base_url}/projects/{project_id}"
            )
            response.raise_for_status()
        except requests.RequestException as e:
            raise APIError(f"GET /projects/{project_id} failed: {e}") from e
        
        return response.json()

    def get_dataset(self, dataset_id: str) -> dict:
        """
        GET /datasets/{dataset_id}
        
        Fetch dataset details from backend.
        
        Args:
            dataset_id: Dataset UUID
        
        Returns:
            Dataset dict: {"id": str, "name": str, "state": str, "lines_count": int, ...}
        
        Raises:
            APIError: If HTTP request fails
        """
        session = self._ensure_session()
        
        try:
            response = session.get(
                f"{self._base_url}/datasets/{dataset_id}"
            )
            response.raise_for_status()
        except requests.RequestException as e:
            raise APIError(f"GET /datasets/{dataset_id} failed: {e}") from e
        
        return response.json()

    def get_sentences_chunk(
        self, dataset_id: str, offset: int, limit: int
    ) -> list[dict]:
        """
        GET /datasets/{dataset_id}/chunk
        
        Fetch chunk of sentences from dataset (paginated).
        
        Args:
            dataset_id: Dataset UUID
            offset: Start index for pagination (0-based)
            limit: Number of sentences to fetch
        
        Returns:
            List of sentence dicts: [{"index": int, "text": str}, ...]
        
        Raises:
            APIError: If HTTP request fails
        """
        session = self._ensure_session()
        
        try:
            response = session.get(
                f"{self._base_url}/datasets/{dataset_id}/chunk",
                params={"offset": offset, "limit": limit}
            )
            response.raise_for_status()
        except requests.RequestException as e:
            raise APIError(f"GET /datasets/{dataset_id}/chunk failed: {e}") from e
        
        return response.json()

    def get_annotation(
        self, project_id: str, source: str, sentence_index: int
    ) -> Optional[dict]:
        """
        GET /projects/{project_id}/annotations?source={source}&sentence_index={index}
        
        Fetch annotation for a specific sentence.
        
        Args:
            project_id: Project UUID
            source: Annotation source (e.g., "manual", "ml-spacy")
            sentence_index: Sentence index in dataset
        
        Returns:
            Annotation dict: {"source": str, "sentence_index": int, "entities": [...]}
            None if annotation not found (404)
        
        Raises:
            APIError: If HTTP request fails (except 404)
        """
        session = self._ensure_session()
        
        try:
            response = session.get(
                f"{self._base_url}/projects/{project_id}/annotations",
                params={"source": source, "sentence_index": sentence_index}
            )
            if response.status_code == 404:
                return None
            response.raise_for_status()
        except requests.RequestException as e:
            raise APIError(
                f"GET /projects/{project_id}/annotations?source={source}&sentence_index={sentence_index} failed: {e}"
            ) from e
        
        return response.json()

    def save_annotation(
        self, project_id: str, payload: dict
    ) -> None:
        """
        POST /projects/{project_id}/annotations
        
        Save annotation for a sentence.
        
        Args:
            project_id: Project UUID
            payload: Annotation payload dict with keys:
                - source: str (e.g., "manual")
                - sentence_index: int
                - entities: list[dict] with keys: start, end, label
        
        Raises:
            APIError: If HTTP request fails
        """
        session = self._ensure_session()
        
        try:
            response = session.post(
                f"{self._base_url}/projects/{project_id}/annotations",
                json=payload
            )
            response.raise_for_status()
        except requests.RequestException as e:
            raise APIError(f"POST /projects/{project_id}/annotations failed: {e}") from e

    def upload_dataset_raw(
        self, dataset_id: str, content: str, content_type: str = "text/plain"
    ) -> dict:
        """
        POST /datasets/{dataset_id}/upload
        Content-Type: text/plain
        
        Upload raw text content to dataset (1 sentence per line).
        
        Args:
            dataset_id: Dataset UUID
            content: Raw text content (UTF-8, 1 sentence per line)
            content_type: MIME type (default: "text/plain")
        
        Returns:
            Response dict: {"lines_added": int, "lines_count": int}
        
        Raises:
            APIError: If HTTP request fails
        
        Example:
            >>> content = "Sentence 1.\\nSentence 2.\\nSentence 3."
            >>> result = http.upload_dataset_raw("ds-123", content)
            >>> print(result)
            {"lines_added": 3, "lines_count": 3}
        """
        session = self._ensure_session()
        
        try:
            response = session.post(
                f"{self._base_url}/datasets/{dataset_id}/upload",
                data=content.encode('utf-8'),
                headers={"Content-Type": content_type}
            )
            response.raise_for_status()
        except requests.RequestException as e:
            raise APIError(f"POST /datasets/{dataset_id}/upload failed: {e}") from e
        
        return response.json()

    def upload_dataset_json(
        self, dataset_id: str, payload: dict
    ) -> dict:
        """
        POST /datasets/{dataset_id}/upload
        Content-Type: application/json
        
        Upload sentences as JSON array to dataset.
        
        Args:
            dataset_id: Dataset UUID
            payload: JSON payload with "sentences" key: {"sentences": ["sent1", "sent2", ...]}
        
        Returns:
            Response dict: {"lines_added": int, "lines_count": int}
        
        Raises:
            APIError: If HTTP request fails
        
        Example:
            >>> payload = {"sentences": ["Sentence 1.", "Sentence 2."]}
            >>> result = http.upload_dataset_json("ds-123", payload)
            >>> print(result)
            {"lines_added": 2, "lines_count": 2}
        """
        session = self._ensure_session()
        
        try:
            response = session.post(
                f"{self._base_url}/datasets/{dataset_id}/upload",
                json=payload  # requests automatically sets Content-Type: application/json
            )
            response.raise_for_status()
        except requests.RequestException as e:
            raise APIError(f"POST /datasets/{dataset_id}/upload failed: {e}") from e
        
        return response.json()
