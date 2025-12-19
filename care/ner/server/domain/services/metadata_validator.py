"""
MetadataValidator - Domain service for JSONL metadata validation.

Validates that JSONL headers contain all required fields for self-contained operation.
Part of the Generic Subdomain - Storage Context.
"""

from typing import Any, Optional

from ..exceptions import ValidationError


class MetadataValidator:
    """
    Validates JSONL metadata headers for completeness.
    
    Ensures files are self-contained with all necessary information.
    """
    
    # Required fields for annotation version metadata
    REQUIRED_FIELDS = ["source", "version", "state", "created_at"]
    
    # Optional but recommended fields
    RECOMMENDED_FIELDS = ["stats"]
    
    # Valid states
    VALID_STATES = ["draft", "finalized"]
    
    def validate(self, metadata: dict[str, Any]) -> list[str]:
        """
        Validate metadata completeness.
        
        Args:
            metadata: Metadata dictionary from JSONL header
            
        Returns:
            List of validation warnings (empty if valid)
            
        Raises:
            ValidationError: If required fields are missing
        """
        errors = []
        warnings = []
        
        # Check required fields
        for field in self.REQUIRED_FIELDS:
            if field not in metadata:
                errors.append(f"Missing required field: {field}")
            elif metadata[field] is None:
                errors.append(f"Required field cannot be null: {field}")
        
        if errors:
            raise ValidationError(
                f"Invalid metadata: {'; '.join(errors)}",
                field="metadata",
                value=list(metadata.keys())
            )
        
        # Validate field types
        self._validate_field_types(metadata)
        
        # Check recommended fields
        for field in self.RECOMMENDED_FIELDS:
            if field not in metadata:
                warnings.append(f"Missing recommended field: {field}")
        
        # Validate state value
        if metadata.get("state") not in self.VALID_STATES:
            warnings.append(
                f"Unknown state '{metadata.get('state')}', expected one of: {self.VALID_STATES}"
            )
        
        return warnings
    
    def _validate_field_types(self, metadata: dict[str, Any]) -> None:
        """Validate field types."""
        # source must be string
        if "source" in metadata and not isinstance(metadata["source"], str):
            raise ValidationError(
                "Field 'source' must be a string",
                field="source",
                value=type(metadata["source"]).__name__
            )
        
        # version must be string
        if "version" in metadata and not isinstance(metadata["version"], str):
            raise ValidationError(
                "Field 'version' must be a string",
                field="version",
                value=type(metadata["version"]).__name__
            )
        
        # state must be string
        if "state" in metadata and not isinstance(metadata["state"], str):
            raise ValidationError(
                "Field 'state' must be a string",
                field="state",
                value=type(metadata["state"]).__name__
            )
        
        # created_at must be string (ISO format)
        if "created_at" in metadata and not isinstance(metadata["created_at"], str):
            raise ValidationError(
                "Field 'created_at' must be an ISO format string",
                field="created_at",
                value=type(metadata["created_at"]).__name__
            )
        
        # stats must be dict if present
        if "stats" in metadata and not isinstance(metadata["stats"], dict):
            raise ValidationError(
                "Field 'stats' must be a dictionary",
                field="stats",
                value=type(metadata["stats"]).__name__
            )
    
    def validate_strict(self, metadata: dict[str, Any]) -> None:
        """
        Strict validation that raises on any issue.
        
        Args:
            metadata: Metadata dictionary
            
        Raises:
            ValidationError: If any validation fails
        """
        warnings = self.validate(metadata)
        if warnings:
            raise ValidationError(
                f"Metadata validation warnings: {'; '.join(warnings)}",
                field="metadata"
            )
    
    def is_self_contained(self, metadata: dict[str, Any]) -> bool:
        """
        Check if metadata is self-contained for standalone operation.
        
        Args:
            metadata: Metadata dictionary
            
        Returns:
            True if metadata contains all required information
        """
        try:
            warnings = self.validate(metadata)
            # Self-contained means no warnings either
            return len(warnings) == 0
        except ValidationError:
            return False
    
    def get_missing_fields(self, metadata: dict[str, Any]) -> list[str]:
        """
        Get list of missing required fields.
        
        Args:
            metadata: Metadata dictionary
            
        Returns:
            List of missing field names
        """
        return [
            field for field in self.REQUIRED_FIELDS
            if field not in metadata or metadata[field] is None
        ]
