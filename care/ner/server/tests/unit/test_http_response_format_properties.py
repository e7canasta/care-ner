"""
Property-based tests for HTTP response format consistency.

Feature: ner-backoffice-api, Property 34: HTTP response format consistency

This test validates that all API endpoints return valid JSON responses
with appropriate HTTP status codes.

Validates: Requirements 9.1
"""

import pytest
import tempfile
import json
from pathlib import Path
from hypothesis import given, strategies as st, settings
from fastapi.testclient import TestClient

from care.ner.server.api.app import create_app
from care.ner.server.api.dependencies import (
    get_project_repository,
    get_dataset_repository,
    get_annotation_repository,
)
from care.ner.server.infrastructure.repositories.filesystem_project_repository import (
    FileSystemProjectRepository,
)
from care.ner.server.infrastructure.repositories.filesystem_dataset_repository import (
    FileSystemDatasetRepository,
)
from care.ner.server.infrastructure.repositories.filesystem_annotation_repository import (
    FileSystemAnnotationRepository,
)
from care.ner.server.infrastructure.storage.filesystem import FileSystemAdapter
from care.ner.server.infrastructure.storage.jsonl_storage import JSONLStorage


# ============================================================
# Hypothesis Strategies
# ============================================================

@st.composite
def valid_entity_class(draw):
    """Generate a valid entity class dictionary."""
    first_char = draw(st.sampled_from('ABCDEFGHIJKLMNOPQRSTUVWXYZ'))
    code_length = draw(st.integers(min_value=1, max_value=5))
    remaining_chars = draw(st.text(
        alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_',
        min_size=code_length,
        max_size=code_length
    ))
    code = first_char + remaining_chars
    label = draw(st.text(min_size=1, max_size=30).filter(lambda x: x.strip()))
    color = draw(st.from_regex(r'#[0-9A-F]{6}', fullmatch=True))
    
    return {
        "code": code,
        "label": label,
        "color": color,
    }


@st.composite
def valid_project_create_payload(draw):
    """Generate a valid project creation payload."""
    name = draw(st.text(min_size=1, max_size=50).filter(lambda x: x.strip()))
    
    num_classes = draw(st.integers(min_value=1, max_value=3))
    entity_classes = []
    used_codes = set()
    
    for _ in range(num_classes):
        ec = draw(valid_entity_class())
        while ec["code"] in used_codes:
            ec = draw(valid_entity_class())
        used_codes.add(ec["code"])
        entity_classes.append(ec)
    
    return {
        "name": name,
        "entity_classes": entity_classes,
    }


# ============================================================
# Test Fixtures
# ============================================================

@pytest.fixture
def test_client_with_storage():
    """Create a test client with temporary storage."""
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_path = Path(tmpdir)
        fs = FileSystemAdapter(temp_path)
        jsonl = JSONLStorage(temp_path)
        project_repo = FileSystemProjectRepository(fs)
        dataset_repo = FileSystemDatasetRepository(fs)
        annotation_repo = FileSystemAnnotationRepository(fs, jsonl)
        
        app = create_app()
        
        # Override dependencies
        app.dependency_overrides[get_project_repository] = lambda: project_repo
        app.dependency_overrides[get_dataset_repository] = lambda: dataset_repo
        app.dependency_overrides[get_annotation_repository] = lambda: annotation_repo
        
        client = TestClient(app)
        yield client, project_repo, dataset_repo


# ============================================================
# Property Tests
# ============================================================

class TestHTTPResponseFormatProperties:
    """Property-based tests for HTTP response format consistency."""
    
    @settings(max_examples=100)
    @given(payload=valid_project_create_payload())
    def test_property_34_http_response_format_consistency(self, payload: dict):
        """
        Property 34: HTTP response format consistency
        
        For any API endpoint accessed, responses should be valid JSON 
        with appropriate HTTP status codes.
        
        Validates: Requirements 9.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_path = Path(tmpdir)
            fs = FileSystemAdapter(temp_path)
            jsonl = JSONLStorage(temp_path)
            project_repo = FileSystemProjectRepository(fs)
            dataset_repo = FileSystemDatasetRepository(fs)
            annotation_repo = FileSystemAnnotationRepository(fs, jsonl)
            
            app = create_app()
            app.dependency_overrides[get_project_repository] = lambda: project_repo
            app.dependency_overrides[get_dataset_repository] = lambda: dataset_repo
            app.dependency_overrides[get_annotation_repository] = lambda: annotation_repo
            
            client = TestClient(app)
            
            # Test 1: POST /api/v1/projects - Create project
            response = client.post("/api/v1/projects", json=payload)
            
            # Assert: Response is valid JSON
            assert response.headers.get("content-type", "").startswith("application/json"), \
                "Response should have JSON content type"
            
            # Assert: Response body is valid JSON
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                pytest.fail("Response body should be valid JSON")
            
            # Assert: Successful creation returns 201
            assert response.status_code == 201, \
                f"Project creation should return 201, got {response.status_code}"
            
            # Assert: Response contains required fields for success
            assert "id" in response_data, "Success response should contain 'id'"
            assert "name" in response_data, "Success response should contain 'name'"
            assert "state" in response_data, "Success response should contain 'state'"
            assert "entity_classes" in response_data, "Success response should contain 'entity_classes'"
            assert "created_at" in response_data, "Success response should contain 'created_at'"
            assert "updated_at" in response_data, "Success response should contain 'updated_at'"
            
            project_id = response_data["id"]
            
            # Test 2: GET /api/v1/projects - List projects
            response = client.get("/api/v1/projects")
            
            assert response.headers.get("content-type", "").startswith("application/json")
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                pytest.fail("List response should be valid JSON")
            
            assert response.status_code == 200, \
                f"List projects should return 200, got {response.status_code}"
            assert "projects" in response_data, "List response should contain 'projects'"
            assert "total" in response_data, "List response should contain 'total'"
            
            # Test 3: GET /api/v1/projects/{id} - Get specific project
            response = client.get(f"/api/v1/projects/{project_id}")
            
            assert response.headers.get("content-type", "").startswith("application/json")
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                pytest.fail("Get project response should be valid JSON")
            
            assert response.status_code == 200, \
                f"Get project should return 200, got {response.status_code}"
            assert response_data["id"] == project_id
            
            # Test 4: GET /api/v1/projects/{non-existent} - Not found
            response = client.get("/api/v1/projects/non-existent-id")
            
            assert response.headers.get("content-type", "").startswith("application/json")
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                pytest.fail("Not found response should be valid JSON")
            
            assert response.status_code == 404, \
                f"Non-existent project should return 404, got {response.status_code}"
            
            # Test 5: Health endpoint
            response = client.get("/health")
            
            assert response.headers.get("content-type", "").startswith("application/json")
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                pytest.fail("Health response should be valid JSON")
            
            assert response.status_code == 200, \
                f"Health check should return 200, got {response.status_code}"
            assert "status" in response_data, "Health response should contain 'status'"
