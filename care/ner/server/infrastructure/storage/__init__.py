"""
Storage Context - Generic subdomain for file I/O operations.

Provides:
- JSONLStorage: JSONL file operations with metadata headers
- FileSystemAdapter: Path resolution and atomic writes
- FileLock: Concurrency control for file operations
"""

from .jsonl_storage import JSONLStorage
from .filesystem import FileSystemAdapter
from .file_lock import FileLock, file_lock

__all__ = ["JSONLStorage", "FileSystemAdapter", "FileLock", "file_lock"]
