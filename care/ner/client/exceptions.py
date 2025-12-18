"""Custom exceptions for NER client."""


class NERClientError(Exception):
    """Base exception for NER client operations."""


class AnnotationNotFoundError(NERClientError):
    """Raised when annotation is not found for a sentence."""


class InvalidEntityError(NERClientError):
    """Raised when entity span is invalid."""


class APIError(NERClientError):
    """Raised when API returns an error."""
