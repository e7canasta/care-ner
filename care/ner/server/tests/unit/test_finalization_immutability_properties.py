"""
Property-based tests for finalization immutability.

Feature: ner-backoffice-api, Property 11: Finalization creates immutable version
Validates: Requirements 3.4

This tests that when a draft is finalized:
1. A new immutable version is created
2. The draft file is removed
3. The finalized version cannot be modified
4. The finalized version preserves all annotations from the draft

Key behaviors tested:
1. Finalization creates a new version with FINALIZED state
2. Draft file is deleted after finalization
3. Attempting to modify a finalized version raises InvalidStateTransition
4. All annotations from draft are preserved in finalized version
5. Finalization is idempotent (cannot finalize twice)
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
from care.ner.server.domain.value_objects import (
    AnnotationState,
    EntityTuple,
    ProjectId,
)
from care.ner.server.domain.exceptions import InvalidStateTransition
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
def valid_version_name(draw):
    """Generate valid version names (e.g., 'v1', 'v2')."""
    num = draw(st.integers(min_value=1, max_value=100))
    return f"v{num}"


# ============================================================
# Property Tests
# ============================================================

class TestFinalizationImmutabilityProperties:
    """
    Property-based tests for finalization immutability.
    
    Feature: ner-backoffice-api, Property 11: Finalization creates immutable version
    Validates: Requirements 3.4
    """
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        version_name=valid_version_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_11_finalization_creates_finalized_state(
        self,
        source: str,
        version_name: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 11: Finalization creates immutable version
        
        For any draft finalization, the resulting version should have FINALIZED state.
        
        Validates: Requirements 3.4
        """
        # Create draft
        draft = AnnotationVersion(
            source=source,
            version="draft",
            state=AnnotationState.DRAFT,
            annotations=annotations,
            created_at=datetime.now(),
        )
        
        # Finalize
        finalized = draft.finalize(version_name)
        
        # Assert: Finalized version has FINALIZED state
        assert finalized.state == AnnotationState.FINALIZED, (
            f"Finalized version should have FINALIZED state.\n"
            f"Got: {finalized.state}"
        )
        
        assert finalized.is_finalized, (
            "is_finalized property should return True"
        )
        
        assert not finalized.is_draft, (
            "is_draft property should return False"
        )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        version_name=valid_version_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_11_finalization_preserves_all_annotations(
        self,
        source: str,
        version_name: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 11: Finalization creates immutable version
        
        For any draft finalization, all annotations from the draft should be
        preserved in the finalized version.
        
        Validates: Requirements 3.4
        """
        # Create draft
        draft = AnnotationVersion(
            source=source,
            version="draft",
            state=AnnotationState.DRAFT,
            annotations=annotations,
            created_at=datetime.now(),
        )
        
        # Finalize
        finalized = draft.finalize(version_name)
        
        # Assert: All annotations are preserved
        assert len(finalized.annotations) == len(annotations), (
            f"Finalized version should have same number of annotations.\n"
            f"Expected: {len(annotations)}\n"
            f"Got: {len(finalized.annotations)}"
        )
        
        # Check each annotation
        for line_num, original_ann in annotations.items():
            finalized_ann = finalized.annotations.get(line_num)
            
            assert finalized_ann is not None, (
                f"Annotation for line {line_num} should exist in finalized version"
            )
            
            assert finalized_ann.text == original_ann.text, (
                f"Text for line {line_num} should match.\n"
                f"Expected: {original_ann.text}\n"
                f"Got: {finalized_ann.text}"
            )
            
            assert len(finalized_ann.entities) == len(original_ann.entities), (
                f"Entity count for line {line_num} should match.\n"
                f"Expected: {len(original_ann.entities)}\n"
                f"Got: {len(finalized_ann.entities)}"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        version_name=valid_version_name(),
        annotations=valid_annotation_set(min_count=1, max_count=3),
        new_annotation=valid_annotation()
    )
    def test_property_11_finalized_version_rejects_modifications(
        self,
        source: str,
        version_name: str,
        annotations: dict[int, Annotation],
        new_annotation: Annotation,
    ):
        """
        Feature: ner-backoffice-api, Property 11: Finalization creates immutable version
        
        For any finalized version, attempting to add, update, or remove annotations
        should raise InvalidStateTransition.
        
        Validates: Requirements 3.4
        """
        # Create and finalize
        draft = AnnotationVersion(
            source=source,
            version="draft",
            state=AnnotationState.DRAFT,
            annotations=annotations,
            created_at=datetime.now(),
        )
        finalized = draft.finalize(version_name)
        
        # Assert: Adding annotation raises InvalidStateTransition
        with pytest.raises(InvalidStateTransition):
            finalized.add_annotation(new_annotation)
        
        # Assert: Removing annotation raises InvalidStateTransition
        existing_line = next(iter(annotations.keys()))
        with pytest.raises(InvalidStateTransition):
            finalized.remove_annotation(existing_line)
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        version_name=valid_version_name(),
        annotations=valid_annotation_set(min_count=1, max_count=3)
    )
    def test_property_11_finalized_version_cannot_be_finalized_again(
        self,
        source: str,
        version_name: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 11: Finalization creates immutable version
        
        For any finalized version, attempting to finalize again should raise
        InvalidStateTransition (idempotency check).
        
        Validates: Requirements 3.4
        """
        # Create and finalize
        draft = AnnotationVersion(
            source=source,
            version="draft",
            state=AnnotationState.DRAFT,
            annotations=annotations,
            created_at=datetime.now(),
        )
        finalized = draft.finalize(version_name)
        
        # Assert: Finalizing again raises InvalidStateTransition
        with pytest.raises(InvalidStateTransition):
            finalized.finalize("v999")
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        version_name=valid_version_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_11_finalization_sets_correct_version_name(
        self,
        source: str,
        version_name: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 11: Finalization creates immutable version
        
        For any draft finalization with a specified version name, the finalized
        version should have that version name.
        
        Validates: Requirements 3.4
        """
        # Create draft
        draft = AnnotationVersion(
            source=source,
            version="draft",
            state=AnnotationState.DRAFT,
            annotations=annotations,
            created_at=datetime.now(),
        )
        
        # Finalize with specific version name
        finalized = draft.finalize(version_name)
        
        # Assert: Version name is set correctly
        assert finalized.version == version_name, (
            f"Finalized version should have specified version name.\n"
            f"Expected: {version_name}\n"
            f"Got: {finalized.version}"
        )
        
        # Assert: Source is preserved
        assert finalized.source == source, (
            f"Source should be preserved.\n"
            f"Expected: {source}\n"
            f"Got: {finalized.source}"
        )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        version_name=valid_version_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_11_finalization_creates_metadata_with_stats(
        self,
        source: str,
        version_name: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 11: Finalization creates immutable version
        
        For any draft finalization, the finalized version should have metadata
        with correct statistics (annotation count, entity count).
        
        Validates: Requirements 3.4
        """
        # Create draft
        draft = AnnotationVersion(
            source=source,
            version="draft",
            state=AnnotationState.DRAFT,
            annotations=annotations,
            created_at=datetime.now(),
        )
        
        expected_ann_count = len(annotations)
        expected_entity_count = sum(len(ann.entities) for ann in annotations.values())
        
        # Finalize
        finalized = draft.finalize(version_name)
        
        # Assert: Metadata exists
        assert finalized.metadata is not None, (
            "Finalized version should have metadata"
        )
        
        # Assert: Stats are correct
        assert finalized.metadata.stats is not None, (
            "Metadata should have stats"
        )
        
        assert finalized.metadata.stats["annotation_count"] == expected_ann_count, (
            f"Annotation count should match.\n"
            f"Expected: {expected_ann_count}\n"
            f"Got: {finalized.metadata.stats['annotation_count']}"
        )
        
        assert finalized.metadata.stats["entity_count"] == expected_entity_count, (
            f"Entity count should match.\n"
            f"Expected: {expected_entity_count}\n"
            f"Got: {finalized.metadata.stats['entity_count']}"
        )


class TestFinalizationRepositoryProperties:
    """
    Property-based tests for finalization at repository level.
    
    Feature: ner-backoffice-api, Property 11: Finalization creates immutable version
    Validates: Requirements 3.4
    
    Tests that the repository correctly:
    1. Creates the finalized version file
    2. Removes the draft file
    3. Updates the latest symlink
    """
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_11_repository_finalization_removes_draft(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 11: Finalization creates immutable version
        
        For any draft finalization through the repository, the draft file should
        be removed after finalization.
        
        Validates: Requirements 3.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            base_path = Path(tmpdir)
            fs = FileSystemAdapter(base_path)
            jsonl = JSONLStorage(base_path)
            repo = FileSystemAnnotationRepository(fs, jsonl)
            
            # Create project directory structure
            project_id = ProjectId.generate()
            project_dir = base_path / "projects" / str(project_id)
            annotations_dir = project_dir / "annotations"
            source_dir = annotations_dir / source
            fs.ensure_directory(source_dir)
            
            # Create draft
            draft = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations=annotations,
                created_at=datetime.now(),
            )
            
            # Save draft
            repo.save_draft(project_id, draft)
            
            # Verify draft exists
            draft_path = source_dir / "draft.jsonl"
            assert draft_path.exists(), "Draft file should exist before finalization"
            
            # Finalize
            finalized = repo.finalize_version(project_id, source)
            
            # Assert: Draft file is removed
            assert not draft_path.exists(), (
                "Draft file should be removed after finalization"
            )
            
            # Assert: Finalized version file exists
            version_path = source_dir / f"{finalized.version}.jsonl"
            assert version_path.exists(), (
                f"Finalized version file should exist: {version_path}"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_11_repository_finalization_creates_latest_symlink(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 11: Finalization creates immutable version
        
        For any draft finalization through the repository, the latest symlink
        should point to the newly finalized version.
        
        Validates: Requirements 3.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            base_path = Path(tmpdir)
            fs = FileSystemAdapter(base_path)
            jsonl = JSONLStorage(base_path)
            repo = FileSystemAnnotationRepository(fs, jsonl)
            
            # Create project directory structure
            project_id = ProjectId.generate()
            project_dir = base_path / "projects" / str(project_id)
            annotations_dir = project_dir / "annotations"
            source_dir = annotations_dir / source
            fs.ensure_directory(source_dir)
            
            # Create and save draft
            draft = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations=annotations,
                created_at=datetime.now(),
            )
            repo.save_draft(project_id, draft)
            
            # Finalize
            finalized = repo.finalize_version(project_id, source)
            
            # Assert: Latest symlink exists and points to finalized version
            latest_path = source_dir / "latest.jsonl"
            assert latest_path.exists() or latest_path.is_symlink(), (
                "Latest symlink should exist after finalization"
            )
            
            # Get latest version through repository
            latest_version = repo.get_latest_version(project_id, source)
            assert latest_version == finalized.version, (
                f"Latest version should be the finalized version.\n"
                f"Expected: {finalized.version}\n"
                f"Got: {latest_version}"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_11_repository_finalized_version_is_readable(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 11: Finalization creates immutable version
        
        For any draft finalization through the repository, the finalized version
        should be readable and contain all original annotations.
        
        Validates: Requirements 3.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            base_path = Path(tmpdir)
            fs = FileSystemAdapter(base_path)
            jsonl = JSONLStorage(base_path)
            repo = FileSystemAnnotationRepository(fs, jsonl)
            
            # Create project directory structure
            project_id = ProjectId.generate()
            project_dir = base_path / "projects" / str(project_id)
            annotations_dir = project_dir / "annotations"
            source_dir = annotations_dir / source
            fs.ensure_directory(source_dir)
            
            # Create and save draft
            draft = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations=annotations,
                created_at=datetime.now(),
            )
            repo.save_draft(project_id, draft)
            
            # Finalize
            finalized = repo.finalize_version(project_id, source)
            
            # Read back the finalized version
            read_version = repo.find_version(project_id, source, finalized.version)
            
            # Assert: Version is readable
            assert read_version is not None, (
                "Finalized version should be readable from repository"
            )
            
            # Assert: State is FINALIZED
            assert read_version.state == AnnotationState.FINALIZED, (
                f"Read version should have FINALIZED state.\n"
                f"Got: {read_version.state}"
            )
            
            # Assert: All annotations are preserved
            assert len(read_version.annotations) == len(annotations), (
                f"Read version should have same number of annotations.\n"
                f"Expected: {len(annotations)}\n"
                f"Got: {len(read_version.annotations)}"
            )
            
            # Check each annotation
            for line_num, original_ann in annotations.items():
                read_ann = read_version.annotations.get(line_num)
                
                assert read_ann is not None, (
                    f"Annotation for line {line_num} should exist"
                )
                
                assert read_ann.text == original_ann.text, (
                    f"Text for line {line_num} should match"
                )

