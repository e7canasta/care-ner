"""
Storage Context - Generic subdomain for file I/O operations.

Provides:
- JSONLStorage: JSONL file operations with metadata headers
- FileSystemAdapter: Path resolution and atomic writes
"""

from .jsonl_storage import JSONLStorage
from .filesystem import FileSystemAdapter

__all__ = ["JSONLStorage", "FileSystemAdapter"]
