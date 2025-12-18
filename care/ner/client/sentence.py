"""Sentence - Immutable rich object with context."""

from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from .client import NERClient
    from .annotation_draft import AnnotationDraft


class Sentence:
    """
    Immutable sentence with embedded context.

    Rich object that knows its position in the dataset and provides
    factory methods for creating/retrieving annotations.

    The sentence itself is immutable - it does not change state.
    Annotations are separate mutable objects (AnnotationDraft).

    Examples:
        >>> sentence = Sentence(index=0, text="John works at Apple", ...)
        >>> sentence.index
        0
        >>> sentence.text
        'John works at Apple'
        >>> draft = sentence.create_annotation("manual")
        >>> draft.add_entity(0, 4, "PER").save()

    Attributes:
        index: Sentence index in dataset (0-based)
        text: Sentence text content
    """

    def __init__(self, index: int, text: str, project_id: str, client: "NERClient"):
        """
        Initialize sentence with embedded context.

        Args:
            index: Sentence index in dataset (0-based)
            text: Sentence text content
            project_id: Parent project UUID (embedded context)
            client: NER client for annotation operations (embedded context)
        """
        self.index = index
        self.text = text
        self._project_id = project_id
        self._client = client

    def get_annotation(self, source: str) -> Optional["AnnotationDraft"]:
        """
        Get existing annotation draft for this sentence.

        Factory method that fetches annotation from client (business operation).
        Domain object speaks business language, doesn't know about HTTP/JSON.

        Args:
            source: Annotation source (e.g., "manual", "ml-spacy")

        Returns:
            AnnotationDraft if exists, None otherwise

        Raises:
            APIError: If operation fails

        Examples:
            >>> draft = sentence.get_annotation("manual")
            >>> if draft:
            ...     draft.add_entity(10, 15, "ORG").save()
        """
        from .annotation_draft import AnnotationDraft

        # Business operation: "get annotation" (not "HTTP GET")
        data = self._client.get_annotation(self._project_id, source, self.index)
        if not data:
            return None

        # Reconstruct domain object from data
        draft = AnnotationDraft(self, source, self._client)
        for e in data['entities']:
            draft.add_entity(e['start'], e['end'], e['label'])
        return draft

    def create_annotation(self, source: str) -> "AnnotationDraft":
        """
        Create new annotation draft for this sentence.

        Factory method that creates an empty AnnotationDraft.
        Does not fetch from backend - creates fresh draft.

        Args:
            source: Annotation source (e.g., "manual", "ml-spacy")

        Returns:
            Empty AnnotationDraft ready for entities

        Examples:
            >>> draft = sentence.create_annotation("manual")
            >>> draft.add_entity(0, 4, "PER") \\
            ...      .add_entity(14, 19, "ORG") \\
            ...      .save()
        """
        from .annotation_draft import AnnotationDraft
        return AnnotationDraft(self, source, self._client)

    def __repr__(self) -> str:
        preview = self.text[:50] + "..." if len(self.text) > 50 else self.text
        return f"<Sentence {self.index}: {preview!r}>"

