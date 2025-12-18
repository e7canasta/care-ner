"""NER Client - Fluent API for NER annotation operations."""

from .client import NERClient
from .project import Project
from .dataset import Dataset
from .sentence import Sentence
from .annotation_draft import AnnotationDraft
from .models import Entity
from .exceptions import (
    NERClientError,
    AnnotationNotFoundError,
    InvalidEntityError,
    APIError,
)

# HTTPClient is internal (not exported) - users only see NERClient
# NERClient is the bridge between domain objects and HTTP transport

__all__ = [
    "NERClient",
    "Project",
    "Dataset",
    "Sentence",
    "AnnotationDraft",
    "Entity",
    "NERClientError",
    "AnnotationNotFoundError",
    "InvalidEntityError",
    "APIError",
]

