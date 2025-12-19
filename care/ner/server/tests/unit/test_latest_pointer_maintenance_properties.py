"""
Property-based tests for latest pointer maintenance.

Feature: ner-backoffice-api, Property 19: Latest pointer maintenance
Validates: Requirements 5.2

This tests that when a new version is created:
1. The "latest" symlink is updated to point to the newest version
2. The symlink resolves correctly to the version file
3. Multiple finalizations update the pointer correctly
4. The latest version can be retrieved through the repository

Key behaviors tested:
1. Finalization creates/updates the latest symlink
2. Latest symlink points to the most recently finalized version
3. Sequential finalizations update the pointer each time
4. get_latest_version returns the correct version name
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


# ============================================================
# Property Tests
# ============================================================

class TestLatestPointerMaintenanceProperties:
    """
    Property-based tests for latest pointer maintenance.
    
    Feature: ner-backoffice-api, Property 19: Latest pointer maintenance
    Validates: Requirements 5.2
    """
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_19_finalization_creates_latest_symlink(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 19: Latest pointer maintenance
        
        For any draft finalization, the latest symlink should be created
        pointing to the newly finalized version.
        
        Validates: Requirements 5.2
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
            
            # Assert: Latest symlink exists
            latest_path = source_dir / "latest.jsonl"
            assert latest_path.exists() or latest_path.is_symlink(), (
                "Latest symlink should exist after finalization"
            )
            
            # Assert: Symlink is actually a symlink
            assert latest_path.is_symlink(), (
                "latest.jsonl should be a symlink, not a regular file"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_19_latest_symlink_points_to_finalized_version(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 19: Latest pointer maintenance
        
        For any draft finalization, the latest symlink should point to
        the correct version file.
        
        Validates: Requirements 5.2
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
            
            # Assert: Symlink target matches finalized version
            latest_path = source_dir / "latest.jsonl"
            resolved = fs.resolve_symlink(latest_path)
            
            assert resolved is not None, (
                "Latest symlink should resolve to a target"
            )
            
            expected_target = source_dir / f"{finalized.version}.jsonl"
            assert resolved == expected_target, (
                f"Latest symlink should point to finalized version.\n"
                f"Expected: {expected_target}\n"
                f"Got: {resolved}"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_19_get_latest_version_returns_correct_version(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 19: Latest pointer maintenance
        
        For any draft finalization, get_latest_version should return
        the version name of the newly finalized version.
        
        Validates: Requirements 5.2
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
            
            # Assert: get_latest_version returns correct version
            latest_version = repo.get_latest_version(project_id, source)
            
            assert latest_version == finalized.version, (
                f"get_latest_version should return finalized version.\n"
                f"Expected: {finalized.version}\n"
                f"Got: {latest_version}"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations1=valid_annotation_set(min_count=1, max_count=3),
        annotations2=valid_annotation_set(min_count=1, max_count=3)
    )
    def test_property_19_sequential_finalizations_update_latest(
        self,
        source: str,
        annotations1: dict[int, Annotation],
        annotations2: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 19: Latest pointer maintenance
        
        For any sequence of finalizations, the latest symlink should always
        point to the most recently finalized version.
        
        Validates: Requirements 5.2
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
            
            # First finalization
            draft1 = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations=annotations1,
                created_at=datetime.now(),
            )
            repo.save_draft(project_id, draft1)
            finalized1 = repo.finalize_version(project_id, source)
            
            # Verify first latest
            latest_after_first = repo.get_latest_version(project_id, source)
            assert latest_after_first == finalized1.version, (
                f"After first finalization, latest should be {finalized1.version}"
            )
            
            # Second finalization
            draft2 = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations=annotations2,
                created_at=datetime.now(),
            )
            repo.save_draft(project_id, draft2)
            finalized2 = repo.finalize_version(project_id, source)
            
            # Assert: Latest now points to second version
            latest_after_second = repo.get_latest_version(project_id, source)
            assert latest_after_second == finalized2.version, (
                f"After second finalization, latest should be {finalized2.version}.\n"
                f"Got: {latest_after_second}"
            )
            
            # Assert: Second version is greater than first
            # (v1 < v2, etc.)
            assert finalized2.version > finalized1.version, (
                f"Second version should be greater than first.\n"
                f"First: {finalized1.version}\n"
                f"Second: {finalized2.version}"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_19_latest_version_readable_through_find_version(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 19: Latest pointer maintenance
        
        For any finalized version, accessing it via "latest" through
        find_version should return the correct version data.
        
        Validates: Requirements 5.2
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
            
            # Read via "latest"
            latest_version = repo.find_version(project_id, source, "latest")
            
            # Assert: Version is readable
            assert latest_version is not None, (
                "Should be able to read version via 'latest'"
            )
            
            # Assert: Version matches finalized
            assert latest_version.version == finalized.version, (
                f"Version read via 'latest' should match finalized version.\n"
                f"Expected: {finalized.version}\n"
                f"Got: {latest_version.version}"
            )
            
            # Assert: Annotations are preserved
            assert len(latest_version.annotations) == len(annotations), (
                f"Annotations should be preserved.\n"
                f"Expected: {len(annotations)}\n"
                f"Got: {len(latest_version.annotations)}"
            )
