"""
Dataset Entity - Sentences corpus management.

Manages a collection of sentences with append-only semantics
to maintain stable line indices for annotations.

State machine: mutable → frozen
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from ..value_objects import DatasetId, DatasetState
from ..exceptions import InvalidStateTransition, ValidationError


@dataclass
class Dataset:
    """
    Dataset entity for sentence corpus management.
    
    Sentences are stored as a list with 1-based indexing.
    Append-only semantics ensure line numbers remain stable.
    
    State Machine:
        mutable → frozen
    
    Business Rules:
        - mutable: Can append sentences (no edit/delete)
        - frozen: Read-only, no modifications allowed
    """
    
    id: DatasetId
    name: str
    state: DatasetState = DatasetState.MUTABLE
    sentences: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        """Validate dataset on creation."""
        if not self.name or not self.name.strip():
            raise ValidationError("Dataset name cannot be empty", field="name")
    
    @property
    def lines_count(self) -> int:
        """Get total number of sentences."""
        return len(self.sentences)
    
    # ============================================================
    # State Transitions
    # ============================================================
    
    def freeze(self) -> None:
        """
        Freeze dataset to prevent further modifications.
        
        Raises:
            InvalidStateTransition: If already frozen
        """
        if self.state == DatasetState.FROZEN:
            raise InvalidStateTransition(
                "Dataset is already frozen",
                current_state=self.state.value,
                target_state=DatasetState.FROZEN.value,
                allowed_transitions=[]
            )
        
        self.state = DatasetState.FROZEN
        self._touch()
    
    # ============================================================
    # Sentence Management
    # ============================================================
    
    def append_sentences(self, sentences: list[str]) -> int:
        """
        Append sentences to the dataset.
        
        Args:
            sentences: List of sentences to append
            
        Returns:
            Number of sentences added
            
        Raises:
            InvalidStateTransition: If dataset is frozen
        """
        if self.state == DatasetState.FROZEN:
            raise InvalidStateTransition(
                "Cannot modify frozen dataset",
                current_state=self.state.value,
                target_state=None,
                allowed_transitions=[]
            )
        
        # Clean and validate sentences
        cleaned = []
        for sent in sentences:
            sent = sent.strip()
            if sent:  # Skip empty lines
                cleaned.append(sent)
        
        self.sentences.extend(cleaned)
        self._touch()
        
        return len(cleaned)
    
    def append_sentence(self, sentence: str) -> int:
        """
        Append a single sentence.
        
        Args:
            sentence: Sentence to append
            
        Returns:
            Line number of the new sentence (1-indexed)
            
        Raises:
            InvalidStateTransition: If dataset is frozen
            ValidationError: If sentence is empty
        """
        sentence = sentence.strip()
        if not sentence:
            raise ValidationError("Sentence cannot be empty", field="sentence")
        
        if self.state == DatasetState.FROZEN:
            raise InvalidStateTransition(
                "Cannot modify frozen dataset",
                current_state=self.state.value,
                target_state=None,
                allowed_transitions=[]
            )
        
        self.sentences.append(sentence)
        self._touch()
        
        return len(self.sentences)  # 1-indexed line number
    
    def get_sentence(self, line: int) -> str:
        """
        Get sentence by 1-indexed line number.
        
        Args:
            line: Line number (1-indexed)
            
        Returns:
            Sentence text
            
        Raises:
            ValidationError: If line number is out of bounds
        """
        if line < 1:
            raise ValidationError(
                f"Line number must be positive, got {line}",
                field="line",
                value=line
            )
        
        if line > len(self.sentences):
            raise ValidationError(
                f"Line {line} out of bounds (1-{len(self.sentences)})",
                field="line",
                value=line
            )
        
        return self.sentences[line - 1]
    
    def get_sentences_range(self, start: int, end: int) -> list[tuple[int, str]]:
        """
        Get a range of sentences with their line numbers.
        
        Args:
            start: Start line (1-indexed, inclusive)
            end: End line (1-indexed, inclusive)
            
        Returns:
            List of (line_number, sentence) tuples
        """
        start = max(1, start)
        end = min(len(self.sentences), end)
        
        return [
            (i, self.sentences[i - 1])
            for i in range(start, end + 1)
        ]
    
    def iter_sentences(self):
        """
        Iterate over sentences with line numbers.
        
        Yields:
            Tuples of (line_number, sentence)
        """
        for i, sentence in enumerate(self.sentences, start=1):
            yield i, sentence
    
    # ============================================================
    # Serialization
    # ============================================================
    
    def to_dict(self) -> dict:
        """Serialize dataset metadata to dictionary."""
        return {
            "id": str(self.id),
            "name": self.name,
            "state": self.state.value,
            "lines_count": self.lines_count,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }
    
    @classmethod
    def from_dict(cls, data: dict, sentences: Optional[list[str]] = None) -> "Dataset":
        """
        Deserialize dataset from dictionary.
        
        Args:
            data: Metadata dictionary
            sentences: Optional list of sentences (loaded separately)
        """
        return cls(
            id=DatasetId(data["id"]),
            name=data["name"],
            state=DatasetState(data["state"]),
            sentences=sentences or [],
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
        )
    
    def to_text(self) -> str:
        """Serialize sentences to plain text (1 per line)."""
        return '\n'.join(self.sentences)
    
    @classmethod
    def sentences_from_text(cls, text: str) -> list[str]:
        """Parse sentences from plain text."""
        return [line.strip() for line in text.splitlines() if line.strip()]
    
    # ============================================================
    # Private Methods
    # ============================================================
    
    def _touch(self) -> None:
        """Update the updated_at timestamp."""
        self.updated_at = datetime.now()
