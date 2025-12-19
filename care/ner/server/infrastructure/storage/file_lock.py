"""
File Locking - Concurrency control for file operations.

Provides file-based locking to prevent concurrent write conflicts.
Uses fcntl on Unix systems for advisory locking.
"""

import fcntl
import os
from pathlib import Path
from typing import Optional
from contextlib import contextmanager
from datetime import datetime, timedelta

from ...domain.exceptions import ConcurrencyError


class FileLock:
    """
    File-based lock for concurrent access control.
    
    Uses fcntl advisory locking on Unix systems.
    Creates a .lock file alongside the target file.
    """
    
    LOCK_SUFFIX = ".lock"
    DEFAULT_TIMEOUT = 10.0  # seconds
    
    def __init__(self, path: Path | str, timeout: float = DEFAULT_TIMEOUT):
        """
        Initialize file lock.
        
        Args:
            path: Path to the file to lock
            timeout: Maximum time to wait for lock (seconds)
        """
        self.path = Path(path)
        self.lock_path = self.path.with_suffix(self.path.suffix + self.LOCK_SUFFIX)
        self.timeout = timeout
        self._lock_fd: Optional[int] = None
    
    def acquire(self, blocking: bool = True) -> bool:
        """
        Acquire the lock.
        
        Args:
            blocking: If True, wait for lock; if False, fail immediately
            
        Returns:
            True if lock acquired, False if non-blocking and lock unavailable
            
        Raises:
            ConcurrencyError: If timeout exceeded while waiting
        """
        # Ensure parent directory exists
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Open or create lock file
        self._lock_fd = os.open(
            str(self.lock_path),
            os.O_RDWR | os.O_CREAT,
            0o644
        )
        
        try:
            if blocking:
                # Try to acquire with timeout
                start_time = datetime.now()
                while True:
                    try:
                        fcntl.flock(self._lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        return True
                    except BlockingIOError:
                        elapsed = (datetime.now() - start_time).total_seconds()
                        if elapsed >= self.timeout:
                            self._cleanup()
                            raise ConcurrencyError(
                                f"Timeout waiting for lock on {self.path}",
                                resource=str(self.path),
                                operation="lock"
                            )
                        # Brief sleep before retry
                        import time
                        time.sleep(0.1)
            else:
                # Non-blocking attempt
                try:
                    fcntl.flock(self._lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return True
                except BlockingIOError:
                    self._cleanup()
                    return False
                    
        except Exception as e:
            self._cleanup()
            if isinstance(e, ConcurrencyError):
                raise
            raise ConcurrencyError(
                f"Failed to acquire lock: {e}",
                resource=str(self.path),
                operation="lock"
            )
    
    def release(self) -> None:
        """Release the lock."""
        if self._lock_fd is not None:
            try:
                fcntl.flock(self._lock_fd, fcntl.LOCK_UN)
            except Exception:
                pass
            self._cleanup()
    
    def _cleanup(self) -> None:
        """Clean up file descriptor."""
        if self._lock_fd is not None:
            try:
                os.close(self._lock_fd)
            except Exception:
                pass
            self._lock_fd = None
    
    def __enter__(self) -> "FileLock":
        """Context manager entry."""
        self.acquire()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit."""
        self.release()


@contextmanager
def file_lock(path: Path | str, timeout: float = FileLock.DEFAULT_TIMEOUT):
    """
    Context manager for file locking.
    
    Usage:
        with file_lock(path):
            # Critical section
            write_to_file(path)
    
    Args:
        path: Path to lock
        timeout: Maximum wait time
        
    Yields:
        FileLock instance
    """
    lock = FileLock(path, timeout)
    try:
        lock.acquire()
        yield lock
    finally:
        lock.release()
