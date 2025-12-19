"""
Property-based tests for JSONL format with metadata header.

Feature: ner-backoffice-api, Property 8: JSONL format with metadata header
Validates: Requirements 3.1

This tests that when annotation drafts are created, the resulting file has:
1. Valid JSONL format
2. A complete _meta header as the first line
3. Self-contained metadata (auto-contenido)
"""

import pytest
import tempfile
import json
from pathlib import Path
from datetime import datetime
from hypothesis import given, strategies as st, settings, assume

from care.ner.server.domain.aggregates.annotation_version import (
    AnnotationVersion,
    Annotation,
)
from care.ner.server.domain.value_objects import AnnotationState, EntityTuple
from care.ner.server.infrastructure.storage.jsonl_storage import JSONLStorage


# ============================================================
# Hypothesis Strategies
# ============================================================

@st.composite
def valid_source_name(draw):
    """Generate valid source names (e.g., 'manual', 'spacy-base')."""
    return draw(st.text(
        alphabet='abcdefghijklmnopqrstuvwxyz0123456789-_',
        min_size=1,
        max_size=30
    ).filter(lambda x: x.strip() and not x.startswith('-') and not x.startswith('_')))


@st.composite
def valid_version_name(draw):
    """Generate valid version names (e.g., 'draft', 'v1', 'run1')."""
    return draw(st.one_of(
        st.just("draft"),
        st.text(
            alphabet='abcdefghijklmnopqrstuvwxyz0123456789',
            min_size=1,
            max_size=20
        ).filter(lambda x: x.strip())
    ))


@st.composite
def valid_sentence_text(draw):
    """Generate valid sentence text."""
    return draw(st.text(
        min_size=1,
        max_size=500
    ).filter(lambda x: x.strip()))


@st.composite
def valid_entity_for_text(draw, text: str):
    """Generate a valid entity tuple for given text."""
    text_len = len(text)
    if text_len < 2:
        return None
    
    start = draw(st.integers(min_value=0, max_value=text_len - 1))
    end = draw(st.integers(min_value=start + 1, max_value=text_len))
    label = draw(st.text(
        alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_',
        min_size=2,
        max_size=10
    ))
    
    return EntityTuple(start=start, end=end, label=label)


@st.composite
def valid_annotation(draw):
    """Generate a valid annotation with entities."""
    line = draw(st.integers(min_value=1, max_value=10000))
    text = draw(valid_sentence_text())
    
    # Generate valid entities for this text
    num_entities = draw(st.integers(min_value=0, max_value=5))
    entities = []
    
    for _ in range(num_entities):
        if len(text) >= 2:
            entity = draw(valid_entity_for_text(text))
            if entity:
                entities.append(entity)
    
    return Annotation(line=line, text=text, entities=entities)


@st.composite
def valid_annotation_version_draft(draw):
    """Generate a valid draft AnnotationVersion."""
    source = draw(valid_source_name())
    version = "draft"  # Drafts always have version "draft"
    
    # Generate some annotations
    num_annotations = draw(st.integers(min_value=0, max_value=10))
    annotations = {}
    
    for _ in range(num_annotations):
        ann = draw(valid_annotation())
        annotations[ann.line] = ann
    
    return AnnotationVersion(
        source=source,
        version=version,
        state=AnnotationState.DRAFT,
        annotations=annotations,
        created_at=datetime.now(),
    )


# ============================================================
# Property Tests
# ============================================================

class TestJSONLFormatMetadataProperties:
    """
    Property-based tests for JSONL format with metadata header.
    
    Feature: ner-backoffice-api, Property 8: JSONL format with metadata header
    Validates: Requirements 3.1
    """
    
    @settings(max_examples=100)
    @given(draft=valid_annotation_version_draft())
    def test_property_8_draft_creates_valid_jsonl_format(
        self,
        draft: AnnotationVersion,
    ):
        """
        Feature: ner-backoffice-api, Property 8: JSONL format with metadata header
        
        For any annotation draft created, the file should have valid JSONL format
        where each line is a valid JSON object.
        
        Validates: Requirements 3.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("draft.jsonl")
            
            # Get metadata and annotations from draft
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            
            # Write draft to JSONL
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read raw file and verify each line is valid JSON
            full_path = Path(tmpdir) / test_file
            with open(full_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            # Assert: File is not empty (at least metadata header)
            assert len(lines) >= 1, "JSONL file should have at least metadata header"
            
            # Assert: Each line is valid JSON
            for i, line in enumerate(lines, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    json.loads(line)
                except json.JSONDecodeError as e:
                    pytest.fail(f"Line {i} is not valid JSON: {e}\nContent: {line}")
    
    @settings(max_examples=100)
    @given(draft=valid_annotation_version_draft())
    def test_property_8_draft_has_meta_header_first_line(
        self,
        draft: AnnotationVersion,
    ):
        """
        Feature: ner-backoffice-api, Property 8: JSONL format with metadata header
        
        For any annotation draft created, the first line should contain
        a _meta header with complete metadata.
        
        Validates: Requirements 3.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("draft.jsonl")
            
            # Get metadata and annotations from draft
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            
            # Write draft to JSONL
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read first line
            full_path = Path(tmpdir) / test_file
            with open(full_path, 'r', encoding='utf-8') as f:
                first_line = f.readline().strip()
            
            # Parse first line
            first_obj = json.loads(first_line)
            
            # Assert: First line has _meta key
            assert "_meta" in first_obj, (
                f"First line must contain _meta key.\n"
                f"Got: {first_obj}"
            )
            
            # Assert: _meta contains the metadata
            assert first_obj["_meta"] == metadata, (
                f"_meta content should match original metadata.\n"
                f"Expected: {metadata}\n"
                f"Got: {first_obj['_meta']}"
            )
    
    @settings(max_examples=100)
    @given(draft=valid_annotation_version_draft())
    def test_property_8_metadata_is_self_contained(
        self,
        draft: AnnotationVersion,
    ):
        """
        Feature: ner-backoffice-api, Property 8: JSONL format with metadata header
        
        For any annotation draft created, the metadata header should be
        self-contained with all required fields for standalone operation.
        
        Required fields: source, version, state, created_at
        
        Validates: Requirements 3.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("draft.jsonl")
            
            # Get metadata and annotations from draft
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            
            # Write draft to JSONL
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read metadata using storage
            read_metadata = storage.read_metadata_only(test_file)
            
            # Assert: Required fields are present
            required_fields = ["source", "version", "state", "created_at"]
            for field in required_fields:
                assert field in read_metadata, (
                    f"Metadata must contain '{field}' for self-contained operation.\n"
                    f"Metadata: {read_metadata}"
                )
            
            # Assert: Source matches
            assert read_metadata["source"] == draft.source, (
                f"Source should match draft source.\n"
                f"Expected: {draft.source}\n"
                f"Got: {read_metadata['source']}"
            )
            
            # Assert: Version matches
            assert read_metadata["version"] == draft.version, (
                f"Version should match draft version.\n"
                f"Expected: {draft.version}\n"
                f"Got: {read_metadata['version']}"
            )
            
            # Assert: State is present and valid
            assert read_metadata["state"] in ["draft", "finalized"], (
                f"State should be 'draft' or 'finalized'.\n"
                f"Got: {read_metadata['state']}"
            )
    
    @settings(max_examples=100)
    @given(draft=valid_annotation_version_draft())
    def test_property_8_annotations_follow_header(
        self,
        draft: AnnotationVersion,
    ):
        """
        Feature: ner-backoffice-api, Property 8: JSONL format with metadata header
        
        For any annotation draft created, annotation records should follow
        the metadata header (lines 2+) and each should be a valid annotation object.
        
        Validates: Requirements 3.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("draft.jsonl")
            
            # Get metadata and annotations from draft
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            
            # Write draft to JSONL
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read all lines
            full_path = Path(tmpdir) / test_file
            with open(full_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            # Skip header (line 1), check annotation lines
            annotation_lines = [l.strip() for l in lines[1:] if l.strip()]
            
            # Assert: Number of annotation lines matches records
            assert len(annotation_lines) == len(records), (
                f"Number of annotation lines should match records.\n"
                f"Expected: {len(records)}\n"
                f"Got: {len(annotation_lines)}"
            )
            
            # Assert: Each annotation line has required fields
            for i, line in enumerate(annotation_lines):
                obj = json.loads(line)
                
                # Should NOT have _meta (that's only for header)
                assert "_meta" not in obj, (
                    f"Annotation line {i+2} should not have _meta key.\n"
                    f"Got: {obj}"
                )
                
                # Should have annotation fields
                assert "line" in obj, f"Annotation should have 'line' field: {obj}"
                assert "text" in obj, f"Annotation should have 'text' field: {obj}"
                assert "entities" in obj, f"Annotation should have 'entities' field: {obj}"
    
    @settings(max_examples=100)
    @given(draft=valid_annotation_version_draft())
    def test_property_8_draft_can_be_read_back(
        self,
        draft: AnnotationVersion,
    ):
        """
        Feature: ner-backoffice-api, Property 8: JSONL format with metadata header
        
        For any annotation draft created, the file should be readable
        and reconstructable into an equivalent AnnotationVersion.
        
        Validates: Requirements 3.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("draft.jsonl")
            
            # Get metadata and annotations from draft
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            
            # Write draft to JSONL
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read back
            read_metadata, read_records = storage.read_with_metadata(test_file)
            
            # Reconstruct AnnotationVersion
            reconstructed = AnnotationVersion.from_jsonl_data(read_metadata, read_records)
            
            # Assert: Core properties match
            assert reconstructed.source == draft.source, (
                f"Source should match.\n"
                f"Expected: {draft.source}\n"
                f"Got: {reconstructed.source}"
            )
            
            assert reconstructed.version == draft.version, (
                f"Version should match.\n"
                f"Expected: {draft.version}\n"
                f"Got: {reconstructed.version}"
            )
            
            # Assert: Annotation count matches
            assert reconstructed.annotation_count == draft.annotation_count, (
                f"Annotation count should match.\n"
                f"Expected: {draft.annotation_count}\n"
                f"Got: {reconstructed.annotation_count}"
            )
            
            # Assert: Each annotation matches
            for line_num in draft.annotations:
                original = draft.annotations[line_num]
                reconstructed_ann = reconstructed.annotations.get(line_num)
                
                assert reconstructed_ann is not None, (
                    f"Annotation for line {line_num} should exist"
                )
                
                assert reconstructed_ann.line == original.line
                assert reconstructed_ann.text == original.text
                assert len(reconstructed_ann.entities) == len(original.entities)
    
    @settings(max_examples=100)
    @given(source=valid_source_name())
    def test_property_8_empty_draft_has_valid_format(
        self,
        source: str,
    ):
        """
        Feature: ner-backoffice-api, Property 8: JSONL format with metadata header
        
        For any empty annotation draft (no annotations yet), the file should
        still have valid JSONL format with complete metadata header.
        
        Validates: Requirements 3.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("draft.jsonl")
            
            # Create empty draft
            draft = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations={},
                created_at=datetime.now(),
            )
            
            # Get metadata and annotations from draft
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            
            # Write draft to JSONL
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read raw file
            full_path = Path(tmpdir) / test_file
            with open(full_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Assert: File has exactly one line (metadata header)
            lines = [l for l in content.strip().split('\n') if l.strip()]
            assert len(lines) == 1, (
                f"Empty draft should have exactly 1 line (metadata header).\n"
                f"Got {len(lines)} lines"
            )
            
            # Assert: That line is valid metadata header
            first_obj = json.loads(lines[0])
            assert "_meta" in first_obj
            assert first_obj["_meta"]["source"] == source
            assert first_obj["_meta"]["version"] == "draft"

