"""
Project Endpoints - CRUD operations for projects.
"""

from fastapi import APIRouter, Depends, HTTPException
from typing import Optional

from ..schemas import (
    ProjectCreate,
    ProjectResponse,
    ProjectListResponse,
    ProjectStateUpdate,
    EntityClassAdd,
    EntityClassResponse,
)
from ..dependencies import get_project_repository, get_dataset_repository
from ...domain.value_objects import ProjectId, EntityClass
from ...domain.exceptions import ResourceNotFound, DuplicateResource, InvalidStateTransition
from ...application.use_cases.create_project import CreateProjectUseCase, CreateProjectCommand

router = APIRouter(prefix="/projects")


def _project_to_response(project) -> ProjectResponse:
    """Convert domain Project to response schema."""
    return ProjectResponse(
        id=str(project.id),
        name=project.name,
        state=project.state.value,
        entity_classes=[
            EntityClassResponse(
                code=ec.code,
                label=ec.label,
                color=ec.color,
                state=ec.state.value,
                description=ec.description
            )
            for ec in project.entity_classes
        ],
        dataset_ref=project.dataset_ref,
        description=project.description,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


@router.post("", response_model=ProjectResponse, status_code=201)
async def create_project(
    data: ProjectCreate,
    project_repo=Depends(get_project_repository),
    dataset_repo=Depends(get_dataset_repository),
):
    """
    Create a new NER annotation project.
    
    Creates project with entity classes and optional initial sentences.
    """
    use_case = CreateProjectUseCase(project_repo, dataset_repo)
    
    command = CreateProjectCommand(
        name=data.name,
        entity_classes=[ec.model_dump() for ec in data.entity_classes],
        description=data.description,
        sentences=data.sentences,
    )
    
    project = use_case.execute(command)
    return _project_to_response(project)


@router.get("", response_model=ProjectListResponse)
async def list_projects(
    project_repo=Depends(get_project_repository),
):
    """List all projects."""
    projects = project_repo.list_all()
    return ProjectListResponse(
        projects=[_project_to_response(p) for p in projects],
        total=len(projects)
    )


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: str,
    project_repo=Depends(get_project_repository),
):
    """Get project by ID."""
    project = project_repo.find_by_id(ProjectId(project_id))
    
    if project is None:
        raise HTTPException(status_code=404, detail=f"Project not found: {project_id}")
    
    return _project_to_response(project)


@router.patch("/{project_id}/state", response_model=ProjectResponse)
async def update_project_state(
    project_id: str,
    data: ProjectStateUpdate,
    project_repo=Depends(get_project_repository),
):
    """
    Update project state.
    
    Actions: activate, archive, reopen
    """
    project = project_repo.find_by_id(ProjectId(project_id))
    
    if project is None:
        raise HTTPException(status_code=404, detail=f"Project not found: {project_id}")
    
    if data.action == "activate":
        project.activate()
    elif data.action == "archive":
        project.archive()
    elif data.action == "reopen":
        project.reopen()
    
    project_repo.save(project)
    return _project_to_response(project)


@router.post("/{project_id}/entity-classes", response_model=ProjectResponse)
async def add_entity_class(
    project_id: str,
    data: EntityClassAdd,
    project_repo=Depends(get_project_repository),
):
    """Add entity class to project."""
    project = project_repo.find_by_id(ProjectId(project_id))
    
    if project is None:
        raise HTTPException(status_code=404, detail=f"Project not found: {project_id}")
    
    entity_class = EntityClass(
        code=data.entity_class.code,
        label=data.entity_class.label,
        color=data.entity_class.color,
        description=data.entity_class.description,
    )
    
    project.add_entity_class(entity_class)
    project_repo.save(project)
    
    return _project_to_response(project)


@router.delete("/{project_id}", status_code=204)
async def delete_project(
    project_id: str,
    project_repo=Depends(get_project_repository),
):
    """Delete project (soft delete by archiving)."""
    project = project_repo.find_by_id(ProjectId(project_id))
    
    if project is None:
        raise HTTPException(status_code=404, detail=f"Project not found: {project_id}")
    
    # Archive instead of hard delete
    if project.state.value != "archived":
        try:
            project.archive()
            project_repo.save(project)
        except InvalidStateTransition:
            # If can't archive, just delete
            project_repo.delete(ProjectId(project_id))
    
    return None
