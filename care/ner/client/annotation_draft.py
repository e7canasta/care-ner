"""AnnotationDraft - Builder pattern for annotations."""

from typing import TYPE_CHECKING

from .models import Entity

if TYPE_CHECKING:
    from .sentence import Sentence
    from .client import NERClient


class AnnotationDraft:
    """
    Mutable annotation draft (Builder + Active Record pattern).

    Provides fluent API for building annotations with method chaining.
    Knows how to persist itself via embedded client (Active Record).

    The draft is mutable - entities can be added/modified before saving.
    Use .save() to persist changes to the backend.

    Examples:
        >>> draft = sentence.create_annotation("manual")
        >>> draft.add_entity(0, 4, "PER") \\
        ...      .add_entity(14, 19, "ORG") \\
        ...      .save()

    Attributes:
        entities: List of Entity objects in this draft
    """

    def __init__(self, sentence: "Sentence", source: str, client: "NERClient"):
        """
        Initialize annotation draft.

        Args:
            sentence: Parent sentence object (provides context)
            source: Annotation source (e.g., "manual", "ml-spacy")
            client: NER client for persistence operations
        """
        self._sentence = sentence
        self._source = source
        self._client = client
        self._entities: list[Entity] = []

    @property
    def entities(self) -> list[Entity]:
        """Get list of entities (read-only access)."""
        return self._entities.copy()

    def add_entity(self, start: int, end: int, label: str) -> "AnnotationDraft":
        """
        Add an entity to the annotation draft.

        Args:
            start: Start character index (inclusive, >= 0)
            end: End character index (exclusive, must be > start)
            label: Entity class label (e.g., "PER", "ORG")

        Returns:
            Self for method chaining

        Raises:
            ValueError: If entity span is invalid (via Pydantic validation)

        Examples:
            >>> draft.add_entity(0, 4, "PER")
            <AnnotationDraft with 1 entities>
            >>> draft.add_entity(0, 4, "PER").add_entity(10, 15, "ORG")
            <AnnotationDraft with 2 entities>
        """
        self._entities.append(Entity(start=start, end=end, label=label))
        return self  # Method chaining

    def save(self) -> None:
        """
        Save annotation (Active Record pattern).

        Persists the current draft via embedded client.
        Speaks business language: "save", not "HTTP POST".
        Domain object doesn't know about HTTP, JSON, sockets, files.

        Raises:
            APIError: If operation fails

        Examples:
            >>> draft.add_entity(0, 4, "PER").save()
            >>> # Modify and save again
            >>> draft.add_entity(10, 15, "ORG").save()
        """
        # Business operation: "save annotation" (not "HTTP POST")
        self._client.save_annotation(
            project_id=self._sentence._project_id,
            source=self._source,
            sentence_index=self._sentence.index,
            entities=self._entities
        )

    def __repr__(self) -> str:
        return f"<AnnotationDraft with {len(self._entities)} entities>"

