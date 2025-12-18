"""
Domain Exceptions - Business rule violations and validation errors.

Exception hierarchy for NER API following DDD patterns.
"""

from typing import Optional, Any


class NERAPIError(Exception):
    """Base exception for all NER API errors."""
    
    def __init__(self, message: str, details: Optional[dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class ValidationError(NERAPIError):
    """Input validation failures - invalid data format or content."""
    
    def __init__(self, message: str, field: Optional[str] = None, value: Any = None):
        details = {}
        if field:
            details["field"] = field
        if value is not None:
            details["value"] = value
        super().__init__(message, details)
        self.field = field
        self.value = value


class BusinessRuleViolation(NERAPIError):
    """Domain business rule violations - valid data but invalid operation."""
    
    def __init__(self, message: str, rule: Optional[str] = None):
        details = {"rule": rule} if rule else {}
        super().__init__(message, details)
        self.rule = rule


class InvalidStateTransition(BusinessRuleViolation):
    """Invalid state machine transitions."""
    
    def __init__(
        self, 
        message: str, 
        current_state: Optional[str] = None, 
        target_state: Optional[str] = None,
        allowed_transitions: Optional[list[str]] = None
    ):
        super().__init__(message, rule="state_transition")
        self.current_state = current_state
        self.target_state = target_state
        self.allowed_transitions = allowed_transitions or []
        self.details.update({
            "current_state": current_state,
            "target_state": target_state,
            "allowed_transitions": self.allowed_transitions
        })


class ResourceNotFound(NERAPIError):
    """Requested resource does not exist."""
    
    def __init__(self, resource_type: str, resource_id: str):
        message = f"{resource_type} not found: {resource_id}"
        super().__init__(message, {"resource_type": resource_type, "resource_id": resource_id})
        self.resource_type = resource_type
        self.resource_id = resource_id


class DuplicateResource(NERAPIError):
    """Resource already exists with same identifier."""
    
    def __init__(self, resource_type: str, identifier: str):
        message = f"{resource_type} already exists: {identifier}"
        super().__init__(message, {"resource_type": resource_type, "identifier": identifier})
        self.resource_type = resource_type
        self.identifier = identifier


class ConcurrencyError(NERAPIError):
    """Concurrent access conflicts."""
    
    def __init__(self, message: str, resource: Optional[str] = None):
        super().__init__(message, {"resource": resource} if resource else {})
        self.resource = resource


class StorageError(NERAPIError):
    """File system operation failures."""
    
    def __init__(self, message: str, path: Optional[str] = None, operation: Optional[str] = None):
        details = {}
        if path:
            details["path"] = path
        if operation:
            details["operation"] = operation
        super().__init__(message, details)
        self.path = path
        self.operation = operation


class ParseError(NERAPIError):
    """Parsing failures with line information."""
    
    def __init__(
        self, 
        message: str, 
        line_number: Optional[int] = None, 
        content: Optional[str] = None,
        error_type: Optional[str] = None
    ):
        details = {"error_type": error_type or "parse_error"}
        if line_number is not None:
            details["line_number"] = line_number
        if content:
            details["content"] = content[:100]  # Truncate for safety
        super().__init__(message, details)
        self.line_number = line_number
        self.content = content
        self.error_type = error_type
