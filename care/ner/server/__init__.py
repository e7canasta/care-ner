"""
NER Backoffice API - File-native annotation management system.

A "Bibliotecario" pattern implementation for NER annotation storage,
versioning, and retrieval. Uses filesystem as source of truth.

Bounded Contexts:
- Core Domain: project, annotation, entity_management
- Supporting: versioning, export, import_service
- Generic: storage, http_api
"""

__version__ = "0.1.0"
