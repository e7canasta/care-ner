"""
Property-based tests for self-contained metadata.

Feature: ner-backoffice-api, Property 28: Self-contained metadata
Validates: Requirements 7.4

This tests that JSONL files have self-contained metadata headers that:
1. Contain all necessary information for standalone operation
2. Include required fields: source, version, state, created_at
3. Can be used to reconstruct the annotation version without external data
4. Are the single source of truth for the file's identity and state

Key behaviors tested:
1. Metadata header contains all required fields for standalone operation
2. Metadata is sufficient to identify the file's source and version
3. Metadata includes state information for proper handling
4. Metadata includes timestamp for audit/tracking purposes
5. Optional fields (stats, model info) are preserved when present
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
from care.ner.server.domain.value_objects import (
    AnnotationState,
    EntityTuple,
    VersionMetadata,
)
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


@st.composite
def valid_annotation_version_finalized(draw):
    """Generate a valid finalized AnnotationVersion."""
    source = draw(valid_source_name())
    version = draw(st.text(
        alphabet='abcdefghijklmnopqrstuvwxyz0123456789',
        min_size=1,
        max_size=10
    ).filter(lambda x: x.strip() and x != "draft"))
    
    # Generate some annotations
    num_annotations = draw(st.integers(min_value=0, max_value=10))
    annotations = {}
    
    for _ in range(num_annotations):
        ann = draw(valid_annotation())
        annotations[ann.line] = ann
    
    created_at = datetime.now()
    
    # Create metadata for finalized version
    metadata = VersionMetadata(
        source=source,
        version=version,
        created_at=created_at,
        state=AnnotationState.FINALIZED,
        stats={
            "annotation_count": len(annotations),
            "entity_count": sum(len(ann.entities) for ann in annotations.values()),
        }
    )
    
    return AnnotationVersion(
        source=source,
        version=version,
        state=AnnotationState.FINALIZED,
        annotations=annotations,
        metadata=metadata,
        created_at=created_at,
    )


@st.composite
def valid_model_metadata(draw):
    """Generate valid model metadata for ML imports."""
    return {
        "model_name": draw(st.text(
            alphabet='abcdefghijklmnopqrstuvwxyz0123456789-_',
            min_size=2,
            max_size=30
        ).filter(lambda x: x.strip())),
        "model_version": draw(st.text(
            alphabet='0123456789.',
            min_size=1,
            max_size=10
        ).filter(lambda x: x.strip())),
        "parameters": draw(st.dictionaries(
            st.text(alphabet='abcdefghijklmnopqrstuvwxyz_', min_size=1, max_size=20),
            st.one_of(st.integers(), st.floats(allow_nan=False, allow_infinity=False), st.text(max_size=50)),
            max_size=5
        ))
    }


# ============================================================
# Required Fields for Self-Contained Metadata
# ============================================================

# These are the minimum required fields for a JSONL file to be self-contained
REQUIRED_METADATA_FIELDS = ["source", "version", "state", "created_at"]


# ============================================================
# Property Tests
# ============================================================

class TestSelfContainedMetadataProperties:
    """
    Property-based tests for self-contained metadata.
    
    Feature: ner-backoffice-api, Property 28: Self-contained metadata
    Validates: Requirements 7.4
    """
    
    @settings(max_examples=100)
    @given(draft=valid_annotation_version_draft())
    def test_property_28_draft_metadata_contains_required_fields(
        self,
        draft: AnnotationVersion,
    ):
        """
        Feature: ner-backoffice-api, Property 28: Self-contained metadata
        
        For any draft annotation version, the metadata header should contain
        all required fields for standalone operation: source, version, state, created_at.
        
        Validates: Requirements 7.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("draft.jsonl")
            
            # Get metadata and annotations from draft
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            
            # Write draft to JSONL
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read metadata back
            read_metadata = storage.read_metadata_only(test_file)
            
            # Assert: All required fields are present
            for field in REQUIRED_METADATA_FIELDS:
                assert field in read_metadata, (
                    f"Self-contained metadata must include '{field}'.\n"
                    f"Metadata: {read_metadata}"
                )
            
            # Assert: Fields have valid values
            assert read_metadata["source"] == draft.source, (
                f"Source should match: expected '{draft.source}', got '{read_metadata['source']}'"
            )
            assert read_metadata["version"] == draft.version, (
                f"Version should match: expected '{draft.version}', got '{read_metadata['version']}'"
            )
            assert read_metadata["state"] in ["draft", "finalized"], (
                f"State should be 'draft' or 'finalized', got '{read_metadata['state']}'"
            )
            assert read_metadata["created_at"], (
                "created_at should have a value"
            )
    
    @settings(max_examples=100)
    @given(finalized=valid_annotation_version_finalized())
    def test_property_28_finalized_metadata_contains_required_fields(
        self,
        finalized: AnnotationVersion,
    ):
        """
        Feature: ner-backoffice-api, Property 28: Self-contained metadata
        
        For any finalized annotation version, the metadata header should contain
        all required fields for standalone operation.
        
        Validates: Requirements 7.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("v1.jsonl")
            
            # Get metadata and annotations from finalized version
            metadata = finalized.get_metadata_dict()
            records = finalized.get_annotations_list()
            
            # Write to JSONL
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read metadata back
            read_metadata = storage.read_metadata_only(test_file)
            
            # Assert: All required fields are present
            for field in REQUIRED_METADATA_FIELDS:
                assert field in read_metadata, (
                    f"Self-contained metadata must include '{field}'.\n"
                    f"Metadata: {read_metadata}"
                )
            
            # Assert: State is finalized
            assert read_metadata["state"] == "finalized", (
                f"Finalized version should have state 'finalized', got '{read_metadata['state']}'"
            )
    
    @settings(max_examples=100)
    @given(draft=valid_annotation_version_draft())
    def test_property_28_metadata_sufficient_for_reconstruction(
        self,
        draft: AnnotationVersion,
    ):
        """
        Feature: ner-backoffice-api, Property 28: Self-contained metadata
        
        For any JSONL file, the metadata should be sufficient to reconstruct
        the AnnotationVersion without any external data sources.
        
        Validates: Requirements 7.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("draft.jsonl")
            
            # Get metadata and annotations from draft
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            
            # Write draft to JSONL
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read back metadata and records
            read_metadata, read_records = storage.read_with_metadata(test_file)
            
            # Reconstruct AnnotationVersion using only the file contents
            reconstructed = AnnotationVersion.from_jsonl_data(read_metadata, read_records)
            
            # Assert: Reconstruction succeeded with correct identity
            assert reconstructed.source == draft.source, (
                f"Reconstructed source should match original"
            )
            assert reconstructed.version == draft.version, (
                f"Reconstructed version should match original"
            )
            assert reconstructed.state == draft.state, (
                f"Reconstructed state should match original"
            )
            assert reconstructed.annotation_count == draft.annotation_count, (
                f"Reconstructed annotation count should match original"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        version=valid_version_name(),
        model_meta=valid_model_metadata()
    )
    def test_property_28_optional_model_metadata_preserved(
        self,
        source: str,
        version: str,
        model_meta: dict,
    ):
        """
        Feature: ner-backoffice-api, Property 28: Self-contained metadata
        
        For any JSONL file with optional model metadata (ML imports),
        the metadata should preserve all model information for standalone operation.
        
        Validates: Requirements 7.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("ml_import.jsonl")
            
            # Create metadata with model information
            metadata = {
                "source": source,
                "version": version,
                "state": "finalized",
                "created_at": datetime.now().isoformat(),
                "model_name": model_meta["model_name"],
                "model_version": model_meta["model_version"],
                "parameters": model_meta["parameters"],
            }
            
            # Write to JSONL
            storage.write_with_metadata(test_file, metadata, [])
            
            # Read metadata back
            read_metadata = storage.read_metadata_only(test_file)
            
            # Assert: Required fields present
            for field in REQUIRED_METADATA_FIELDS:
                assert field in read_metadata, (
                    f"Self-contained metadata must include '{field}'"
                )
            
            # Assert: Model metadata preserved
            assert read_metadata.get("model_name") == model_meta["model_name"], (
                f"Model name should be preserved"
            )
            assert read_metadata.get("model_version") == model_meta["model_version"], (
                f"Model version should be preserved"
            )
            assert read_metadata.get("parameters") == model_meta["parameters"], (
                f"Model parameters should be preserved"
            )
    
    @settings(max_examples=100)
    @given(draft=valid_annotation_version_draft())
    def test_property_28_stats_included_for_self_description(
        self,
        draft: AnnotationVersion,
    ):
        """
        Feature: ner-backoffice-api, Property 28: Self-contained metadata
        
        For any JSONL file, the metadata should include stats (annotation_count,
        entity_count) for self-description without parsing all records.
        
        Validates: Requirements 7.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("draft.jsonl")
            
            # Get metadata and annotations from draft
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            
            # Write draft to JSONL
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read metadata only (not records)
            read_metadata = storage.read_metadata_only(test_file)
            
            # Assert: Stats are included
            assert "stats" in read_metadata, (
                f"Self-contained metadata should include stats.\n"
                f"Metadata: {read_metadata}"
            )
            
            stats = read_metadata["stats"]
            assert "annotation_count" in stats, (
                "Stats should include annotation_count"
            )
            assert "entity_count" in stats, (
                "Stats should include entity_count"
            )
            
            # Assert: Stats match actual counts
            assert stats["annotation_count"] == draft.annotation_count, (
                f"annotation_count should match: expected {draft.annotation_count}, "
                f"got {stats['annotation_count']}"
            )
            assert stats["entity_count"] == draft.entity_count, (
                f"entity_count should match: expected {draft.entity_count}, "
                f"got {stats['entity_count']}"
            )

    
    @settings(max_examples=100)
    @given(draft=valid_annotation_version_draft())
    def test_property_28_metadata_is_single_source_of_truth(
        self,
        draft: AnnotationVersion,
    ):
        """
        Feature: ner-backoffice-api, Property 28: Self-contained metadata
        
        For any JSONL file, the metadata header should be the single source
        of truth for the file's identity, not requiring external manifest or config.
        
        Validates: Requirements 7.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("draft.jsonl")
            
            # Get metadata and annotations from draft
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            
            # Write draft to JSONL
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read metadata only - this should be sufficient to identify the file
            read_metadata = storage.read_metadata_only(test_file)
            
            # Assert: Can determine file identity from metadata alone
            # (no need to check filename, directory, or external manifest)
            file_identity = {
                "source": read_metadata["source"],
                "version": read_metadata["version"],
                "state": read_metadata["state"],
            }
            
            assert file_identity["source"] == draft.source, (
                "Metadata should be authoritative for source identity"
            )
            assert file_identity["version"] == draft.version, (
                "Metadata should be authoritative for version identity"
            )
            assert file_identity["state"] == draft.state.value, (
                "Metadata should be authoritative for state"
            )
    
    @settings(max_examples=100)
    @given(draft=valid_annotation_version_draft())
    def test_property_28_metadata_portable_without_external_deps(
        self,
        draft: AnnotationVersion,
    ):
        """
        Feature: ner-backoffice-api, Property 28: Self-contained metadata
        
        For any JSONL file, the metadata should not contain absolute paths
        or external references that would break portability.
        
        Validates: Requirements 7.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("draft.jsonl")
            
            # Get metadata and annotations from draft
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            
            # Write draft to JSONL
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read raw file content
            full_path = Path(tmpdir) / test_file
            with open(full_path, 'r', encoding='utf-8') as f:
                first_line = f.readline()
            
            # Parse metadata
            header = json.loads(first_line)
            meta = header["_meta"]
            
            # Assert: No absolute paths in metadata
            meta_str = json.dumps(meta)
            assert not meta_str.startswith('/'), (
                "Metadata should not contain absolute paths"
            )
            assert ':\\' not in meta_str, (
                "Metadata should not contain Windows absolute paths"
            )
            
            # Assert: No external file references
            assert "file://" not in meta_str, (
                "Metadata should not contain file:// references"
            )
            assert "http://" not in meta_str and "https://" not in meta_str, (
                "Metadata should not contain external URL references"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        description=st.text(min_size=1, max_size=200).filter(lambda x: x.strip()),
        created_by=st.text(min_size=1, max_size=50).filter(lambda x: x.strip())
    )
    def test_property_28_optional_descriptive_fields_preserved(
        self,
        source: str,
        description: str,
        created_by: str,
    ):
        """
        Feature: ner-backoffice-api, Property 28: Self-contained metadata
        
        For any JSONL file with optional descriptive fields (description, created_by),
        these should be preserved for documentation purposes.
        
        Validates: Requirements 7.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("annotated.jsonl")
            
            # Create metadata with optional descriptive fields
            metadata = {
                "source": source,
                "version": "v1",
                "state": "finalized",
                "created_at": datetime.now().isoformat(),
                "description": description,
                "created_by": created_by,
            }
            
            # Write to JSONL
            storage.write_with_metadata(test_file, metadata, [])
            
            # Read metadata back
            read_metadata = storage.read_metadata_only(test_file)
            
            # Assert: Required fields present
            for field in REQUIRED_METADATA_FIELDS:
                assert field in read_metadata
            
            # Assert: Optional descriptive fields preserved
            assert read_metadata.get("description") == description, (
                f"Description should be preserved"
            )
            assert read_metadata.get("created_by") == created_by, (
                f"created_by should be preserved"
            )
    
    @settings(max_examples=100)
    @given(draft=valid_annotation_version_draft())
    def test_property_28_created_at_is_valid_timestamp(
        self,
        draft: AnnotationVersion,
    ):
        """
        Feature: ner-backoffice-api, Property 28: Self-contained metadata
        
        For any JSONL file, the created_at field should be a valid ISO timestamp
        that can be parsed for audit and tracking purposes.
        
        Validates: Requirements 7.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("draft.jsonl")
            
            # Get metadata and annotations from draft
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            
            # Write draft to JSONL
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read metadata back
            read_metadata = storage.read_metadata_only(test_file)
            
            # Assert: created_at is present and parseable
            assert "created_at" in read_metadata, (
                "created_at is required for self-contained metadata"
            )
            
            created_at_str = read_metadata["created_at"]
            
            # Should be parseable as ISO timestamp
            try:
                parsed_dt = datetime.fromisoformat(created_at_str.replace('Z', '+00:00'))
                assert parsed_dt is not None
            except ValueError as e:
                pytest.fail(
                    f"created_at should be valid ISO timestamp.\n"
                    f"Value: {created_at_str}\n"
                    f"Error: {e}"
                )
