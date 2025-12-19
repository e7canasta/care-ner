"""
Property-based tests for symlink resolution consistency.

Feature: ner-backoffice-api, Property 17: Symlink resolution consistency
Validates: Requirements 4.5, 5.4

This tests that when accessing versions via symlinks:
1. The "latest" symlink resolves to the most recent version
2. The resolved content matches the actual version content
3. Symlink resolution works correctly after multiple finalizations
4. Reading via symlink returns identical data to reading the version directly

Key behaviors tested:
1. Symlink resolves to correct target file
2. Content accessed via symlink matches direct access
3. Latest always points to most recent finalized version
4. Symlink updates correctly on new finalizations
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

class TestSymlinkResolutionProperties:
    """
    Property-based tests for symlink resolution consistency.
    
    Feature: ner-backoffice-api, Property 17: Symlink resolution consistency
    Validates: Requirements 4.5, 5.4
    """
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_17_symlink_resolves_to_correct_target(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 17: Symlink resolution consistency
        
        For any finalized version, the latest symlink should resolve to
        the correct target file path.
        
        Validates: Requirements 4.5, 5.4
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
            
            # Create and finalize a version
            draft = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations=annotations,
                created_at=datetime.now(),
            )
            repo.save_draft(project_id, draft)
            finalized = repo.finalize_version(project_id, source)
            
            # Check symlink resolution
            latest_path = source_dir / "latest.jsonl"
            resolved = fs.resolve_symlink(latest_path)
            
            # Assert: Symlink resolves to correct target
            assert resolved is not None, (
                "Latest symlink should resolve to a target"
            )
            
            expected_target = source_dir / f"{finalized.version}.jsonl"
            assert resolved == expected_target, (
                f"Symlink should resolve to finalized version file.\n"
                f"Expected: {expected_target}\n"
                f"Got: {resolved}"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_17_content_via_symlink_matches_direct_access(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 17: Symlink resolution consistency
        
        For any finalized version, reading content via the latest symlink
        should return identical data to reading the version file directly.
        
        Validates: Requirements 4.5, 5.4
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
            
            # Create and finalize a version
            draft = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations=annotations,
                created_at=datetime.now(),
            )
            repo.save_draft(project_id, draft)
            finalized = repo.finalize_version(project_id, source)
            
            # Read via "latest" (symlink)
            version_via_latest = repo.find_version(project_id, source, "latest")
            
            # Read directly by version name
            version_direct = repo.find_version(project_id, source, finalized.version)
            
            # Assert: Both reads return valid data
            assert version_via_latest is not None, (
                "Should be able to read via 'latest'"
            )
            assert version_direct is not None, (
                "Should be able to read directly by version name"
            )
            
            # Assert: Version names match
            assert version_via_latest.version == version_direct.version, (
                f"Version names should match.\n"
                f"Via latest: {version_via_latest.version}\n"
                f"Direct: {version_direct.version}"
            )
            
            # Assert: Annotation counts match
            assert len(version_via_latest.annotations) == len(version_direct.annotations), (
                f"Annotation counts should match.\n"
                f"Via latest: {len(version_via_latest.annotations)}\n"
                f"Direct: {len(version_direct.annotations)}"
            )
            
            # Assert: All annotations match
            for line_num, ann_via_latest in version_via_latest.annotations.items():
                ann_direct = version_direct.annotations.get(line_num)
                
                assert ann_direct is not None, (
                    f"Annotation for line {line_num} should exist in both"
                )
                
                assert ann_via_latest.text == ann_direct.text, (
                    f"Text for line {line_num} should match"
                )
                
                assert len(ann_via_latest.entities) == len(ann_direct.entities), (
                    f"Entity count for line {line_num} should match"
                )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations1=valid_annotation_set(min_count=1, max_count=3),
        annotations2=valid_annotation_set(min_count=1, max_count=3)
    )
    def test_property_17_symlink_updates_on_new_finalization(
        self,
        source: str,
        annotations1: dict[int, Annotation],
        annotations2: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 17: Symlink resolution consistency
        
        For any sequence of finalizations, the latest symlink should always
        resolve to the most recently finalized version.
        
        Validates: Requirements 4.5, 5.4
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
            
            # Verify symlink points to first version
            latest_path = source_dir / "latest.jsonl"
            resolved1 = fs.resolve_symlink(latest_path)
            expected1 = source_dir / f"{finalized1.version}.jsonl"
            assert resolved1 == expected1, (
                f"After first finalization, symlink should point to {finalized1.version}"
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
            
            # Verify symlink now points to second version
            resolved2 = fs.resolve_symlink(latest_path)
            expected2 = source_dir / f"{finalized2.version}.jsonl"
            assert resolved2 == expected2, (
                f"After second finalization, symlink should point to {finalized2.version}.\n"
                f"Got: {resolved2}"
            )
            
            # Verify reading via latest returns second version's data
            version_via_latest = repo.find_version(project_id, source, "latest")
            assert version_via_latest.version == finalized2.version, (
                f"Reading via 'latest' should return second version.\n"
                f"Expected: {finalized2.version}\n"
                f"Got: {version_via_latest.version}"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_17_symlink_is_relative(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 17: Symlink resolution consistency
        
        For any finalized version, the symlink should use a relative target
        for portability (not absolute path).
        
        Validates: Requirements 4.5, 5.4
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
            
            # Create and finalize a version
            draft = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations=annotations,
                created_at=datetime.now(),
            )
            repo.save_draft(project_id, draft)
            finalized = repo.finalize_version(project_id, source)
            
            # Check symlink target is relative
            latest_path = source_dir / "latest.jsonl"
            
            # Read the raw symlink target (not resolved)
            import os
            raw_target = os.readlink(latest_path)
            
            # Assert: Target is relative (not absolute)
            assert not Path(raw_target).is_absolute(), (
                f"Symlink target should be relative for portability.\n"
                f"Got: {raw_target}"
            )
            
            # Assert: Target matches expected filename
            expected_filename = f"{finalized.version}.jsonl"
            assert raw_target == expected_filename, (
                f"Symlink target should be just the filename.\n"
                f"Expected: {expected_filename}\n"
                f"Got: {raw_target}"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_17_get_latest_version_uses_symlink(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 17: Symlink resolution consistency
        
        For any finalized version, get_latest_version should return the
        version name by resolving the symlink.
        
        Validates: Requirements 4.5, 5.4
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
            
            # Create and finalize a version
            draft = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations=annotations,
                created_at=datetime.now(),
            )
            repo.save_draft(project_id, draft)
            finalized = repo.finalize_version(project_id, source)
            
            # Get latest version via repository method
            latest_version = repo.get_latest_version(project_id, source)
            
            # Assert: Returns correct version name
            assert latest_version == finalized.version, (
                f"get_latest_version should return finalized version.\n"
                f"Expected: {finalized.version}\n"
                f"Got: {latest_version}"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_17_symlink_survives_manifest_deletion(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 17: Symlink resolution consistency
        
        For any finalized version, the symlink should continue to work
        even if the manifest is deleted (symlink is independent).
        
        Validates: Requirements 4.5, 5.4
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
            
            # Create and finalize a version
            draft = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations=annotations,
                created_at=datetime.now(),
            )
            repo.save_draft(project_id, draft)
            finalized = repo.finalize_version(project_id, source)
            
            # Delete manifest
            manifest_path = annotations_dir / "manifest.json"
            if fs.exists(manifest_path):
                fs.delete(manifest_path)
            
            # Symlink should still work
            latest_path = source_dir / "latest.jsonl"
            resolved = fs.resolve_symlink(latest_path)
            
            assert resolved is not None, (
                "Symlink should still resolve after manifest deletion"
            )
            
            # Reading via latest should still work
            version_via_latest = repo.find_version(project_id, source, "latest")
            
            assert version_via_latest is not None, (
                "Should still be able to read via 'latest' after manifest deletion"
            )
            
            assert version_via_latest.version == finalized.version, (
                f"Version should match after manifest deletion.\n"
                f"Expected: {finalized.version}\n"
                f"Got: {version_via_latest.version}"
            )
