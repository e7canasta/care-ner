"""
VersioningService - Domain service for version management.

Handles version numbering, symlink management, and manifest regeneration.
Part of the Supporting Subdomain - Versioning Context.

Key responsibilities:
- Generate next version numbers (v1, v2, v3, etc.)
- Update "latest" symlinks
- Regenerate manifest from JSONL headers (source of truth)
"""

import re
from pathlib import Path
from typing import Optional
from datetime import datetime

from ..value_objects import ProjectId
from ..exceptions import BusinessRuleViolation, ResourceNotFound


class VersioningService:
    """
    Domain service for version management operations.
    
    Provides version numbering and manifest regeneration capabilities.
    Works with the filesystem adapter for symlink and manifest operations.
    """
    
    VERSION_PATTERN = re.compile(r'^v(\d+)$')
    
    def generate_next_version(self, existing_versions: list[str]) -> str:
        """
        Generate next version number based on existing versions.
        
        Args:
            existing_versions: List of existing version names (e.g., ["v1", "v2"])
            
        Returns:
            Next version name (e.g., "v3")
        """
        if not existing_versions:
            return "v1"
        
        max_num = 0
        for version in existing_versions:
            match = self.VERSION_PATTERN.match(version)
            if match:
                max_num = max(max_num, int(match.group(1)))
        
        return f"v{max_num + 1}"
    
    def sort_versions(self, versions: list[str]) -> list[str]:
        """
        Sort version names in ascending order.
        
        Handles both standard (v1, v2, v10) and non-standard version names.
        
        Args:
            versions: List of version names
            
        Returns:
            Sorted list of version names
        """
        def version_key(v: str) -> tuple:
            match = self.VERSION_PATTERN.match(v)
            if match:
                return (0, int(match.group(1)))
            return (1, v)  # Non-standard versions sort after
        
        return sorted(versions, key=version_key)
    
    def get_latest_version(self, versions: list[str]) -> Optional[str]:
        """
        Get the latest (highest) version from a list.
        
        Args:
            versions: List of version names
            
        Returns:
            Latest version name, or None if list is empty
        """
        if not versions:
            return None
        
        sorted_versions = self.sort_versions(versions)
        return sorted_versions[-1]
    
    def is_valid_version_name(self, version: str) -> bool:
        """
        Check if a version name follows the standard format.
        
        Args:
            version: Version name to validate
            
        Returns:
            True if valid format (v1, v2, etc.)
        """
        return bool(self.VERSION_PATTERN.match(version))
    
    def validate_version_transition(
        self, 
        current_version: Optional[str], 
        new_version: str
    ) -> None:
        """
        Validate that a version transition is valid.
        
        Args:
            current_version: Current latest version (None if first)
            new_version: Proposed new version
            
        Raises:
            BusinessRuleViolation: If transition is invalid
        """
        if not self.is_valid_version_name(new_version):
            raise BusinessRuleViolation(
                f"Invalid version name format: {new_version}",
                rule="version_format",
                details={"version": new_version, "expected_format": "v{number}"}
            )
        
        if current_version is None:
            # First version must be v1
            if new_version != "v1":
                raise BusinessRuleViolation(
                    f"First version must be v1, got {new_version}",
                    rule="first_version",
                    details={"version": new_version}
                )
            return
        
        # Extract version numbers
        current_match = self.VERSION_PATTERN.match(current_version)
        new_match = self.VERSION_PATTERN.match(new_version)
        
        if not current_match or not new_match:
            return  # Non-standard versions, skip validation
        
        current_num = int(current_match.group(1))
        new_num = int(new_match.group(1))
        
        if new_num <= current_num:
            raise BusinessRuleViolation(
                f"New version {new_version} must be greater than current {current_version}",
                rule="version_increment",
                details={"current": current_version, "new": new_version}
            )
