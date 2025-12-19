"""
Domain Aggregates - Aggregate roots and entities.

Aggregates are clusters of domain objects that can be treated as a single unit.
Each aggregate has a root entity that controls access to the aggregate.
"""

from .project import Project
from .dataset import Dataset
from .annotation_version import AnnotationVersion

__all__ = ["Project", "Dataset", "AnnotationVersion"]
