"""
Property-based tests for ML import structure creation.

Feature: ner-backoffice-api, Property 13: ML import creates proper source structure

Tests that ML annotation imports create the proper directory structure
with source directories, version files, and metadata.

Validates: Requirements 4.1
"""

import pytest
import tempfile
import json
from pathlib import Path
from datetime import datetime
from hypothesis import given, strategies as st, settings, assume

from care.ner.server.application.use_cases.create_project import (
    CreateProjectUseCase,
    CreateProjectCommand,
)
from care.ner.server.application.use_cases.import_annotations import (
    ImportAnnotationsUseCase,
    ImportAnnotationsCommand,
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
def valid_source_name(draw):
    """Generate a valid source name for ML imports."""
    # Source names should be simple identifiers
    first_char = draw(st.sampled_from('abcdefghijklmnopqrstuvwxyz'))
    remaining = draw(st.text(
        alphabet='abcdefghijklmnopqrstuvwxyz0123456789_-',
        min_size=0,
        max_size=20
    ))
    return first_char + remaining


@st.composite
def valid_annotation_record(draw, entity_codes: list[str]):
    """Generate a valid annotation record for JSONL."""
    line = draw(st.integers(min_value=1, max_value=1000))
    
    # Generate text that's long enough for entities
    text = draw(st.text(
        alphabet=st.characters(
            blacklist_characters='\r\n\v\f\x00',
            blacklist_categories=('Cs',)
        ),
        min_size=10,
        max_size=200
    ).filter(lambda x: x.strip()))
    
    # Generate entities within text bounds
    text_len = len(text)
    num_entities = draw(st.integers(min_value=0, max_value=min(3, text_len // 3)))
    
    entities = []
    used_ranges = []
    
    for _ in range(num_entities):
        if text_len < 2:
            break
            
        # Find a non-overlapping range
        max_attempts = 10
        for _ in range(max_attempts):
            start = draw(st.integers(min_value=0, max_value=text_len - 2))
            max_end = min(start + 20, text_len)
            if max_end <= start + 1:
                continue
            end = draw(st.integers(min_value=start + 1, max_value=max_end))
            
            # Check for overlap
            overlaps = any(
                not (end <= r_start or start >= r_end)
                for r_start, r_end in used_ranges
            )
            
            if not overlaps:
                label = draw(st.sampled_from(entity_codes)) if entity_codes else "UNKNOWN"
                entities.append([start, end, label])
                used_ranges.append((start, end))
                break
    
    return {
        "line": line,
        "text": text,
        "entities": entities
    }


@st.composite
def valid_ml_import_data(draw):
    """Generate valid ML import data with JSONL content."""
    # Generate 1-3 entity classes
    num_classes = draw(st.integers(min_value=1, max_value=3))
    entity_classes = []
    used_codes = set()
    
    for _ in range(num_classes):
        ec = draw(valid_entity_class())
        while ec["code"] in used_codes:
            ec = draw(valid_entity_class())
        used_codes.add(ec["code"])
        entity_classes.append(ec)
    
    entity_codes = list(used_codes)
    
    # Generate source name
    source = draw(valid_source_name())
    
    # Generate model metadata
    model_name = draw(st.one_of(
        st.none(),
        st.text(min_size=1, max_size=30).filter(lambda x: x.strip())
    ))
    model_version = draw(st.one_of(
        st.none(),
        st.from_regex(r'v?\d+\.\d+(\.\d+)?', fullmatch=True)
    ))
    
    # Generate 1-5 annotation records
    num_records = draw(st.integers(min_value=1, max_value=5))
    records = []
    used_lines = set()
    
    for _ in range(num_records):
        record = draw(valid_annotation_record(entity_codes))
        # Ensure unique line numbers
        while record["line"] in used_lines:
            record["line"] = draw(st.integers(min_value=1, max_value=1000))
        used_lines.add(record["line"])
        records.append(record)
    
    # Build JSONL content
    metadata = {
        "source": source,
        "version": "v1",
        "created_at": datetime.now().isoformat(),
        "state": "finalized"
    }
    if model_name:
        metadata["model_name"] = model_name
    if model_version:
        metadata["model_version"] = model_version
    
    lines = [json.dumps({"_meta": metadata})]
    for record in records:
        lines.append(json.dumps(record))
    
    jsonl_content = "\n".join(lines)
    
    return {
        "entity_classes": entity_classes,
        "source": source,
        "jsonl_content": jsonl_content,
        "expected_records": records,
        "model_name": model_name,
        "model_version": model_version,
    }


# ============================================================
# Property Tests
# ============================================================

class TestMLImportStructureProperties:
    """
    Property-based tests for ML import structure creation.
    
    Feature: ner-backoffice-api, Property 13: ML import creates proper source structure
    """
    
    @settings(max_examples=100)
    @given(import_data=valid_ml_import_data())
    def test_property_13_ml_import_creates_proper_source_structure(
        self,
        import_data: dict,
    ):
        """
        Property 13: ML import creates proper source structure
        
        For any ML annotation import, a new source directory should be 
        created with proper metadata and version files.
        
        Validates: Requirements 4.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_storage_path = Path(tmpdir)
            
            # Setup infrastructure
            fs = FileSystemAdapter(temp_storage_path)
            jsonl = JSONLStorage(base_path=temp_storage_path)
            project_repo = FileSystemProjectRepository(fs)
            dataset_repo = FileSystemDatasetRepository(fs)
            annotation_repo = FileSystemAnnotationRepository(fs, jsonl)
            
            # Create project first
            create_project_use_case = CreateProjectUseCase(project_repo, dataset_repo)
            project = create_project_use_case.execute(CreateProjectCommand(
                name="Test Project",
                entity_classes=import_data["entity_classes"],
            ))
            
            # Execute ML import
            import_use_case = ImportAnnotationsUseCase(
                project_repo=project_repo,
                annotation_repo=annotation_repo,
            )
            
            result = import_use_case.execute(ImportAnnotationsCommand(
                project_id=str(project.id),
                source=import_data["source"],
                content=import_data["jsonl_content"],
                validate_schema=False,  # Skip schema validation for this test
            ))
            
            # Assert: Source directory was created
            project_dir = temp_storage_path / "projects" / str(project.id)
            annotations_dir = project_dir / "annotations"
            source_dir = annotations_dir / import_data["source"]
            
            assert source_dir.exists(), f"Source directory should exist: {source_dir}"
            assert source_dir.is_dir(), "Source path should be a directory"
            
            # Assert: Version file was created
            version_file = source_dir / f"{result.version}.jsonl"
            assert version_file.exists(), f"Version file should exist: {version_file}"
            assert version_file.is_file(), "Version path should be a file"
            
            # Assert: Latest symlink was created
            latest_link = source_dir / "latest.jsonl"
            assert latest_link.exists(), "Latest symlink should exist"
            assert latest_link.is_symlink(), "Latest should be a symlink"
            
            # Assert: Latest symlink points to version file
            resolved = latest_link.resolve()
            assert resolved == version_file.resolve(), \
                f"Latest should point to version file. Got {resolved}, expected {version_file.resolve()}"
            
            # Assert: Version file contains valid JSONL with metadata header
            with open(version_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            assert len(lines) >= 1, "Version file should have at least metadata header"
            
            # Parse and validate metadata header
            header = json.loads(lines[0])
            assert "_meta" in header, "First line should contain _meta header"
            
            meta = header["_meta"]
            assert meta["source"] == import_data["source"], "Metadata source should match"
            assert meta["version"] == result.version, "Metadata version should match"
            assert meta["state"] == "finalized", "ML imports should be finalized"
            assert "created_at" in meta, "Metadata should contain created_at"
            
            # Assert: Annotation records were written
            annotation_lines = [json.loads(line) for line in lines[1:] if line.strip()]
            assert len(annotation_lines) == len(import_data["expected_records"]), \
                f"Should have {len(import_data['expected_records'])} annotation records"
            
            # Assert: Each record has required fields
            for record in annotation_lines:
                assert "line" in record, "Record should have line field"
                assert "text" in record, "Record should have text field"
                assert "entities" in record, "Record should have entities field"
                assert isinstance(record["line"], int), "Line should be integer"
                assert isinstance(record["text"], str), "Text should be string"
                assert isinstance(record["entities"], list), "Entities should be list"

