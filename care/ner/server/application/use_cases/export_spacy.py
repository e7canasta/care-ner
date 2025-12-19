"""
Export SpaCy Use Case - Handles export to SpaCy training format.
"""

from dataclasses import dataclass
from typing import Optional, Any
import json

from ...domain.value_objects import ProjectId
from ...domain.repositories.project_repository import ProjectRepository
from ...domain.repositories.annotation_repository import AnnotationRepository
from ...domain.exceptions import ResourceNotFound


@dataclass
class ExportSpacyQuery:
    """Query for SpaCy export."""
    project_id: str
    source: str = "manual"
    version: str = "latest"
    include_metadata: bool = True


@dataclass
class SpacyExport:
    """SpaCy export result."""
    examples: list[dict]
    meta: dict
    
    def to_json(self, pretty: bool = False) -> str:
        """Serialize to JSON string."""
        data = {
            "examples": self.examples,
            "meta": self.meta
        }
        if pretty:
            return json.dumps(data, ensure_ascii=False, indent=2)
        return json.dumps(data, ensure_ascii=False)
    
    @classmethod
    def from_json(cls, json_str: str) -> "SpacyExport":
        """Parse from JSON string (round-trip support)."""
        data = json.loads(json_str)
        return cls(
            examples=data.get("examples", []),
            meta=data.get("meta", {})
        )


class ExportSpacyUseCase:
    """
    Use case for exporting annotations to SpaCy format.
    
    Generates SpaCy-compatible training data format:
    {
        "examples": [
            {"text": "...", "entities": [[start, end, label], ...]}
        ],
        "meta": {...}
    }
    """
    
    def __init__(
        self,
        project_repo: ProjectRepository,
        annotation_repo: AnnotationRepository
    ):
        self.project_repo = project_repo
        self.annotation_repo = annotation_repo
    
    def execute(self, query: ExportSpacyQuery) -> SpacyExport:
        """
        Execute SpaCy export.
        
        Args:
            query: Export query parameters
            
        Returns:
            SpacyExport with examples and metadata
            
        Raises:
            ResourceNotFound: If project or version not found
        """
        project_id = ProjectId(query.project_id)
        
        # Load project
        project = self.project_repo.find_by_id(project_id)
        if project is None:
            raise ResourceNotFound("Project", query.project_id)
        
        # Load annotation version
        version = self.annotation_repo.find_version(
            project_id, 
            query.source, 
            query.version
        )
        
        if version is None:
            raise ResourceNotFound(
                "AnnotationVersion", 
                f"{query.source}/{query.version}"
            )
        
        # Build examples (sparse - only annotated sentences)
        examples = []
        for annotation in version.iter_annotations():
            example = {
                "text": annotation.text,
                "entities": [e.to_tuple() for e in annotation.entities]
            }
            # Preserve line index for reference
            example["_line"] = annotation.line
            examples.append(example)
        
        # Build metadata
        meta = {}
        if query.include_metadata:
            meta = {
                "project": project.name,
                "source": query.source,
                "version": query.version,
                "entity_classes": [
                    {"code": ec.code, "label": ec.label}
                    for ec in project.get_active_entity_classes()
                ],
                "stats": {
                    "examples": len(examples),
                    "entities": sum(len(ex["entities"]) for ex in examples)
                }
            }
        
        return SpacyExport(examples=examples, meta=meta)
