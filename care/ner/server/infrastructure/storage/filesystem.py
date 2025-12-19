"""
FileSystem Adapter - Path resolution and atomic file operations.

Provides infrastructure for file-native storage with:
- Relative path resolution (portability)
- Atomic writes (data integrity)
- Directory management
- Symlink handling for "latest" pointers
"""

import os
import json
import shutil
import tempfile
from pathlib import Path
from typing import Any, Optional

from ...domain.exceptions import StorageError


class FileSystemAdapter:
    """
    File system operations adapter.
    
    All paths are relative to base_path for portability.
    Supports atomic writes and symlink management.
    """
    
    def __init__(self, base_path: Path | str):
        """
        Initialize filesystem adapter.
        
        Args:
            base_path: Root directory for all operations
        """
        self.base_path = Path(base_path)
    
    def resolve(self, *parts: str) -> Path:
        """
        Resolve path parts relative to base_path.
        
        Args:
            *parts: Path components to join
            
        Returns:
            Absolute path
        """
        return self.base_path.joinpath(*parts)
    
    def relative_to_base(self, path: Path) -> Path:
        """
        Get path relative to base_path.
        
        Args:
            path: Absolute path
            
        Returns:
            Relative path from base_path
        """
        return path.relative_to(self.base_path)
    
    def ensure_directory(self, path: Path | str) -> Path:
        """
        Ensure directory exists, creating if necessary.
        
        Args:
            path: Directory path (relative or absolute)
            
        Returns:
            Absolute path to directory
        """
        if not Path(path).is_absolute():
            path = self.base_path / path
        else:
            path = Path(path)
        
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    def exists(self, path: Path | str) -> bool:
        """Check if path exists."""
        if not Path(path).is_absolute():
            path = self.base_path / path
        return Path(path).exists()
    
    def is_file(self, path: Path | str) -> bool:
        """Check if path is a file."""
        if not Path(path).is_absolute():
            path = self.base_path / path
        return Path(path).is_file()
    
    def is_directory(self, path: Path | str) -> bool:
        """Check if path is a directory."""
        if not Path(path).is_absolute():
            path = self.base_path / path
        return Path(path).is_dir()
    
    def list_directory(self, path: Path | str) -> list[str]:
        """
        List contents of directory.
        
        Args:
            path: Directory path
            
        Returns:
            List of entry names
        """
        if not Path(path).is_absolute():
            path = self.base_path / path
        
        path = Path(path)
        if not path.exists():
            return []
        
        return [entry.name for entry in path.iterdir()]
    
    def list_subdirectories(self, path: Path | str) -> list[str]:
        """
        List only subdirectories.
        
        Args:
            path: Directory path
            
        Returns:
            List of subdirectory names
        """
        if not Path(path).is_absolute():
            path = self.base_path / path
        
        path = Path(path)
        if not path.exists():
            return []
        
        return [entry.name for entry in path.iterdir() if entry.is_dir()]
    
    def list_files(self, path: Path | str, pattern: str = "*") -> list[str]:
        """
        List files matching pattern.
        
        Args:
            path: Directory path
            pattern: Glob pattern (default: all files)
            
        Returns:
            List of file names
        """
        if not Path(path).is_absolute():
            path = self.base_path / path
        
        path = Path(path)
        if not path.exists():
            return []
        
        return [f.name for f in path.glob(pattern) if f.is_file()]
    
    def write_json(self, path: Path | str, data: dict[str, Any]) -> None:
        """
        Write JSON file atomically.
        
        Args:
            path: Target file path
            data: Data to serialize
        """
        if not Path(path).is_absolute():
            path = self.base_path / path
        
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            # Atomic write pattern
            fd, temp_path = tempfile.mkstemp(
                dir=path.parent,
                prefix=".tmp_",
                suffix=".json"
            )
            
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                
                os.replace(temp_path, path)
                
            except Exception:
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
                raise
                
        except OSError as e:
            raise StorageError(
                f"Failed to write JSON file: {e}",
                path=str(path),
                operation="write"
            )
    
    def read_json(self, path: Path | str) -> dict[str, Any]:
        """
        Read JSON file.
        
        Args:
            path: File path
            
        Returns:
            Parsed JSON data
        """
        if not Path(path).is_absolute():
            path = self.base_path / path
        
        path = Path(path)
        
        if not path.exists():
            raise StorageError(
                f"File not found: {path}",
                path=str(path),
                operation="read"
            )
        
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError as e:
            raise StorageError(
                f"Invalid JSON in file: {e}",
                path=str(path),
                operation="read"
            )
        except OSError as e:
            raise StorageError(
                f"Failed to read file: {e}",
                path=str(path),
                operation="read"
            )
    
    def write_text(self, path: Path | str, content: str) -> None:
        """
        Write text file atomically.
        
        Args:
            path: Target file path
            content: Text content
        """
        if not Path(path).is_absolute():
            path = self.base_path / path
        
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            fd, temp_path = tempfile.mkstemp(
                dir=path.parent,
                prefix=".tmp_",
                suffix=".txt"
            )
            
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    f.write(content)
                
                os.replace(temp_path, path)
                
            except Exception:
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
                raise
                
        except OSError as e:
            raise StorageError(
                f"Failed to write text file: {e}",
                path=str(path),
                operation="write"
            )
    
    def read_text(self, path: Path | str) -> str:
        """
        Read text file.
        
        Args:
            path: File path
            
        Returns:
            File content
        """
        if not Path(path).is_absolute():
            path = self.base_path / path
        
        path = Path(path)
        
        if not path.exists():
            raise StorageError(
                f"File not found: {path}",
                path=str(path),
                operation="read"
            )
        
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return f.read()
        except OSError as e:
            raise StorageError(
                f"Failed to read file: {e}",
                path=str(path),
                operation="read"
            )
    
    def read_lines(self, path: Path | str) -> list[str]:
        """
        Read text file as lines.
        
        Args:
            path: File path
            
        Returns:
            List of lines (without newlines)
        """
        content = self.read_text(path)
        return content.splitlines()
    
    def append_line(self, path: Path | str, line: str) -> None:
        """
        Append a line to text file.
        
        Args:
            path: File path
            line: Line to append (newline added automatically)
        """
        if not Path(path).is_absolute():
            path = self.base_path / path
        
        path = Path(path)
        
        try:
            with open(path, 'a', encoding='utf-8') as f:
                f.write(line + '\n')
        except OSError as e:
            raise StorageError(
                f"Failed to append to file: {e}",
                path=str(path),
                operation="append"
            )
    
    def append_lines(self, path: Path | str, lines: list[str]) -> None:
        """
        Append multiple lines to text file.
        
        Args:
            path: File path
            lines: Lines to append
        """
        if not Path(path).is_absolute():
            path = self.base_path / path
        
        path = Path(path)
        
        try:
            with open(path, 'a', encoding='utf-8') as f:
                for line in lines:
                    f.write(line + '\n')
        except OSError as e:
            raise StorageError(
                f"Failed to append to file: {e}",
                path=str(path),
                operation="append"
            )
    
    def delete(self, path: Path | str) -> bool:
        """
        Delete file or empty directory.
        
        Args:
            path: Path to delete
            
        Returns:
            True if deleted, False if not found
        """
        if not Path(path).is_absolute():
            path = self.base_path / path
        
        path = Path(path)
        
        if not path.exists():
            return False
        
        try:
            if path.is_file() or path.is_symlink():
                path.unlink()
            else:
                path.rmdir()
            return True
        except OSError as e:
            raise StorageError(
                f"Failed to delete: {e}",
                path=str(path),
                operation="delete"
            )
    
    def delete_recursive(self, path: Path | str) -> bool:
        """
        Delete directory and all contents.
        
        Args:
            path: Directory path
            
        Returns:
            True if deleted, False if not found
        """
        if not Path(path).is_absolute():
            path = self.base_path / path
        
        path = Path(path)
        
        if not path.exists():
            return False
        
        try:
            shutil.rmtree(path)
            return True
        except OSError as e:
            raise StorageError(
                f"Failed to delete directory: {e}",
                path=str(path),
                operation="delete"
            )
    
    def create_symlink(self, target: str, link_path: Path | str) -> None:
        """
        Create symbolic link (relative).
        
        Args:
            target: Target path (relative to link location)
            link_path: Path for the symlink
        """
        if not Path(link_path).is_absolute():
            link_path = self.base_path / link_path
        
        link_path = Path(link_path)
        
        try:
            # Remove existing symlink if present
            if link_path.is_symlink():
                link_path.unlink()
            
            link_path.symlink_to(target)
            
        except OSError as e:
            raise StorageError(
                f"Failed to create symlink: {e}",
                path=str(link_path),
                operation="symlink"
            )
    
    def resolve_symlink(self, path: Path | str) -> Optional[Path]:
        """
        Resolve symlink to actual target.
        
        Args:
            path: Symlink path
            
        Returns:
            Resolved path, or None if not a symlink
        """
        if not Path(path).is_absolute():
            path = self.base_path / path
        
        path = Path(path)
        
        if not path.is_symlink():
            return None
        
        try:
            return path.resolve()
        except OSError:
            return None
    
    def copy_directory(self, src: Path | str, dst: Path | str) -> None:
        """
        Copy directory recursively.
        
        Args:
            src: Source directory
            dst: Destination directory
        """
        if not Path(src).is_absolute():
            src = self.base_path / src
        if not Path(dst).is_absolute():
            dst = self.base_path / dst
        
        try:
            shutil.copytree(src, dst)
        except OSError as e:
            raise StorageError(
                f"Failed to copy directory: {e}",
                path=str(src),
                operation="copy"
            )
