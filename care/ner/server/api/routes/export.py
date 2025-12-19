"""
Export Endpoints - Export annotations to various formats.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse

from ..dependencies import get_project_repository, get_annotation_repository
from ...domain.exceptions import ResourceNotFound
from ...application.use_cases.export_spacy import ExportSpacyUseCase, ExportSpacyQuery

router = APIRouter(prefix="/projects/{project_id}/export")


@router.get("/spacy")
async def export_spacy(
    project_id: str,
    source: str = Query("manual", description="Annotation source"),
    version: str = Query("latest", description="Version to export"),
    include_metadata: bool = Query(True, description="Include metadata in export"),
    project_repo=Depends(get_project_repository),
    annotation_repo=Depends(get_annotation_repository),
):
    """
    Export annotations to SpaCy training format.
    
    Returns JSON compatible with spaCy's training data format.
    """
    use_case = ExportSpacyUseCase(project_repo, annotation_repo)
    
    query = ExportSpacyQuery(
        project_id=project_id,
        source=source,
        version=version,
        include_metadata=include_metadata,
    )
    
    try:
        export = use_case.execute(query)
    except ResourceNotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
    
    return JSONResponse(
        content={
            "examples": export.examples,
            "meta": export.meta
        }
    )
