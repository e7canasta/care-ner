"""
Repository Interfaces - Ports for persistence abstraction.

These are abstract interfaces (ports) that define how domain objects
are persisted. Implementations (adapters) are in infrastructure layer.
"""

from .project_repository import ProjectRepository
from .dataset_repository import DatasetRepository
from .annotation_repository import AnnotationRepository

__all__ = ["ProjectRepository", "DatasetRepository", "AnnotationRepository"]
