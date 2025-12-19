"""
Health Check Endpoint - Basic API health verification.
"""

from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
async def health_check():
    """
    Health check endpoint.
    
    Returns basic API status for monitoring and load balancers.
    """
    return {
        "status": "healthy",
        "service": "ner-backoffice-api",
        "version": "0.1.0"
    }


@router.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": "NER Backoffice API",
        "version": "0.1.0",
        "description": "File-native annotation management system",
        "docs": "/api/docs"
    }
