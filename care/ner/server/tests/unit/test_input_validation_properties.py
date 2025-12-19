"""
Property-based tests for input validation before processing.

Feature: ner-backoffice-api, Property 36: Input validation before processing

This test validates that requests with invalid parameters are rejected
before any business logic processing occurs.

Validates: Requirements 9.3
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
def invalid_entity_code(draw):
    """
    Generate an invalid entity code.
    
    Valid codes must match: ^[A-Z][A-Z0-9_]* with min_length=2
    Invalid codes: lowercase, too short, starting with number, etc.
    """
    invalid_type = draw(st.sampled_from([
        "lowercase",
        "too_short",
        "starts_with_number",
        "starts_with_underscore",
        "contains_lowercase",
        "empty",
    ]))
    
    if invalid_type == "lowercase":
        return draw(st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=2, max_size=5))
    elif invalid_type == "too_short":
        return draw(st.sampled_from(["A", "B", "X", "Z"]))
    elif invalid_type == "starts_with_number":
        return "1" + draw(st.text(alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZ", min_size=1, max_size=4))
    elif invalid_type == "starts_with_underscore":
        return "_" + draw(st.text(alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZ", min_size=1, max_size=4))
    elif invalid_type == "contains_lowercase":
        return "A" + draw(st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=4))
    else:  # empty
        return ""


@st.composite
def invalid_color(draw):
    """
    Generate an invalid color.
    
    Valid colors must match: ^#[0-9A-Fa-f]{6}$
    """
    invalid_type = draw(st.sampled_from([
        "no_hash",
        "too_short",
        "too_long",
        "invalid_chars",
        "empty",
        "word",
    ]))
    
    if invalid_type == "no_hash":
        return draw(st.from_regex(r'[0-9A-F]{6}', fullmatch=True))
    elif invalid_type == "too_short":
        return "#" + draw(st.from_regex(r'[0-9A-F]{1,5}', fullmatch=True))
    elif invalid_type == "too_long":
        return "#" + draw(st.from_regex(r'[0-9A-F]{7,10}', fullmatch=True))
    elif invalid_type == "invalid_chars":
        return "#" + draw(st.text(alphabet="GHIJKLMNOPQRSTUVWXYZ", min_size=6, max_size=6))
    elif invalid_type == "word":
        return draw(st.sampled_from(["red", "blue", "green", "yellow"]))
    else:  # empty
        return ""


@st.composite
def invalid_project_name(draw):
    """
    Generate an invalid project name.
    
    Valid names: min_length=1, max_length=100
    """
    invalid_type = draw(st.sampled_from([
        "empty",
        "too_long",
    ]))
    
    if invalid_type == "empty":
        return ""
    else:  # too_long
        return draw(st.text(min_size=101, max_size=150))


@st.composite
def invalid_annotation_line(draw):
    """
    Generate an invalid annotation line number.
    
    Valid lines: ge=1 (1-indexed)
    """
    return draw(st.integers(max_value=0))


@st.composite
def invalid_entity_offset(draw):
    """
    Generate invalid entity offsets.
    
    Valid: start >= 0, end > 0, end > start
    """
    invalid_type = draw(st.sampled_from([
        "negative_start",
        "zero_end",
        "negative_end",
    ]))
    
    if invalid_type == "negative_start":
        return (draw(st.integers(max_value=-1)), 5)
    elif invalid_type == "zero_end":
        return (0, 0)
    else:  # negative_end
        return (0, draw(st.integers(max_value=-1)))


# ============================================================
# Property Tests
# ============================================================

class TestInputValidationProperties:
    """Property-based tests for input validation before processing."""
    
    @settings(max_examples=100)
    @given(invalid_code=invalid_entity_code())
    def test_property_36_entity_code_validation(self, invalid_code: str):
        """
        Property 36: Input validation before processing - Entity code
        
        For any request with an invalid entity code, the system should 
        reject it before any business logic processing.
        
        Validates: Requirements 9.3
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
            
            # Test: POST with invalid entity code
            payload = {
                "name": "Test Project",
                "entity_classes": [{
                    "code": invalid_code,
                    "label": "Test Label",
                    "color": "#FF0000"
                }]
            }
            
            response = client.post("/api/v1/projects", json=payload)
            
            # Assert: Request is rejected with validation error
            assert response.status_code == 422, \
                f"Invalid entity code '{invalid_code}' should be rejected with 422, got {response.status_code}"
            
            # Assert: Response is valid JSON with error details
            response_data = response.json()
            assert "detail" in response_data, \
                "Validation error should contain 'detail' field"
            
            # Assert: No project was created (validation happened before processing)
            list_response = client.get("/api/v1/projects")
            assert list_response.json()["total"] == 0, \
                "No project should be created when validation fails"
    
    @settings(max_examples=100)
    @given(invalid_col=invalid_color())
    def test_property_36_color_validation(self, invalid_col: str):
        """
        Property 36: Input validation before processing - Color format
        
        For any request with an invalid color format, the system should 
        reject it before any business logic processing.
        
        Validates: Requirements 9.3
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
            
            # Test: POST with invalid color
            payload = {
                "name": "Test Project",
                "entity_classes": [{
                    "code": "PER",
                    "label": "Person",
                    "color": invalid_col
                }]
            }
            
            response = client.post("/api/v1/projects", json=payload)
            
            # Assert: Request is rejected with validation error
            assert response.status_code == 422, \
                f"Invalid color '{invalid_col}' should be rejected with 422, got {response.status_code}"
            
            # Assert: Response is valid JSON with error details
            response_data = response.json()
            assert "detail" in response_data, \
                "Validation error should contain 'detail' field"
            
            # Assert: No project was created
            list_response = client.get("/api/v1/projects")
            assert list_response.json()["total"] == 0, \
                "No project should be created when validation fails"
    
    @settings(max_examples=100)
    @given(invalid_name=invalid_project_name())
    def test_property_36_project_name_validation(self, invalid_name: str):
        """
        Property 36: Input validation before processing - Project name
        
        For any request with an invalid project name, the system should 
        reject it before any business logic processing.
        
        Validates: Requirements 9.3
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
            
            # Test: POST with invalid project name
            payload = {
                "name": invalid_name,
                "entity_classes": [{
                    "code": "PER",
                    "label": "Person",
                    "color": "#FF0000"
                }]
            }
            
            response = client.post("/api/v1/projects", json=payload)
            
            # Assert: Request is rejected with validation error
            assert response.status_code == 422, \
                f"Invalid name should be rejected with 422, got {response.status_code}"
            
            # Assert: Response is valid JSON with error details
            response_data = response.json()
            assert "detail" in response_data, \
                "Validation error should contain 'detail' field"
            
            # Assert: No project was created
            list_response = client.get("/api/v1/projects")
            assert list_response.json()["total"] == 0, \
                "No project should be created when validation fails"
    
    @settings(max_examples=100)
    @given(invalid_line=invalid_annotation_line())
    def test_property_36_annotation_line_validation(self, invalid_line: int):
        """
        Property 36: Input validation before processing - Annotation line
        
        For any request with an invalid annotation line number, the system 
        should reject it before any business logic processing.
        
        Validates: Requirements 9.3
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
            
            # First create a valid project with sentences
            create_response = client.post("/api/v1/projects", json={
                "name": "Test Project",
                "entity_classes": [{"code": "PER", "label": "Person", "color": "#FF0000"}],
                "sentences": ["John works at Apple."]
            })
            assert create_response.status_code == 201
            project_id = create_response.json()["id"]
            
            # Test: POST annotation with invalid line number
            payload = {
                "source": "manual",
                "sentence_index": invalid_line,
                "entities": []
            }
            
            response = client.post(f"/api/v1/projects/{project_id}/annotations", json=payload)
            
            # Assert: Request is rejected with validation error
            assert response.status_code == 422, \
                f"Invalid line {invalid_line} should be rejected with 422, got {response.status_code}"
            
            # Assert: Response is valid JSON with error details
            response_data = response.json()
            assert "detail" in response_data, \
                "Validation error should contain 'detail' field"
