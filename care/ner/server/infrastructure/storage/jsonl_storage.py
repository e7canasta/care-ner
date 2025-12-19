"""
JSONL Storage - File operations for JSONL format with metadata headers.

Implements the file-native storage pattern where JSONL files are self-contained
with metadata in the first line (_meta header).

Key features:
- Atomic writes using temp file + rename pattern
- Metadata header as first line for portability
- Append operations for draft annotations
- Round-trip consistency (serialize/deserialize preserves data)
"""

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Optional
from datetime import datetime

from ...domain.exceptions import StorageError, ParseError


class JSONLStorage:
    """
    JSONL file storage with metadata header support.
    
    File format:
    - Line 1: {"_meta": {...}} - Metadata header (required)
    - Line 2+: Individual JSON records (annotations)
    
    All operations are designed to be atomic and preserve data integrity.
    """
    
    def __init__(self, base_path: Optional[Path] = None):
        """
        Initialize JSONL storage.
        
        Args:
            base_path: Base directory for relative path resolution.
                      If None, paths are used as-is.
        """
        self.base_path = Path(base_path) if base_path else None
    
    def _resolve_path(self, path: Path | str) -> Path:
        """Resolve path relative to base_path if set."""
        path = Path(path)
        if self.base_path and not path.is_absolute():
            return self.base_path / path
        return path
    
    def write_with_metadata(
        self, 
        path: Path | str, 
        metadata: dict[str, Any], 
        records: list[dict[str, Any]]
    ) -> None:
        """
        Write JSONL file with metadata header.
        
        Uses atomic write pattern (temp file + rename) to prevent corruption.
        
        Args:
            path: Target file path
            metadata: Metadata to store in _meta header
            records: List of records to write after header
            
        Raises:
            StorageError: If write operation fails
        """
        resolved_path = self._resolve_path(path)
        
        try:
            # Ensure parent directory exists
            resolved_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Write to temp file first (atomic write pattern)
            fd, temp_path = tempfile.mkstemp(
                dir=resolved_path.parent,
                prefix=".tmp_",
                suffix=".jsonl"
            )
            
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    # Write metadata header
                    meta_line = json.dumps({"_meta": metadata}, ensure_ascii=False)
                    f.write(meta_line + '\n')
                    
                    # Write records
                    for record in records:
                        line = json.dumps(record, ensure_ascii=False)
                        f.write(line + '\n')
                
                # Atomic rename
                os.replace(temp_path, resolved_path)
                
            except Exception:
                # Clean up temp file on error
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
                raise
                
        except OSError as e:
            raise StorageError(
                f"Failed to write JSONL file: {e}",
                path=str(resolved_path),
                operation="write"
            )
    
    def read_with_metadata(
        self, 
        path: Path | str
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """
        Read JSONL file and extract metadata header.
        
        Args:
            path: File path to read
            
        Returns:
            Tuple of (metadata dict, list of records)
            
        Raises:
            StorageError: If file cannot be read
            ParseError: If file format is invalid
        """
        resolved_path = self._resolve_path(path)
        
        if not resolved_path.exists():
            raise StorageError(
                f"File not found: {resolved_path}",
                path=str(resolved_path),
                operation="read"
            )
        
        try:
            metadata = None
            records = []
            
            with open(resolved_path, 'r', encoding='utf-8') as f:
                for line_num, line in enumerate(f, start=1):
                    line = line.strip()
                    if not line:
                        continue
                    
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError as e:
                        raise ParseError(
                            f"Invalid JSON at line {line_num}: {e}",
                            line_number=line_num,
                            content=line,
                            error_type="json_decode"
                        )
                    
                    # First line should be metadata header
                    if line_num == 1:
                        if isinstance(data, dict) and "_meta" in data:
                            metadata = data["_meta"]
                        else:
                            raise ParseError(
                                "First line must contain _meta header",
                                line_number=1,
                                content=line,
                                error_type="missing_header"
                            )
                    else:
                        records.append(data)
            
            if metadata is None:
                raise ParseError(
                    "Empty file or missing metadata header",
                    error_type="empty_file"
                )
            
            return metadata, records
            
        except OSError as e:
            raise StorageError(
                f"Failed to read JSONL file: {e}",
                path=str(resolved_path),
                operation="read"
            )
    
    def append_record(self, path: Path | str, record: dict[str, Any]) -> None:
        """
        Append a single record to existing JSONL file.
        
        Args:
            path: File path to append to
            record: Record to append
            
        Raises:
            StorageError: If append operation fails
        """
        resolved_path = self._resolve_path(path)
        
        if not resolved_path.exists():
            raise StorageError(
                f"Cannot append to non-existent file: {resolved_path}",
                path=str(resolved_path),
                operation="append"
            )
        
        try:
            with open(resolved_path, 'a', encoding='utf-8') as f:
                line = json.dumps(record, ensure_ascii=False)
                f.write(line + '\n')
                
        except OSError as e:
            raise StorageError(
                f"Failed to append to JSONL file: {e}",
                path=str(resolved_path),
                operation="append"
            )
    
    def update_record(
        self, 
        path: Path | str, 
        line_key: str,
        line_value: Any,
        updated_record: dict[str, Any]
    ) -> bool:
        """
        Update a specific record in JSONL file by key match.
        
        Reads entire file, updates matching record, writes back atomically.
        
        Args:
            path: File path
            line_key: Key to match (e.g., "line")
            line_value: Value to match
            updated_record: New record data
            
        Returns:
            True if record was found and updated, False otherwise
            
        Raises:
            StorageError: If operation fails
        """
        resolved_path = self._resolve_path(path)
        
        try:
            metadata, records = self.read_with_metadata(resolved_path)
            
            # Find and update matching record
            found = False
            for i, record in enumerate(records):
                if record.get(line_key) == line_value:
                    records[i] = updated_record
                    found = True
                    break
            
            if not found:
                return False
            
            # Write back atomically
            self.write_with_metadata(resolved_path, metadata, records)
            return True
            
        except (StorageError, ParseError):
            raise
    
    def read_metadata_only(self, path: Path | str) -> dict[str, Any]:
        """
        Read only the metadata header from JSONL file.
        
        More efficient than read_with_metadata when only metadata is needed.
        
        Args:
            path: File path
            
        Returns:
            Metadata dictionary
            
        Raises:
            StorageError: If file cannot be read
            ParseError: If header is invalid
        """
        resolved_path = self._resolve_path(path)
        
        if not resolved_path.exists():
            raise StorageError(
                f"File not found: {resolved_path}",
                path=str(resolved_path),
                operation="read"
            )
        
        try:
            with open(resolved_path, 'r', encoding='utf-8') as f:
                first_line = f.readline().strip()
                
                if not first_line:
                    raise ParseError(
                        "Empty file",
                        error_type="empty_file"
                    )
                
                try:
                    data = json.loads(first_line)
                except json.JSONDecodeError as e:
                    raise ParseError(
                        f"Invalid JSON in header: {e}",
                        line_number=1,
                        content=first_line,
                        error_type="json_decode"
                    )
                
                if not isinstance(data, dict) or "_meta" not in data:
                    raise ParseError(
                        "First line must contain _meta header",
                        line_number=1,
                        content=first_line,
                        error_type="missing_header"
                    )
                
                return data["_meta"]
                
        except OSError as e:
            raise StorageError(
                f"Failed to read JSONL header: {e}",
                path=str(resolved_path),
                operation="read"
            )
    
    def create_empty_with_metadata(
        self, 
        path: Path | str, 
        metadata: dict[str, Any]
    ) -> None:
        """
        Create a new JSONL file with only metadata header.
        
        Useful for initializing draft files.
        
        Args:
            path: Target file path
            metadata: Metadata for header
        """
        self.write_with_metadata(path, metadata, [])
    
    @staticmethod
    def format_record(record: dict[str, Any], pretty: bool = False) -> str:
        """
        Format a record as JSON string.
        
        Args:
            record: Record to format
            pretty: If True, use indentation for readability
            
        Returns:
            JSON string
        """
        if pretty:
            return json.dumps(record, ensure_ascii=False, indent=2)
        return json.dumps(record, ensure_ascii=False)
    
    @staticmethod
    def parse_record(line: str) -> dict[str, Any]:
        """
        Parse a JSON line into a record.
        
        Args:
            line: JSON string to parse
            
        Returns:
            Parsed dictionary
            
        Raises:
            ParseError: If JSON is invalid
        """
        try:
            return json.loads(line.strip())
        except json.JSONDecodeError as e:
            raise ParseError(
                f"Invalid JSON: {e}",
                content=line,
                error_type="json_decode"
            )
