"""
Import Endpoints - Import ML annotations.
"""

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from typing import Optional

from ..schemas import ImportResponse
from ..dependencies import (
    get_project_repository,
    get_annotation_repository,
)
from ...domain.exceptions import ResourceNotFound, ParseError, ValidationError
from ...application.use_cases.import_annotations import (
    ImportAnnotationsUseCase,
    ImportAnnotationsCommand,
)

router = APIRouter(prefix="/projects/{project_id}/annotations")


@router.post("/import", response_model=ImportResponse, status_code=201)
async def import_annotations(
    project_id: str,
    source: str = Form(..., description="Source name for imported annotations"),
    file: UploadFile = File(..., description="JSONL file with annotations"),
    version_name: Optional[str] = Form(None, description="Version name (auto-generated if not provided)"),
    validate_schema: bool = Form(True, description="Validate against project schema"),
    project_repo=Depends(get_project_repository),
    annotation_repo=Depends(get_annotation_repository),
):
    """
    Import ML-generated annotations from JSONL file.
    
    The JSONL file must have:
    - First line: {"_meta": {...}} with metadata
    - Subsequent lines: {"line": N, "text": "...", "entities": [[start, end, label], ...]}
    
    Returns import statistics and any validation warnings.
    """
    # Read file content
    content = await file.read()
    try:
        content_str = content.decode('utf-8')
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="File must be UTF-8 encoded")
    
    use_case = ImportAnnotationsUseCase(project_repo, annotation_repo)
    
    command = ImportAnnotationsCommand(
        project_id=project_id,
        source=source,
        content=content_str,
        version_name=version_name,
        validate_schema=validate_schema,
    )
    
    try:
        result = use_case.execute(command)
    except ResourceNotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ParseError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))
    
    return ImportResponse(
        source=result.source,
        version=result.version,
        annotation_count=result.annotation_count,
        entity_count=result.entity_count,
        warnings=result.warnings,
    )
