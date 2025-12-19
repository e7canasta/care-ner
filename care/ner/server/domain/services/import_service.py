"""
ImportService - Domain service for ML annotation import.

Handles validation and processing of ML-generated annotations.
Part of the Supporting Subdomain - Import Context.

Key responsibilities:
- Validate JSONL format before import
- Validate annotations against project schema
- Extract and preserve model metadata
"""

import json
from typing import Any, Optional

from ..value_objects import EntityClass, EntityState
from ..aggregates.annotation_version import Annotation, AnnotationVersion
from ..exceptions import ValidationError, ParseError, BusinessRuleViolation


class ImportService:
    """
    Domain service for importing ML-generated annotations.
    
    Validates format and schema compliance before creating annotation versions.
    """
    
    def validate_jsonl_format(self, content: str) -> tuple[dict, list[dict]]:
        """
        Validate JSONL content format.
        
        Args:
            content: Raw JSONL content string
            
        Returns:
            Tuple of (metadata dict, list of annotation records)
            
        Raises:
            ParseError: If format is invalid
        """
        lines = content.strip().split('\n')
        
        if not lines:
            raise ParseError(
                "Empty JSONL content",
                error_type="empty_content"
            )
        
        # Parse first line as metadata header
        try:
            first_line = json.loads(lines[0])
        except json.JSONDecodeError as e:
            raise ParseError(
                f"Invalid JSON in header line: {e}",
                line_number=1,
                content=lines[0],
                error_type="json_decode"
            )
        
        if "_meta" not in first_line:
            raise ParseError(
                "First line must contain _meta header",
                line_number=1,
                content=lines[0],
                error_type="missing_header"
            )
        
        metadata = first_line["_meta"]
        
        # Parse remaining lines as annotation records
        records = []
        for i, line in enumerate(lines[1:], start=2):
            line = line.strip()
            if not line:
                continue
            
            try:
                record = json.loads(line)
            except json.JSONDecodeError as e:
                raise ParseError(
                    f"Invalid JSON at line {i}: {e}",
                    line_number=i,
                    content=line,
                    error_type="json_decode"
                )
            
            # Validate record structure
            self._validate_record_structure(record, i)
            records.append(record)
        
        return metadata, records
    
    def _validate_record_structure(self, record: dict, line_number: int) -> None:
        """Validate that a record has required fields."""
        required_fields = ["line", "text", "entities"]
        
        for field in required_fields:
            if field not in record:
                raise ParseError(
                    f"Missing required field '{field}' at line {line_number}",
                    line_number=line_number,
                    error_type="missing_field"
                )
        
        # Validate line number
        if not isinstance(record["line"], int) or record["line"] < 1:
            raise ParseError(
                f"Invalid line number at line {line_number}: must be positive integer",
                line_number=line_number,
                error_type="invalid_line_number"
            )
        
        # Validate text
        if not isinstance(record["text"], str):
            raise ParseError(
                f"Invalid text at line {line_number}: must be string",
                line_number=line_number,
                error_type="invalid_text"
            )
        
        # Validate entities
        if not isinstance(record["entities"], list):
            raise ParseError(
                f"Invalid entities at line {line_number}: must be list",
                line_number=line_number,
                error_type="invalid_entities"
            )
        
        for j, entity in enumerate(record["entities"]):
            self._validate_entity_structure(entity, line_number, j)
    
    def _validate_entity_structure(
        self, 
        entity: Any, 
        line_number: int, 
        entity_index: int
    ) -> None:
        """Validate entity tuple structure."""
        if not isinstance(entity, (list, tuple)) or len(entity) != 3:
            raise ParseError(
                f"Invalid entity at line {line_number}, index {entity_index}: "
                "must be [start, end, label]",
                line_number=line_number,
                error_type="invalid_entity"
            )
        
        start, end, label = entity
        
        if not isinstance(start, int) or start < 0:
            raise ParseError(
                f"Invalid entity start at line {line_number}: must be non-negative integer",
                line_number=line_number,
                error_type="invalid_entity_start"
            )
        
        if not isinstance(end, int) or end <= start:
            raise ParseError(
                f"Invalid entity end at line {line_number}: must be greater than start",
                line_number=line_number,
                error_type="invalid_entity_end"
            )
        
        if not isinstance(label, str) or not label.strip():
            raise ParseError(
                f"Invalid entity label at line {line_number}: must be non-empty string",
                line_number=line_number,
                error_type="invalid_entity_label"
            )
    
    def validate_against_schema(
        self, 
        records: list[dict], 
        entity_classes: list[EntityClass]
    ) -> list[str]:
        """
        Validate annotations against project entity schema.
        
        Args:
            records: List of annotation records
            entity_classes: Project's entity class definitions
            
        Returns:
            List of warning messages (empty if all valid)
            
        Raises:
            ValidationError: If critical validation fails
        """
        warnings = []
        active_codes = {
            ec.code for ec in entity_classes 
            if ec.state == EntityState.ACTIVE
        }
        
        for record in records:
            text = record["text"]
            text_len = len(text)
            
            for entity in record["entities"]:
                start, end, label = entity
                
                # Check label exists in schema
                if label not in active_codes:
                    warnings.append(
                        f"Line {record['line']}: Unknown entity label '{label}'"
                    )
                
                # Check offsets are within text bounds
                if start >= text_len:
                    warnings.append(
                        f"Line {record['line']}: Entity start {start} exceeds text length {text_len}"
                    )
                elif end > text_len:
                    warnings.append(
                        f"Line {record['line']}: Entity end {end} exceeds text length {text_len}"
                    )
        
        return warnings
    
    def extract_model_metadata(self, metadata: dict) -> dict:
        """
        Extract model-specific metadata from import header.
        
        Args:
            metadata: Raw metadata from JSONL header
            
        Returns:
            Normalized model metadata dict
        """
        model_meta = {}
        
        # Standard model fields
        if "model_name" in metadata:
            model_meta["model_name"] = metadata["model_name"]
        if "model_version" in metadata:
            model_meta["model_version"] = metadata["model_version"]
        if "parameters" in metadata:
            model_meta["parameters"] = metadata["parameters"]
        if "confidence_threshold" in metadata:
            model_meta["confidence_threshold"] = metadata["confidence_threshold"]
        
        # Preserve any additional model-specific fields
        model_fields = ["pipeline", "components", "training_data", "metrics"]
        for field in model_fields:
            if field in metadata:
                model_meta[field] = metadata[field]
        
        return model_meta
