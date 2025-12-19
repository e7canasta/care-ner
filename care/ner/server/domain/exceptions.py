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
    """
    Parsing failures with detailed line information.
    
    Error types:
    - json_decode: Invalid JSON syntax
    - missing_header: Missing _meta header in JSONL
    - missing_field: Required field missing in record
    - invalid_field: Field has wrong type or format
    - empty_file: File is empty or has no content
    - schema_violation: Data doesn't match expected schema
    """
    
    ERROR_TYPES = {
        "json_decode": "Invalid JSON syntax",
        "missing_header": "Missing metadata header",
        "missing_field": "Required field missing",
        "invalid_field": "Invalid field value",
        "empty_file": "Empty or missing content",
        "schema_violation": "Schema validation failed",
        "invalid_line_number": "Invalid line number",
        "invalid_text": "Invalid text field",
        "invalid_entities": "Invalid entities format",
        "invalid_entity": "Invalid entity tuple",
        "invalid_entity_start": "Invalid entity start offset",
        "invalid_entity_end": "Invalid entity end offset",
        "invalid_entity_label": "Invalid entity label",
    }
    
    def __init__(
        self, 
        message: str, 
        line_number: Optional[int] = None, 
        content: Optional[str] = None,
        error_type: Optional[str] = None,
        column: Optional[int] = None,
        suggestion: Optional[str] = None
    ):
        error_type = error_type or "parse_error"
        details = {
            "error_type": error_type,
            "error_description": self.ERROR_TYPES.get(error_type, "Unknown parse error")
        }
        if line_number is not None:
            details["line_number"] = line_number
        if column is not None:
            details["column"] = column
        if content:
            details["content"] = content[:100]  # Truncate for safety
        if suggestion:
            details["suggestion"] = suggestion
            
        super().__init__(message, details)
        self.line_number = line_number
        self.content = content
        self.error_type = error_type
        self.column = column
        self.suggestion = suggestion
    
    def __str__(self) -> str:
        """Format error message with location info."""
        parts = [self.message]
        if self.line_number is not None:
            parts.append(f"at line {self.line_number}")
        if self.column is not None:
            parts.append(f"column {self.column}")
        return " ".join(parts)
