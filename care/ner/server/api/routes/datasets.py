"""
Dataset Endpoints - Operations for sentence datasets.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from typing import Optional

from ..schemas import (
    DatasetResponse,
    SentencesAppend,
    SentencesResponse,
    UploadResponse,
)
from ..dependencies import get_dataset_repository
from ...domain.value_objects import DatasetId
from ...domain.exceptions import ResourceNotFound, InvalidStateTransition

router = APIRouter(prefix="/datasets")


def _dataset_to_response(dataset) -> DatasetResponse:
    """Convert domain Dataset to response schema."""
    return DatasetResponse(
        id=str(dataset.id),
        name=dataset.name,
        state=dataset.state.value,
        lines_count=dataset.lines_count,
        created_at=dataset.created_at,
        updated_at=dataset.updated_at,
    )


@router.get("/{dataset_id}", response_model=DatasetResponse)
async def get_dataset(
    dataset_id: str,
    dataset_repo=Depends(get_dataset_repository),
):
    """Get dataset metadata by ID."""
    dataset = dataset_repo.find_by_id(DatasetId(dataset_id))
    
    if dataset is None:
        raise HTTPException(status_code=404, detail=f"Dataset not found: {dataset_id}")
    
    return _dataset_to_response(dataset)


@router.get("/{dataset_id}/sentences", response_model=SentencesResponse)
async def get_sentences(
    dataset_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    dataset_repo=Depends(get_dataset_repository),
):
    """
    Get sentences with pagination.
    
    Returns sentences with their line numbers (1-indexed).
    """
    try:
        sentences = dataset_repo.get_sentences(
            DatasetId(dataset_id),
            offset=offset,
            limit=limit
        )
    except ResourceNotFound:
        raise HTTPException(status_code=404, detail=f"Dataset not found: {dataset_id}")
    
    # Get total count
    dataset = dataset_repo.find_by_id(DatasetId(dataset_id))
    total = dataset.lines_count if dataset else 0
    
    return SentencesResponse(
        sentences=[{"line": line, "text": text} for line, text in sentences],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{dataset_id}/chunk")
async def get_sentences_chunk(
    dataset_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    dataset_repo=Depends(get_dataset_repository),
):
    """
    Get sentences chunk for client compatibility.
    
    Returns sentences with 0-based index for client iteration.
    Format: [{"index": int, "text": str}, ...]
    
    This endpoint is designed for the Python client's lazy iteration.
    """
    dataset = dataset_repo.find_by_id(DatasetId(dataset_id))
    
    if dataset is None:
        raise HTTPException(status_code=404, detail=f"Dataset not found: {dataset_id}")
    
    try:
        sentences = dataset_repo.get_sentences(
            DatasetId(dataset_id),
            offset=offset,
            limit=limit
        )
    except ResourceNotFound:
        raise HTTPException(status_code=404, detail=f"Dataset not found: {dataset_id}")
    
    # Return with 0-based index for client compatibility
    # The client expects {"index": int, "text": str} format
    return [
        {"index": line, "text": text}
        for line, text in sentences
    ]


@router.post("/{dataset_id}/sentences", response_model=DatasetResponse)
async def append_sentences(
    dataset_id: str,
    data: SentencesAppend,
    dataset_repo=Depends(get_dataset_repository),
):
    """
    Append sentences to dataset.
    
    Sentences are added at the end (append-only).
    """
    try:
        count = dataset_repo.append_sentences(DatasetId(dataset_id), data.sentences)
    except ResourceNotFound:
        raise HTTPException(status_code=404, detail=f"Dataset not found: {dataset_id}")
    except InvalidStateTransition as e:
        raise HTTPException(status_code=422, detail=str(e))
    
    # Return updated dataset
    dataset = dataset_repo.find_by_id(DatasetId(dataset_id))
    return _dataset_to_response(dataset)


@router.patch("/{dataset_id}/freeze", response_model=DatasetResponse)
async def freeze_dataset(
    dataset_id: str,
    dataset_repo=Depends(get_dataset_repository),
):
    """
    Freeze dataset to prevent further modifications.
    
    Once frozen, no more sentences can be added.
    """
    dataset = dataset_repo.find_by_id(DatasetId(dataset_id))
    
    if dataset is None:
        raise HTTPException(status_code=404, detail=f"Dataset not found: {dataset_id}")
    
    try:
        dataset.freeze()
        dataset_repo.save(dataset)
    except InvalidStateTransition as e:
        raise HTTPException(status_code=422, detail=str(e))
    
    return _dataset_to_response(dataset)


@router.post("/{dataset_id}/upload", response_model=UploadResponse)
async def upload_sentences(
    dataset_id: str,
    request: Request,
    dataset_repo=Depends(get_dataset_repository),
):
    """
    Upload sentences to dataset (multi-format support).
    
    Supports two content types:
    - text/plain: Raw text with 1 sentence per line (UTF-8)
    - application/json: JSON with {"sentences": ["sent1", "sent2", ...]}
    
    Returns:
        {"lines_added": int, "lines_count": int}
    """
    dataset = dataset_repo.find_by_id(DatasetId(dataset_id))
    
    if dataset is None:
        raise HTTPException(status_code=404, detail=f"Dataset not found: {dataset_id}")
    
    content_type = request.headers.get("content-type", "").lower()
    
    try:
        if "application/json" in content_type:
            # JSON format: {"sentences": [...]}
            body = await request.json()
            sentences = body.get("sentences", [])
            if not isinstance(sentences, list):
                raise HTTPException(
                    status_code=400, 
                    detail="JSON body must contain 'sentences' array"
                )
        elif "text/plain" in content_type:
            # Plain text: 1 sentence per line
            body = await request.body()
            text = body.decode("utf-8")
            sentences = [line.strip() for line in text.splitlines() if line.strip()]
        else:
            raise HTTPException(
                status_code=415,
                detail=f"Unsupported Content-Type: {content_type}. "
                       f"Use 'text/plain' or 'application/json'"
            )
        
        # Append sentences to dataset
        lines_added = dataset_repo.append_sentences(DatasetId(dataset_id), sentences)
        
        # Get updated count
        dataset = dataset_repo.find_by_id(DatasetId(dataset_id))
        
        return UploadResponse(
            lines_added=lines_added,
            lines_count=dataset.lines_count
        )
        
    except InvalidStateTransition as e:
        raise HTTPException(status_code=422, detail=str(e))
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="Invalid UTF-8 encoding in request body"
        )
