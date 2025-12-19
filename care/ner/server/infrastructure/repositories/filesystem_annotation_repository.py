"""
FileSystem Annotation Repository - File-based implementation.

Stores annotations in:
    projects/{project-id}/annotations/
        manifest.json           # Version registry
        {source}/
            draft.jsonl         # Work in progress
            v1.jsonl            # Finalized version
            v2.jsonl
            latest.jsonl        # Symlink → latest version
"""

from pathlib import Path
from typing import Optional
from datetime import datetime
import re

from ...domain.aggregates.annotation_version import AnnotationVersion, Annotation
from ...domain.repositories.annotation_repository import AnnotationRepository
from ...domain.value_objects import ProjectId, AnnotationState
from ...domain.exceptions import StorageError, ResourceNotFound, BusinessRuleViolation

from ..storage.filesystem import FileSystemAdapter
from ..storage.jsonl_storage import JSONLStorage


class FileSystemAnnotationRepository(AnnotationRepository):
    """
    File-based implementation of AnnotationRepository.
    
    Directory structure:
        {base_path}/projects/{project-id}/annotations/
            manifest.json
            {source}/
                draft.jsonl
                v1.jsonl
                latest.jsonl → v1.jsonl
    """
    
    PROJECTS_DIR = "projects"
    ANNOTATIONS_DIR = "annotations"
    MANIFEST_FILE = "manifest.json"
    DRAFT_FILE = "draft.jsonl"
    LATEST_FILE = "latest.jsonl"
    
    def __init__(self, fs: FileSystemAdapter, jsonl: JSONLStorage):
        """
        Initialize repository.
        
        Args:
            fs: FileSystem adapter for I/O operations
            jsonl: JSONL storage for annotation files
        """
        self.fs = fs
        self.jsonl = jsonl
    
    def _annotations_dir(self, project_id: ProjectId) -> Path:
        """Get path to annotations directory."""
        return self.fs.resolve(self.PROJECTS_DIR, str(project_id), self.ANNOTATIONS_DIR)
    
    def _source_dir(self, project_id: ProjectId, source: str) -> Path:
        """Get path to source directory."""
        return self._annotations_dir(project_id) / source
    
    def _draft_path(self, project_id: ProjectId, source: str) -> Path:
        """Get path to draft file."""
        return self._source_dir(project_id, source) / self.DRAFT_FILE
    
    def _version_path(self, project_id: ProjectId, source: str, version: str) -> Path:
        """Get path to version file."""
        return self._source_dir(project_id, source) / f"{version}.jsonl"
    
    def _latest_path(self, project_id: ProjectId, source: str) -> Path:
        """Get path to latest symlink."""
        return self._source_dir(project_id, source) / self.LATEST_FILE
    
    def save_draft(self, project_id: ProjectId, version: AnnotationVersion) -> None:
        """Save draft annotation version."""
        source_dir = self._source_dir(project_id, version.source)
        self.fs.ensure_directory(source_dir)
        
        draft_path = self._draft_path(project_id, version.source)
        
        self.jsonl.write_with_metadata(
            draft_path,
            version.get_metadata_dict(),
            version.get_annotations_list()
        )
    
    def save_annotation(
        self, 
        project_id: ProjectId, 
        source: str, 
        annotation: Annotation
    ) -> None:
        """Save single annotation to draft."""
        draft_path = self._draft_path(project_id, source)
        
        # If draft doesn't exist, create it
        if not self.fs.exists(draft_path):
            version = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT
            )
            version.add_annotation(annotation)
            self.save_draft(project_id, version)
            return
        
        # Load existing draft
        draft = self.find_draft(project_id, source)
        if draft is None:
            raise StorageError(
                f"Failed to load draft for source: {source}",
                path=str(draft_path),
                operation="read"
            )
        
        # Add/update annotation
        draft.add_annotation(annotation)
        
        # Save updated draft
        self.save_draft(project_id, draft)
    
    def finalize_version(
        self, 
        project_id: ProjectId, 
        source: str,
        version_name: Optional[str] = None
    ) -> AnnotationVersion:
        """Finalize draft version."""
        draft = self.find_draft(project_id, source)
        
        if draft is None:
            raise ResourceNotFound("Draft", f"{source}/draft")
        
        # Generate version name if not provided
        if version_name is None:
            version_name = self._next_version_name(project_id, source)
        
        # Finalize the draft
        finalized = draft.finalize(version_name)
        
        # Save finalized version
        version_path = self._version_path(project_id, source, version_name)
        self.jsonl.write_with_metadata(
            version_path,
            finalized.get_metadata_dict(),
            finalized.get_annotations_list()
        )
        
        # Update latest symlink
        latest_path = self._latest_path(project_id, source)
        self.fs.create_symlink(f"{version_name}.jsonl", latest_path)
        
        # Delete draft
        self.delete_draft(project_id, source)
        
        # Update manifest
        self._update_manifest(project_id)
        
        return finalized
    
    def find_version(
        self, 
        project_id: ProjectId, 
        source: str, 
        version: str
    ) -> Optional[AnnotationVersion]:
        """Find specific annotation version."""
        # Handle special version names
        if version == "draft":
            return self.find_draft(project_id, source)
        
        if version == "latest":
            latest_version = self.get_latest_version(project_id, source)
            if latest_version is None:
                return None
            version = latest_version
        
        version_path = self._version_path(project_id, source, version)
        
        if not self.fs.exists(version_path):
            return None
        
        try:
            metadata, records = self.jsonl.read_with_metadata(version_path)
            return AnnotationVersion.from_jsonl_data(metadata, records)
        except (StorageError, Exception):
            return None
    
    def find_draft(
        self, 
        project_id: ProjectId, 
        source: str
    ) -> Optional[AnnotationVersion]:
        """Find draft version for source."""
        draft_path = self._draft_path(project_id, source)
        
        if not self.fs.exists(draft_path):
            return None
        
        try:
            metadata, records = self.jsonl.read_with_metadata(draft_path)
            return AnnotationVersion.from_jsonl_data(metadata, records)
        except (StorageError, Exception):
            return None
    
    def list_sources(self, project_id: ProjectId) -> list[str]:
        """List all annotation sources for project."""
        annotations_dir = self._annotations_dir(project_id)
        
        if not self.fs.exists(annotations_dir):
            return []
        
        return self.fs.list_subdirectories(annotations_dir)
    
    def list_versions(self, project_id: ProjectId, source: str) -> list[str]:
        """List all versions for a source."""
        source_dir = self._source_dir(project_id, source)
        
        if not self.fs.exists(source_dir):
            return []
        
        versions = []
        for filename in self.fs.list_files(source_dir, "*.jsonl"):
            # Skip draft and latest
            if filename in (self.DRAFT_FILE, self.LATEST_FILE):
                continue
            
            # Extract version name
            version = filename.replace(".jsonl", "")
            versions.append(version)
        
        return sorted(versions)
    
    def get_latest_version(
        self, 
        project_id: ProjectId, 
        source: str
    ) -> Optional[str]:
        """Get latest finalized version name."""
        latest_path = self._latest_path(project_id, source)
        
        # Try to resolve symlink
        resolved = self.fs.resolve_symlink(latest_path)
        if resolved:
            return resolved.stem  # Remove .jsonl extension
        
        # Fallback: find highest version number
        versions = self.list_versions(project_id, source)
        if not versions:
            return None
        
        # Sort versions (v1, v2, v3, etc.)
        return self._sort_versions(versions)[-1]
    
    def delete_draft(self, project_id: ProjectId, source: str) -> bool:
        """Delete draft version."""
        draft_path = self._draft_path(project_id, source)
        
        if not self.fs.exists(draft_path):
            return False
        
        return self.fs.delete(draft_path)
    
    # ============================================================
    # Private Methods
    # ============================================================
    
    def _next_version_name(self, project_id: ProjectId, source: str) -> str:
        """Generate next version name (v1, v2, v3, etc.)."""
        versions = self.list_versions(project_id, source)
        
        if not versions:
            return "v1"
        
        # Find highest version number
        max_num = 0
        for v in versions:
            match = re.match(r'v(\d+)', v)
            if match:
                max_num = max(max_num, int(match.group(1)))
        
        return f"v{max_num + 1}"
    
    def _sort_versions(self, versions: list[str]) -> list[str]:
        """Sort version names (v1, v2, v10, etc.)."""
        def version_key(v: str) -> tuple:
            match = re.match(r'v(\d+)', v)
            if match:
                return (0, int(match.group(1)))
            return (1, v)  # Non-standard versions sort after
        
        return sorted(versions, key=version_key)
    
    def save_version(
        self, 
        project_id: ProjectId, 
        version: AnnotationVersion
    ) -> None:
        """
        Save a finalized annotation version directly.
        
        Used for ML imports where versions are created already finalized.
        """
        source_dir = self._source_dir(project_id, version.source)
        self.fs.ensure_directory(source_dir)
        
        # Save version file
        version_path = self._version_path(project_id, version.source, version.version)
        self.jsonl.write_with_metadata(
            version_path,
            version.get_metadata_dict(),
            version.get_annotations_list()
        )
        
        # Update latest symlink
        latest_path = self._latest_path(project_id, version.source)
        self.fs.create_symlink(f"{version.version}.jsonl", latest_path)
        
        # Update manifest
        self._update_manifest(project_id)
    
    def _update_manifest(self, project_id: ProjectId) -> None:
        """Update manifest.json with current state."""
        annotations_dir = self._annotations_dir(project_id)
        manifest_path = annotations_dir / self.MANIFEST_FILE
        
        manifest = {
            "sources": {},
            "updated_at": datetime.now().isoformat()
        }
        
        for source in self.list_sources(project_id):
            versions = self.list_versions(project_id, source)
            latest = self.get_latest_version(project_id, source)
            has_draft = self.fs.exists(self._draft_path(project_id, source))
            
            manifest["sources"][source] = {
                "versions": versions,
                "latest": latest,
                "has_draft": has_draft
            }
        
        self.fs.write_json(manifest_path, manifest)
