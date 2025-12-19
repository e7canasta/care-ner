"""
NER Backoffice API - Main entry point.

Run with:
    uvicorn care.ner.server.main:app --reload --port 8080

Or:
    python -m care.ner.server.main
"""

import os
import uvicorn

from .api.app import app

# Re-export app for uvicorn
__all__ = ["app"]


def main():
    """Run the server."""
    host = os.environ.get("NER_HOST", "0.0.0.0")
    port = int(os.environ.get("NER_PORT", "8080"))
    reload = os.environ.get("NER_RELOAD", "false").lower() == "true"
    
    print(f"Starting NER Backoffice API on {host}:{port}")
    print(f"API docs: http://{host}:{port}/api/docs")
    print(f"Base path: {os.environ.get('NER_BASE_PATH', './data')}")
    
    uvicorn.run(
        "care.ner.server.main:app",
        host=host,
        port=port,
        reload=reload,
    )


if __name__ == "__main__":
    main()
