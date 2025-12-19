"""
API Schemas - Pydantic models for request/response validation.
"""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


# ============================================================
# Entity Class Schemas
# ============================================================

class EntityClassCreate(BaseModel):
    """Schema for creating an entity class."""
    code: str = Field(..., min_length=2, pattern=r'^[A-Z][A-Z0-9_]*$')
    label: str = Field(..., min_length=1)
    color: str = Field(..., pattern=r'^#[0-9A-Fa-f]{6}$')
    description: Optional[str] = None


class EntityClassResponse(BaseModel):
    """Schema for entity class response."""
    code: str
    label: str
    color: str
    state: str
    description: Optional[str] = None


# ============================================================
# Project Schemas
# ============================================================

class ProjectCreate(BaseModel):
    """Schema for creating a project."""
    name: str = Field(..., min_length=1, max_length=100)
    entity_classes: list[EntityClassCreate]
    description: Optional[str] = None
    sentences: Optional[list[str]] = None


class ProjectResponse(BaseModel):
    """Schema for project response."""
    id: str
    name: str
    state: str
    entity_classes: list[EntityClassResponse]
    dataset_ref: Optional[str] = None
    description: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ProjectListResponse(BaseModel):
    """Schema for project list response."""
    projects: list[ProjectResponse]
    total: int


class ProjectStateUpdate(BaseModel):
    """Schema for updating project state."""
    action: str = Field(..., pattern=r'^(activate|archive|reopen)$')


class EntityClassAdd(BaseModel):
    """Schema for adding entity class to project."""
    entity_class: EntityClassCreate


# ============================================================
# Dataset Schemas
# ============================================================

class DatasetResponse(BaseModel):
    """Schema for dataset response."""
    id: str
    name: str
    state: str
    lines_count: int
    created_at: datetime
    updated_at: datetime


class SentencesAppend(BaseModel):
    """Schema for appending sentences."""
    sentences: list[str]


class SentencesResponse(BaseModel):
    """Schema for sentences response."""
    sentences: list[dict]  # [{line: int, text: str}, ...]
    total: int
    offset: int
    limit: int


class UploadResponse(BaseModel):
    """Schema for upload response."""
    lines_added: int
    lines_count: int


# ============================================================
# Annotation Schemas
# ============================================================

class EntityCreate(BaseModel):
    """Schema for creating an entity."""
    start: int = Field(..., ge=0)
    end: int = Field(..., gt=0)
    label: str = Field(..., min_length=1)


class AnnotationCreate(BaseModel):
    """Schema for creating an annotation."""
    line: int = Field(..., ge=1)
    entities: list[list] = Field(default_factory=list)  # [[start, end, label], ...]


class AnnotationResponse(BaseModel):
    """Schema for annotation response."""
    line: int
    text: str
    entities: list[list]


class AnnotationVersionResponse(BaseModel):
    """Schema for annotation version response."""
    source: str
    version: str
    state: str
    annotation_count: int
    entity_count: int
    created_at: datetime


class SourcesListResponse(BaseModel):
    """Schema for sources list response."""
    sources: list[str]


class VersionsListResponse(BaseModel):
    """Schema for versions list response."""
    source: str
    versions: list[str]
    latest: Optional[str] = None
    has_draft: bool


class FinalizeRequest(BaseModel):
    """Schema for finalize request."""
    version_name: Optional[str] = None


# ============================================================
# Client Compatibility Schemas
# ============================================================

class ClientEntityCreate(BaseModel):
    """Schema for entity in client format."""
    start: int = Field(..., ge=0)
    end: int = Field(..., gt=0)
    label: str = Field(..., min_length=1)


class ClientAnnotationCreate(BaseModel):
    """Schema for creating annotation (client format)."""
    source: str = Field(..., min_length=1)
    sentence_index: int = Field(..., ge=1)
    entities: list[ClientEntityCreate] = Field(default_factory=list)


class ClientAnnotationResponse(BaseModel):
    """Schema for annotation response (client format)."""
    source: str
    sentence_index: int
    entities: list[dict]  # [{start, end, label}, ...]


# ============================================================
# Error Schemas
# ============================================================

class ErrorResponse(BaseModel):
    """Schema for error response."""
    error: str
    message: str
    details: Optional[dict] = None


# ============================================================
# Import Schemas
# ============================================================

class ImportResponse(BaseModel):
    """Schema for import response."""
    source: str
    version: str
    annotation_count: int
    entity_count: int
    warnings: list[str] = []
