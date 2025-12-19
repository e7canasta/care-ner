"""
ExportService - Domain service for annotation export.

Handles export to various formats with proper metadata inclusion.
Part of the Supporting Subdomain - Export Context.

Key responsibilities:
- Export to SpaCy format
- Sparse export (only annotated sentences)
- Version-specific filtering
- Metadata inclusion
"""

from typing import Optional, Any

from typing import TYPE_CHECKING

from ..aggregates.annotation_version import AnnotationVersion
from ..value_objects import SpacyFormat, SpacyExample

if TYPE_CHECKING:
    from ..aggregates.project import Project


class ExportService:
    """
    Domain service for exporting annotations to various formats.
    
    Supports SpaCy format with options for sparse export and metadata.
    """
    
    def export_to_spacy(
        self,
        version: AnnotationVersion,
        project: Optional["Project"] = None,
        include_metadata: bool = True,
        sparse: bool = True
    ) -> SpacyFormat:
        """
        Export annotations to SpaCy training format.
        
        Args:
            version: Annotation version to export
            project: Project for metadata (optional)
            include_metadata: Include project metadata in export
            sparse: Only include annotated sentences (preserving indices)
            
        Returns:
            SpacyFormat with examples and metadata
        """
        # Build examples
        examples = []
        for annotation in version.iter_annotations():
            example = SpacyExample(
                text=annotation.text,
                entities=tuple(e.to_tuple() for e in annotation.entities),
                line=annotation.line  # Preserve original line index
            )
            examples.append(example)
        
        # Build metadata
        meta = {}
        if include_metadata:
            meta = self._build_metadata(version, project)
        
        return SpacyFormat(
            examples=tuple(examples),
            meta=meta
        )
    
    def export_version_specific(
        self,
        version: AnnotationVersion,
        project: Optional["Project"] = None,
        include_metadata: bool = True
    ) -> SpacyFormat:
        """
        Export only annotations from a specific version.
        
        This is the same as export_to_spacy but explicitly named
        for version-specific filtering use case.
        
        Args:
            version: Specific version to export
            project: Project for metadata
            include_metadata: Include metadata in export
            
        Returns:
            SpacyFormat with version-specific annotations
        """
        return self.export_to_spacy(
            version=version,
            project=project,
            include_metadata=include_metadata,
            sparse=True
        )
    
    def _build_metadata(
        self, 
        version: AnnotationVersion, 
        project: Optional["Project"]
    ) -> dict[str, Any]:
        """Build metadata dictionary for export."""
        meta = {
            "source": version.source,
            "version": version.version,
            "state": version.state.value,
            "stats": {
                "examples": version.annotation_count,
                "entities": version.entity_count,
            }
        }
        
        if project:
            meta["project"] = project.name
            meta["entity_classes"] = [
                {"code": ec.code, "label": ec.label}
                for ec in project.get_active_entity_classes()
            ]
        
        if version.metadata:
            # Include model metadata if present
            if version.metadata.model_name:
                meta["model_name"] = version.metadata.model_name
            if version.metadata.model_version:
                meta["model_version"] = version.metadata.model_version
            if version.metadata.parameters:
                meta["parameters"] = version.metadata.parameters
        
        return meta
    
    def format_for_training(self, spacy_format: SpacyFormat) -> list[tuple[str, dict]]:
        """
        Convert to spaCy's native training format.
        
        Returns list of (text, {"entities": [(start, end, label), ...]}) tuples
        that can be used directly with spaCy's training utilities.
        
        Args:
            spacy_format: SpacyFormat to convert
            
        Returns:
            List of (text, annotations) tuples
        """
        training_data = []
        for example in spacy_format.examples:
            annotations = {"entities": list(example.entities)}
            training_data.append((example.text, annotations))
        return training_data
