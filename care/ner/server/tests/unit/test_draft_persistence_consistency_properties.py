"""
Property-based tests for draft persistence consistency.

Feature: ner-backoffice-api, Property 10: Draft persistence consistency
Validates: Requirements 3.3

This tests that when annotations are saved in draft mode, the JSONL file
reflects the current state of all annotations for that source.

Key behaviors tested:
1. Saving a draft persists all annotations
2. Updating an annotation updates the persisted state
3. Multiple annotations are all reflected in the file
4. Reading back a draft returns equivalent data
"""

import pytest
import tempfile
from pathlib import Path
from datetime import datetime
from hypothesis import given, strategies as st, settings, assume

from care.ner.server.domain.aggregates.annotation_version import (
    AnnotationVersion,
    Annotation,
)
from care.ner.server.domain.value_objects import AnnotationState, EntityTuple
from care.ner.server.infrastructure.storage.jsonl_storage import JSONLStorage
from care.ner.server.infrastructure.storage.filesystem import FileSystemAdapter
from care.ner.server.infrastructure.repositories.filesystem_annotation_repository import (
    FileSystemAnnotationRepository,
)


# ============================================================
# Hypothesis Strategies
# ============================================================

@st.composite
def valid_source_name(draw):
    """Generate valid source names (e.g., 'manual', 'spacy-base')."""
    return draw(st.text(
        alphabet='abcdefghijklmnopqrstuvwxyz0123456789',
        min_size=2,
        max_size=20
    ).filter(lambda x: x.strip() and x[0].isalpha()))


@st.composite
def valid_sentence_text(draw):
    """Generate valid sentence text (non-empty, printable)."""
    return draw(st.text(
        alphabet=st.characters(whitelist_categories=('L', 'N', 'P', 'Z')),
        min_size=5,
        max_size=200
    ).filter(lambda x: x.strip()))


@st.composite
def valid_entity_for_text(draw, text: str):
    """Generate a valid entity tuple for given text."""
    text_len = len(text)
    assume(text_len >= 2)
    
    start = draw(st.integers(min_value=0, max_value=text_len - 2))
    end = draw(st.integers(min_value=start + 1, max_value=text_len))
    label = draw(st.text(
        alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ',
        min_size=2,
        max_size=5
    ))
    
    return EntityTuple(start=start, end=end, label=label)


@st.composite
def valid_annotation(draw, line: int = None):
    """Generate a valid annotation with entities."""
    if line is None:
        line = draw(st.integers(min_value=1, max_value=1000))
    
    text = draw(valid_sentence_text())
    
    # Generate valid entities for this text
    num_entities = draw(st.integers(min_value=0, max_value=3))
    entities = []
    
    for _ in range(num_entities):
        if len(text) >= 2:
            entity = draw(valid_entity_for_text(text))
            entities.append(entity)
    
    return Annotation(line=line, text=text, entities=entities)


@st.composite
def valid_annotation_set(draw, min_count: int = 1, max_count: int = 10):
    """Generate a set of annotations with unique line numbers."""
    count = draw(st.integers(min_value=min_count, max_value=max_count))
    
    # Generate unique line numbers
    line_numbers = draw(st.lists(
        st.integers(min_value=1, max_value=1000),
        min_size=count,
        max_size=count,
        unique=True
    ))
    
    annotations = {}
    for line in line_numbers:
        ann = draw(valid_annotation(line=line))
        annotations[line] = ann
    
    return annotations


@st.composite
def valid_project_id(draw):
    """Generate a valid project ID."""
    return draw(st.uuids().map(str))


# ============================================================
# Property Tests
# ============================================================

class TestDraftPersistenceConsistencyProperties:
    """
    Property-based tests for draft persistence consistency.
    
    Feature: ner-backoffice-api, Property 10: Draft persistence consistency
    Validates: Requirements 3.3
    """
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_10_draft_persists_all_annotations(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 10: Draft persistence consistency
        
        For any set of annotations saved in draft mode, the JSONL file should
        contain all annotations for that source.
        
        Validates: Requirements 3.3
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("draft.jsonl")
            
            # Create draft with annotations
            draft = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations=annotations,
                created_at=datetime.now(),
            )
            
            # Persist draft
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read back
            read_metadata, read_records = storage.read_with_metadata(test_file)
            
            # Assert: All annotations are persisted
            assert len(read_records) == len(annotations), (
                f"Number of persisted annotations should match.\n"
                f"Expected: {len(annotations)}\n"
                f"Got: {len(read_records)}"
            )
            
            # Assert: Each annotation is correctly persisted
            persisted_lines = {r["line"] for r in read_records}
            original_lines = set(annotations.keys())
            
            assert persisted_lines == original_lines, (
                f"Persisted line numbers should match original.\n"
                f"Expected: {original_lines}\n"
                f"Got: {persisted_lines}"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_10_draft_round_trip_preserves_content(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 10: Draft persistence consistency
        
        For any draft saved and read back, the annotation content (text, entities)
        should be preserved exactly.
        
        Validates: Requirements 3.3
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("draft.jsonl")
            
            # Create and persist draft
            draft = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations=annotations,
                created_at=datetime.now(),
            )
            
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read back and reconstruct
            read_metadata, read_records = storage.read_with_metadata(test_file)
            reconstructed = AnnotationVersion.from_jsonl_data(read_metadata, read_records)
            
            # Assert: Each annotation content matches
            for line_num, original_ann in annotations.items():
                reconstructed_ann = reconstructed.annotations.get(line_num)
                
                assert reconstructed_ann is not None, (
                    f"Annotation for line {line_num} should exist after round-trip"
                )
                
                assert reconstructed_ann.text == original_ann.text, (
                    f"Text for line {line_num} should match.\n"
                    f"Expected: {original_ann.text}\n"
                    f"Got: {reconstructed_ann.text}"
                )
                
                assert len(reconstructed_ann.entities) == len(original_ann.entities), (
                    f"Entity count for line {line_num} should match.\n"
                    f"Expected: {len(original_ann.entities)}\n"
                    f"Got: {len(reconstructed_ann.entities)}"
                )
                
                # Check each entity
                for i, (orig_ent, recon_ent) in enumerate(
                    zip(original_ann.entities, reconstructed_ann.entities)
                ):
                    assert orig_ent.start == recon_ent.start, (
                        f"Entity {i} start for line {line_num} should match"
                    )
                    assert orig_ent.end == recon_ent.end, (
                        f"Entity {i} end for line {line_num} should match"
                    )
                    assert orig_ent.label == recon_ent.label, (
                        f"Entity {i} label for line {line_num} should match"
                    )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        initial_ann=valid_annotation(line=1),
        updated_text=valid_sentence_text()
    )
    def test_property_10_draft_update_reflects_in_file(
        self,
        source: str,
        initial_ann: Annotation,
        updated_text: str,
    ):
        """
        Feature: ner-backoffice-api, Property 10: Draft persistence consistency
        
        For any annotation updated in draft mode, the JSONL file should reflect
        the updated state, not the original.
        
        Validates: Requirements 3.3
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("draft.jsonl")
            
            # Create initial draft
            draft = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations={initial_ann.line: initial_ann},
                created_at=datetime.now(),
            )
            
            # Persist initial draft
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            storage.write_with_metadata(test_file, metadata, records)
            
            # Update annotation with new text (no entities to avoid validation issues)
            updated_ann = Annotation(
                line=initial_ann.line,
                text=updated_text,
                entities=[]
            )
            draft.add_annotation(updated_ann)
            
            # Persist updated draft
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read back
            read_metadata, read_records = storage.read_with_metadata(test_file)
            
            # Assert: File reflects updated state
            assert len(read_records) == 1, "Should have exactly one annotation"
            
            persisted_ann = read_records[0]
            assert persisted_ann["text"] == updated_text, (
                f"Persisted text should be updated.\n"
                f"Expected: {updated_text}\n"
                f"Got: {persisted_ann['text']}"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=2, max_count=5)
    )
    def test_property_10_draft_metadata_reflects_current_state(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 10: Draft persistence consistency
        
        For any draft saved, the metadata should reflect the current state
        including annotation count and entity count.
        
        Validates: Requirements 3.3
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("draft.jsonl")
            
            # Create draft
            draft = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations=annotations,
                created_at=datetime.now(),
            )
            
            # Persist draft
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read metadata
            read_metadata = storage.read_metadata_only(test_file)
            
            # Assert: Metadata reflects current state
            assert read_metadata["source"] == source, (
                f"Source should match.\n"
                f"Expected: {source}\n"
                f"Got: {read_metadata['source']}"
            )
            
            assert read_metadata["version"] == "draft", (
                f"Version should be 'draft'.\n"
                f"Got: {read_metadata['version']}"
            )
            
            assert read_metadata["state"] == "draft", (
                f"State should be 'draft'.\n"
                f"Got: {read_metadata['state']}"
            )
            
            # Check stats if present
            if "stats" in read_metadata:
                expected_ann_count = len(annotations)
                expected_entity_count = sum(
                    len(ann.entities) for ann in annotations.values()
                )
                
                assert read_metadata["stats"]["annotation_count"] == expected_ann_count, (
                    f"Annotation count should match.\n"
                    f"Expected: {expected_ann_count}\n"
                    f"Got: {read_metadata['stats']['annotation_count']}"
                )
                
                assert read_metadata["stats"]["entity_count"] == expected_entity_count, (
                    f"Entity count should match.\n"
                    f"Expected: {expected_entity_count}\n"
                    f"Got: {read_metadata['stats']['entity_count']}"
                )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        ann1=valid_annotation(line=1),
        ann2=valid_annotation(line=2),
    )
    def test_property_10_sequential_saves_accumulate_correctly(
        self,
        source: str,
        ann1: Annotation,
        ann2: Annotation,
    ):
        """
        Feature: ner-backoffice-api, Property 10: Draft persistence consistency
        
        For any sequence of annotation saves to a draft, the final file should
        contain all annotations in their latest state.
        
        Validates: Requirements 3.3
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("draft.jsonl")
            
            # Create draft with first annotation
            draft = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations={ann1.line: ann1},
                created_at=datetime.now(),
            )
            
            # Persist first save
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            storage.write_with_metadata(test_file, metadata, records)
            
            # Add second annotation
            draft.add_annotation(ann2)
            
            # Persist second save
            metadata = draft.get_metadata_dict()
            records = draft.get_annotations_list()
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read back
            read_metadata, read_records = storage.read_with_metadata(test_file)
            
            # Assert: Both annotations are present
            assert len(read_records) == 2, (
                f"Should have 2 annotations after sequential saves.\n"
                f"Got: {len(read_records)}"
            )
            
            persisted_lines = {r["line"] for r in read_records}
            assert persisted_lines == {ann1.line, ann2.line}, (
                f"Both line numbers should be present.\n"
                f"Expected: {{{ann1.line}, {ann2.line}}}\n"
                f"Got: {persisted_lines}"
            )
