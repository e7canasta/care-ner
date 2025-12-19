"""
Property-based tests for error response completeness.

Feature: ner-backoffice-api, Property 35: Error response completeness

This test validates that all error conditions return HTTP responses
with descriptive messages and correct status codes.

Validates: Requirements 9.2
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
def random_nonexistent_id(draw):
    """Generate a random non-existent resource ID."""
    prefix = draw(st.sampled_from(["nonexistent", "invalid", "missing", "fake"]))
    suffix = draw(st.text(
        alphabet="abcdefghijklmnopqrstuvwxyz0123456789",
        min_size=4,
        max_size=12
    ))
    return f"{prefix}-{suffix}"


@st.composite
def invalid_project_payload(draw):
    """
    Generate an invalid project creation payload.
    
    Only generates payloads that violate Pydantic schema validation:
    - empty_name: name must have min_length=1
    - missing_entity_classes: entity_classes is required
    - invalid_entity_code: code must match ^[A-Z][A-Z0-9_]* and min_length=2
    - invalid_color: color must match ^#[0-9A-Fa-f]{6}$
    - missing_label: label is required
    """
    error_type = draw(st.sampled_from([
        "empty_name",
        "missing_entity_classes",
        "invalid_entity_code",
        "invalid_color",
        "missing_label",
    ]))
    
    if error_type == "empty_name":
        # name has min_length=1, so empty string is invalid
        return {
            "name": "",
            "entity_classes": [{"code": "PER", "label": "Person", "color": "#FF0000"}]
        }
    elif error_type == "missing_entity_classes":
        # entity_classes is required (no default)
        return {"name": "Test Project"}
    elif error_type == "invalid_entity_code":
        # code must match ^[A-Z][A-Z0-9_]* and min_length=2
        # "x" is lowercase and only 1 char - definitely invalid
        return {
            "name": "Test Project",
            "entity_classes": [{"code": "x", "label": "Invalid", "color": "#FF0000"}]
        }
    elif error_type == "invalid_color":
        # color must match ^#[0-9A-Fa-f]{6}$
        return {
            "name": "Test Project",
            "entity_classes": [{"code": "PER", "label": "Person", "color": "invalid"}]
        }
    elif error_type == "missing_label":
        # label is required (no default)
        return {
            "name": "Test Project",
            "entity_classes": [{"code": "PER", "color": "#FF0000"}]
        }
    
    # Fallback: empty name is always invalid
    return {"name": "", "entity_classes": [{"code": "PER", "label": "Person", "color": "#FF0000"}]}


@st.composite
def invalid_state_action(draw):
    """Generate an invalid state transition action."""
    return draw(st.sampled_from(["invalid", "unknown", "bad_action", "foo"]))


# ============================================================
# Property Tests
# ============================================================

class TestErrorResponseCompletenessProperties:
    """Property-based tests for error response completeness."""
    
    @settings(max_examples=100)
    @given(resource_id=random_nonexistent_id())
    def test_property_35_not_found_error_response(self, resource_id: str):
        """
        Property 35: Error response completeness - Not Found errors
        
        For any request to a non-existent resource, the HTTP response 
        should include a descriptive message and 404 status code.
        
        Validates: Requirements 9.2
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
            
            # Test: GET non-existent project
            response = client.get(f"/api/v1/projects/{resource_id}")
            
            # Assert: Response is valid JSON
            assert response.headers.get("content-type", "").startswith("application/json"), \
                "Error response should have JSON content type"
            
            # Assert: Response body is valid JSON
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                pytest.fail("Error response body should be valid JSON")
            
            # Assert: Correct status code for not found
            assert response.status_code == 404, \
                f"Not found should return 404, got {response.status_code}"
            
            # Assert: Error response contains descriptive message
            assert "detail" in response_data, \
                "Error response should contain 'detail' field"
            assert isinstance(response_data["detail"], str), \
                "Error detail should be a string"
            assert len(response_data["detail"]) > 0, \
                "Error detail should not be empty"
            
            # Test: GET non-existent dataset
            response = client.get(f"/api/v1/datasets/{resource_id}")
            
            assert response.status_code == 404
            response_data = response.json()
            assert "detail" in response_data
            assert len(response_data["detail"]) > 0
    
    @settings(max_examples=100)
    @given(payload=invalid_project_payload())
    def test_property_35_validation_error_response(self, payload: dict):
        """
        Property 35: Error response completeness - Validation errors
        
        For any request with invalid data, the HTTP response should 
        include a descriptive message and appropriate status code (400 or 422).
        
        Validates: Requirements 9.2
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
            
            # Test: POST with invalid payload
            response = client.post("/api/v1/projects", json=payload)
            
            # Assert: Response is valid JSON
            assert response.headers.get("content-type", "").startswith("application/json"), \
                "Validation error response should have JSON content type"
            
            # Assert: Response body is valid JSON
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                pytest.fail("Validation error response body should be valid JSON")
            
            # Assert: Correct status code for validation error (400 or 422)
            assert response.status_code in (400, 422), \
                f"Validation error should return 400 or 422, got {response.status_code}"
            
            # Assert: Error response contains descriptive information
            # FastAPI returns 'detail' for validation errors
            assert "detail" in response_data, \
                "Validation error response should contain 'detail' field"
    
    @settings(max_examples=100)
    @given(action=invalid_state_action())
    def test_property_35_invalid_action_error_response(self, action: str):
        """
        Property 35: Error response completeness - Invalid action errors
        
        For any request with an invalid action, the HTTP response should 
        include a descriptive message and appropriate status code.
        
        Validates: Requirements 9.2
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
            
            # First create a valid project
            create_response = client.post("/api/v1/projects", json={
                "name": "Test Project",
                "entity_classes": [{"code": "PER", "label": "Person", "color": "#FF0000"}]
            })
            assert create_response.status_code == 201
            project_id = create_response.json()["id"]
            
            # Test: PATCH with invalid action
            response = client.patch(
                f"/api/v1/projects/{project_id}/state",
                json={"action": action}
            )
            
            # Assert: Response is valid JSON
            assert response.headers.get("content-type", "").startswith("application/json"), \
                "Invalid action error response should have JSON content type"
            
            # Assert: Response body is valid JSON
            try:
                response_data = response.json()
            except json.JSONDecodeError:
                pytest.fail("Invalid action error response body should be valid JSON")
            
            # Assert: Correct status code for validation error
            assert response.status_code == 422, \
                f"Invalid action should return 422, got {response.status_code}"
            
            # Assert: Error response contains descriptive information
            assert "detail" in response_data, \
                "Invalid action error response should contain 'detail' field"
