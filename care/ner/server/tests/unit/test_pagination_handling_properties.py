"""
Property-based tests for pagination parameter handling.

Feature: ner-backoffice-api, Property 38: Pagination parameter handling

This test validates that pagination parameters (offset and limit) are 
correctly respected when querying large collections.

Validates: Requirements 9.5
"""

import pytest
import tempfile
from pathlib import Path
from hypothesis import given, strategies as st, settings, assume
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
def valid_sentence(draw):
    """
    Generate a valid non-empty sentence.
    
    Excludes line-breaking characters and ensures non-empty after strip.
    """
    text = draw(st.text(
        alphabet=st.characters(
            blacklist_characters='\r\n\v\f\x1c\x1d\x1e\x1f\x85\u2028\u2029',
            blacklist_categories=('Cs',)  # Surrogate characters
        ),
        min_size=1,
        max_size=100
    ).filter(lambda x: x.strip()))
    return text


@st.composite
def valid_sentence_list(draw, min_size=1, max_size=50):
    """Generate a list of valid sentences."""
    return draw(st.lists(
        valid_sentence(),
        min_size=min_size,
        max_size=max_size
    ))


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
def valid_project_with_sentences(draw):
    """Generate a valid project creation payload with sentences."""
    name = draw(st.text(min_size=1, max_size=50).filter(lambda x: x.strip()))
    
    num_classes = draw(st.integers(min_value=1, max_value=2))
    entity_classes = []
    used_codes = set()
    
    for _ in range(num_classes):
        ec = draw(valid_entity_class())
        while ec["code"] in used_codes:
            ec = draw(valid_entity_class())
        used_codes.add(ec["code"])
        entity_classes.append(ec)
    
    # Generate sentences for the dataset
    sentences = draw(valid_sentence_list(min_size=5, max_size=30))
    
    return {
        "name": name,
        "entity_classes": entity_classes,
        "sentences": sentences,
    }


@st.composite
def pagination_params(draw, max_total: int):
    """
    Generate valid pagination parameters for a collection of given size.
    
    Args:
        max_total: Maximum size of the collection being paginated
    """
    # offset can be 0 to max_total (inclusive, to test empty results)
    offset = draw(st.integers(min_value=0, max_value=max_total))
    # limit between 1 and 100 (API constraint)
    limit = draw(st.integers(min_value=1, max_value=min(100, max_total + 1)))
    
    return offset, limit


# ============================================================
# Property Tests
# ============================================================

class TestPaginationHandlingProperties:
    """
    Property-based tests for pagination parameter handling.
    
    Feature: ner-backoffice-api, Property 38: Pagination parameter handling
    """
    
    @settings(max_examples=100)
    @given(data=valid_project_with_sentences())
    def test_property_38_pagination_returns_correct_subset(self, data: dict):
        """
        Property 38: Pagination parameter handling (correct subset)
        
        For any large collection query, offset and limit parameters should 
        be respected and return correct subsets.
        
        Validates: Requirements 9.5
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
            
            # Create project with sentences
            response = client.post("/api/v1/projects", json=data)
            assert response.status_code == 201, f"Failed to create project: {response.text}"
            
            project_id = response.json()["id"]
            sentences = data["sentences"]
            total_sentences = len(sentences)
            
            # Test pagination with various offset/limit combinations
            # Test 1: First page (offset=0)
            limit = min(10, total_sentences)
            response = client.get(
                f"/api/v1/datasets/{project_id}/sentences",
                params={"offset": 0, "limit": limit}
            )
            
            assert response.status_code == 200
            result = response.json()
            
            # Assert: Pagination metadata is correct
            assert result["offset"] == 0
            assert result["limit"] == limit
            assert result["total"] == total_sentences
            
            # Assert: Correct number of items returned
            expected_count = min(limit, total_sentences)
            assert len(result["sentences"]) == expected_count
            
            # Assert: Line numbers are 1-indexed and sequential from offset
            for i, item in enumerate(result["sentences"]):
                expected_line = i + 1  # 1-indexed
                assert item["line"] == expected_line, \
                    f"Expected line {expected_line}, got {item['line']}"
    
    @settings(max_examples=100)
    @given(data=valid_project_with_sentences())
    def test_property_38_pagination_offset_skips_items(self, data: dict):
        """
        Property 38: Pagination parameter handling (offset skips items)
        
        For any offset value, the returned items should start from that position.
        
        Validates: Requirements 9.5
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
            
            # Create project with sentences
            response = client.post("/api/v1/projects", json=data)
            assert response.status_code == 201
            
            project_id = response.json()["id"]
            sentences = data["sentences"]
            total_sentences = len(sentences)
            
            # Test with offset in the middle
            offset = total_sentences // 2
            limit = 10
            
            response = client.get(
                f"/api/v1/datasets/{project_id}/sentences",
                params={"offset": offset, "limit": limit}
            )
            
            assert response.status_code == 200
            result = response.json()
            
            # Assert: Offset is reflected in response
            assert result["offset"] == offset
            
            # Assert: First returned item has correct line number
            if result["sentences"]:
                first_line = result["sentences"][0]["line"]
                expected_first_line = offset + 1  # 1-indexed
                assert first_line == expected_first_line, \
                    f"First line should be {expected_first_line}, got {first_line}"
    
    @settings(max_examples=100)
    @given(data=valid_project_with_sentences())
    def test_property_38_pagination_limit_caps_results(self, data: dict):
        """
        Property 38: Pagination parameter handling (limit caps results)
        
        For any limit value, no more than limit items should be returned.
        
        Validates: Requirements 9.5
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
            
            # Create project with sentences
            response = client.post("/api/v1/projects", json=data)
            assert response.status_code == 201
            
            project_id = response.json()["id"]
            sentences = data["sentences"]
            total_sentences = len(sentences)
            
            # Test with small limit
            limit = 3
            
            response = client.get(
                f"/api/v1/datasets/{project_id}/sentences",
                params={"offset": 0, "limit": limit}
            )
            
            assert response.status_code == 200
            result = response.json()
            
            # Assert: No more than limit items returned
            assert len(result["sentences"]) <= limit, \
                f"Should return at most {limit} items, got {len(result['sentences'])}"
            
            # Assert: Correct count when total > limit
            if total_sentences > limit:
                assert len(result["sentences"]) == limit
            else:
                assert len(result["sentences"]) == total_sentences
    
    @settings(max_examples=100)
    @given(data=valid_project_with_sentences())
    def test_property_38_pagination_offset_beyond_total_returns_empty(self, data: dict):
        """
        Property 38: Pagination parameter handling (offset beyond total)
        
        For any offset exceeding the collection size, an empty list should be returned.
        
        Validates: Requirements 9.5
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
            
            # Create project with sentences
            response = client.post("/api/v1/projects", json=data)
            assert response.status_code == 201
            
            project_id = response.json()["id"]
            sentences = data["sentences"]
            total_sentences = len(sentences)
            
            # Test with offset beyond total
            offset = total_sentences + 10
            
            response = client.get(
                f"/api/v1/datasets/{project_id}/sentences",
                params={"offset": offset, "limit": 10}
            )
            
            assert response.status_code == 200
            result = response.json()
            
            # Assert: Empty list returned
            assert len(result["sentences"]) == 0, \
                f"Offset beyond total should return empty list, got {len(result['sentences'])} items"
            
            # Assert: Total still reflects actual count
            assert result["total"] == total_sentences
    
    @settings(max_examples=100)
    @given(data=valid_project_with_sentences())
    def test_property_38_chunk_endpoint_pagination(self, data: dict):
        """
        Property 38: Pagination parameter handling (chunk endpoint)
        
        The /chunk endpoint should also respect pagination parameters.
        
        Validates: Requirements 9.5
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
            
            # Create project with sentences
            response = client.post("/api/v1/projects", json=data)
            assert response.status_code == 201
            
            project_id = response.json()["id"]
            sentences = data["sentences"]
            total_sentences = len(sentences)
            
            # Test chunk endpoint with pagination
            offset = 2
            limit = 5
            
            response = client.get(
                f"/api/v1/datasets/{project_id}/chunk",
                params={"offset": offset, "limit": limit}
            )
            
            assert response.status_code == 200
            result = response.json()
            
            # Assert: Result is a list
            assert isinstance(result, list), "Chunk endpoint should return a list"
            
            # Assert: Correct number of items
            expected_count = min(limit, max(0, total_sentences - offset))
            assert len(result) == expected_count, \
                f"Expected {expected_count} items, got {len(result)}"
            
            # Assert: Each item has index and text
            for item in result:
                assert "index" in item, "Each item should have 'index'"
                assert "text" in item, "Each item should have 'text'"
    
    @settings(max_examples=100)
    @given(data=valid_project_with_sentences())
    def test_property_38_pagination_preserves_order(self, data: dict):
        """
        Property 38: Pagination parameter handling (preserves order)
        
        Paginated results should maintain consistent ordering across pages.
        
        Validates: Requirements 9.5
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
            
            # Create project with sentences
            response = client.post("/api/v1/projects", json=data)
            assert response.status_code == 201
            
            project_id = response.json()["id"]
            sentences = data["sentences"]
            total_sentences = len(sentences)
            
            # Fetch all items in pages and verify order
            page_size = 3
            all_items = []
            
            for offset in range(0, total_sentences, page_size):
                response = client.get(
                    f"/api/v1/datasets/{project_id}/sentences",
                    params={"offset": offset, "limit": page_size}
                )
                assert response.status_code == 200
                result = response.json()
                all_items.extend(result["sentences"])
            
            # Assert: Line numbers are sequential
            for i, item in enumerate(all_items):
                expected_line = i + 1
                assert item["line"] == expected_line, \
                    f"Item {i} should have line {expected_line}, got {item['line']}"
            
            # Assert: Total items collected equals total
            assert len(all_items) == total_sentences
