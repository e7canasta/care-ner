"""
Annotation Endpoints - Operations for annotation versions.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional

from ..schemas import (
    AnnotationCreate,
    AnnotationResponse,
    AnnotationVersionResponse,
    SourcesListResponse,
    VersionsListResponse,
    FinalizeRequest,
    ClientAnnotationCreate,
    ClientAnnotationResponse,
)
from ..dependencies import (
    get_project_repository,
    get_dataset_repository,
    get_annotation_repository,
)
from ...domain.value_objects import ProjectId
from ...domain.exceptions import ResourceNotFound, InvalidStateTransition, BusinessRuleViolation
from ...application.use_cases.add_annotation import AddAnnotationUseCase, AddAnnotationCommand
from ...application.use_cases.finalize_version import FinalizeVersionUseCase, FinalizeVersionCommand

router = APIRouter(prefix="/projects/{project_id}/annotations")


def _version_to_response(version) -> AnnotationVersionResponse:
    """Convert domain AnnotationVersion to response schema."""
    return AnnotationVersionResponse(
        source=version.source,
        version=version.version,
        state=version.state.value,
        annotation_count=version.annotation_count,
        entity_count=version.entity_count,
        created_at=version.created_at,
    )


# ============================================================
# Client Compatibility Endpoints
# These endpoints match the Python client's expected API
# ============================================================

@router.get("", response_model=ClientAnnotationResponse)
async def get_annotation_by_query(
    project_id: str,
    source: str = Query(..., description="Annotation source (e.g., 'manual')"),
    sentence_index: int = Query(..., description="Sentence index (1-based)"),
    project_repo=Depends(get_project_repository),
    dataset_repo=Depends(get_dataset_repository),
    annotation_repo=Depends(get_annotation_repository),
):
    """
    Get annotation for a specific sentence (client compatibility).
    
    Query params:
    - source: Annotation source (e.g., "manual", "ml-spacy")
    - sentence_index: Sentence index in dataset (1-based)
    
    Returns annotation or 404 if not found.
    """
    pid = ProjectId(project_id)
    
    # Try to find draft first
    draft = annotation_repo.find_draft(pid, source)
    
    if draft is None:
        raise HTTPException(
            status_code=404, 
            detail=f"No annotation found for source={source}, sentence_index={sentence_index}"
        )
    
    annotation = draft.get_annotation(sentence_index)
    
    if annotation is None:
        raise HTTPException(
            status_code=404,
            detail=f"No annotation found for source={source}, sentence_index={sentence_index}"
        )
    
    return ClientAnnotationResponse(
        source=source,
        sentence_index=annotation.line,
        entities=[
            {"start": e.start, "end": e.end, "label": e.label}
            for e in annotation.entities
        ]
    )


@router.post("", status_code=201)
async def save_annotation_client(
    project_id: str,
    data: ClientAnnotationCreate,
    project_repo=Depends(get_project_repository),
    dataset_repo=Depends(get_dataset_repository),
    annotation_repo=Depends(get_annotation_repository),
):
    """
    Save annotation for a sentence (client compatibility).
    
    Body:
    - source: Annotation source (e.g., "manual")
    - sentence_index: Sentence index (1-based)
    - entities: List of {start, end, label} dicts
    
    Creates or updates annotation in draft.
    """
    use_case = AddAnnotationUseCase(project_repo, dataset_repo, annotation_repo)
    
    # Convert client entity format to internal format
    entities = [
        [e["start"], e["end"], e["label"]]
        for e in data.entities
    ]
    
    command = AddAnnotationCommand(
        project_id=project_id,
        source=data.source,
        line=data.sentence_index,
        entities=entities,
    )
    
    annotation = use_case.execute(command)
    
    return {
        "source": data.source,
        "sentence_index": annotation.line,
        "entities": [
            {"start": e.start, "end": e.end, "label": e.label}
            for e in annotation.entities
        ]
    }


# ============================================================
# Original Endpoints (versioned annotation management)
# ============================================================

@router.get("/sources", response_model=SourcesListResponse)
async def list_sources(
    project_id: str,
    annotation_repo=Depends(get_annotation_repository),
):
    """List all annotation sources for project."""
    sources = annotation_repo.list_sources(ProjectId(project_id))
    return SourcesListResponse(sources=sources)


@router.get("/{source}/versions", response_model=VersionsListResponse)
async def list_versions(
    project_id: str,
    source: str,
    annotation_repo=Depends(get_annotation_repository),
):
    """List all versions for a source."""
    pid = ProjectId(project_id)
    versions = annotation_repo.list_versions(pid, source)
    latest = annotation_repo.get_latest_version(pid, source)
    has_draft = annotation_repo.find_draft(pid, source) is not None
    
    return VersionsListResponse(
        source=source,
        versions=versions,
        latest=latest,
        has_draft=has_draft,
    )


@router.get("/{source}/draft", response_model=AnnotationVersionResponse)
async def get_draft(
    project_id: str,
    source: str,
    annotation_repo=Depends(get_annotation_repository),
):
    """Get draft version for source."""
    draft = annotation_repo.find_draft(ProjectId(project_id), source)
    
    if draft is None:
        raise HTTPException(status_code=404, detail=f"No draft found for source: {source}")
    
    return _version_to_response(draft)


@router.get("/{source}/draft/annotations")
async def get_draft_annotations(
    project_id: str,
    source: str,
    annotation_repo=Depends(get_annotation_repository),
):
    """Get all annotations from draft."""
    draft = annotation_repo.find_draft(ProjectId(project_id), source)
    
    if draft is None:
        raise HTTPException(status_code=404, detail=f"No draft found for source: {source}")
    
    return {
        "annotations": [
            AnnotationResponse(
                line=ann.line,
                text=ann.text,
                entities=[e.to_tuple() for e in ann.entities]
            ).model_dump()
            for ann in draft.iter_annotations()
        ]
    }


@router.post("/{source}/draft", response_model=AnnotationResponse, status_code=201)
async def add_annotation(
    project_id: str,
    source: str,
    data: AnnotationCreate,
    project_repo=Depends(get_project_repository),
    dataset_repo=Depends(get_dataset_repository),
    annotation_repo=Depends(get_annotation_repository),
):
    """
    Add annotation to draft.
    
    Creates draft if it doesn't exist.
    """
    use_case = AddAnnotationUseCase(project_repo, dataset_repo, annotation_repo)
    
    command = AddAnnotationCommand(
        project_id=project_id,
        source=source,
        line=data.line,
        entities=data.entities,
    )
    
    annotation = use_case.execute(command)
    
    return AnnotationResponse(
        line=annotation.line,
        text=annotation.text,
        entities=[e.to_tuple() for e in annotation.entities]
    )


@router.post("/{source}/finalize", response_model=AnnotationVersionResponse)
async def finalize_version(
    project_id: str,
    source: str,
    data: FinalizeRequest = FinalizeRequest(),
    project_repo=Depends(get_project_repository),
    annotation_repo=Depends(get_annotation_repository),
):
    """
    Finalize draft version.
    
    Converts draft.jsonl → v{N}.jsonl (immutable).
    """
    use_case = FinalizeVersionUseCase(project_repo, annotation_repo)
    
    command = FinalizeVersionCommand(
        project_id=project_id,
        source=source,
        version_name=data.version_name,
    )
    
    finalized = use_case.execute(command)
    return _version_to_response(finalized)


@router.get("/{source}/{version}", response_model=AnnotationVersionResponse)
async def get_version(
    project_id: str,
    source: str,
    version: str,
    annotation_repo=Depends(get_annotation_repository),
):
    """
    Get specific annotation version.
    
    Use "latest" to get the most recent finalized version.
    """
    ann_version = annotation_repo.find_version(ProjectId(project_id), source, version)
    
    if ann_version is None:
        raise HTTPException(
            status_code=404, 
            detail=f"Version not found: {source}/{version}"
        )
    
    return _version_to_response(ann_version)


@router.get("/{source}/{version}/annotations")
async def get_version_annotations(
    project_id: str,
    source: str,
    version: str,
    annotation_repo=Depends(get_annotation_repository),
):
    """Get all annotations from a specific version."""
    ann_version = annotation_repo.find_version(ProjectId(project_id), source, version)
    
    if ann_version is None:
        raise HTTPException(
            status_code=404, 
            detail=f"Version not found: {source}/{version}"
        )
    
    return {
        "annotations": [
            AnnotationResponse(
                line=ann.line,
                text=ann.text,
                entities=[e.to_tuple() for e in ann.entities]
            ).model_dump()
            for ann in ann_version.iter_annotations()
        ]
    }
