"""
FastAPI Application - Main entry point for HTTP API.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from ..domain.exceptions import (
    NERAPIError,
    ValidationError,
    BusinessRuleViolation,
    InvalidStateTransition,
    ResourceNotFound,
    DuplicateResource,
    ConcurrencyError,
    StorageError,
    ParseError,
)


def create_app() -> FastAPI:
    """Create and configure FastAPI application."""
    
    app = FastAPI(
        title="NER Backoffice API",
        description="File-native annotation management system for NER",
        version="0.1.0",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
    )
    
    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure appropriately for production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Register exception handlers
    _register_exception_handlers(app)
    
    # Register routers
    _register_routers(app)
    
    return app


def _register_exception_handlers(app: FastAPI) -> None:
    """Register custom exception handlers."""
    
    @app.exception_handler(ValidationError)
    async def validation_error_handler(request: Request, exc: ValidationError):
        return JSONResponse(
            status_code=400,
            content={
                "error": "validation_error",
                "message": exc.message,
                "details": exc.details
            }
        )
    
    @app.exception_handler(ResourceNotFound)
    async def not_found_handler(request: Request, exc: ResourceNotFound):
        return JSONResponse(
            status_code=404,
            content={
                "error": "not_found",
                "message": exc.message,
                "details": exc.details
            }
        )
    
    @app.exception_handler(DuplicateResource)
    async def duplicate_handler(request: Request, exc: DuplicateResource):
        return JSONResponse(
            status_code=409,
            content={
                "error": "duplicate_resource",
                "message": exc.message,
                "details": exc.details
            }
        )
    
    @app.exception_handler(InvalidStateTransition)
    async def state_transition_handler(request: Request, exc: InvalidStateTransition):
        return JSONResponse(
            status_code=422,
            content={
                "error": "invalid_state_transition",
                "message": exc.message,
                "details": exc.details
            }
        )
    
    @app.exception_handler(BusinessRuleViolation)
    async def business_rule_handler(request: Request, exc: BusinessRuleViolation):
        return JSONResponse(
            status_code=422,
            content={
                "error": "business_rule_violation",
                "message": exc.message,
                "details": exc.details
            }
        )
    
    @app.exception_handler(ConcurrencyError)
    async def concurrency_handler(request: Request, exc: ConcurrencyError):
        return JSONResponse(
            status_code=409,
            content={
                "error": "concurrency_error",
                "message": exc.message,
                "details": exc.details
            }
        )
    
    @app.exception_handler(StorageError)
    async def storage_handler(request: Request, exc: StorageError):
        return JSONResponse(
            status_code=500,
            content={
                "error": "storage_error",
                "message": exc.message,
                "details": exc.details
            }
        )
    
    @app.exception_handler(ParseError)
    async def parse_handler(request: Request, exc: ParseError):
        return JSONResponse(
            status_code=400,
            content={
                "error": "parse_error",
                "message": exc.message,
                "details": exc.details
            }
        )
    
    @app.exception_handler(NERAPIError)
    async def generic_api_error_handler(request: Request, exc: NERAPIError):
        return JSONResponse(
            status_code=500,
            content={
                "error": "api_error",
                "message": exc.message,
                "details": exc.details
            }
        )


def _register_routers(app: FastAPI) -> None:
    """Register API routers."""
    from .routes import health, projects, datasets, annotations, export, import_annotations
    
    app.include_router(health.router, tags=["health"])
    
    # Versioned API routes (recommended)
    app.include_router(projects.router, prefix="/api/v1", tags=["projects"])
    app.include_router(datasets.router, prefix="/api/v1", tags=["datasets"])
    app.include_router(annotations.router, prefix="/api/v1", tags=["annotations"])
    app.include_router(export.router, prefix="/api/v1", tags=["export"])
    app.include_router(import_annotations.router, prefix="/api/v1", tags=["import"])
    
    # Client compatibility routes (no prefix - for Python client)
    app.include_router(projects.router, tags=["projects-compat"])
    app.include_router(datasets.router, tags=["datasets-compat"])
    app.include_router(annotations.router, tags=["annotations-compat"])


# Create default app instance
app = create_app()
