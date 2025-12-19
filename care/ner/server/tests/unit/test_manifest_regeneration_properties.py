"""
Property-based tests for manifest regeneration from headers.

Feature: ner-backoffice-api, Property 20: Manifest regeneration from headers
Validates: Requirements 5.3

This tests that when the manifest is queried:
1. The metadata is regenerated from JSONL headers as the source of truth
2. The manifest accurately reflects all sources and versions
3. The manifest includes correct latest pointers and draft status
4. Deleting the manifest and regenerating produces equivalent data

Key behaviors tested:
1. Manifest contains all sources from filesystem
2. Manifest contains all versions for each source
3. Manifest correctly identifies latest version for each source
4. Manifest correctly identifies draft status for each source
5. Manifest can be regenerated from JSONL headers alone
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
        max_size=15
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
def valid_annotation_set(draw, min_count: int = 1, max_count: int = 5):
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
def unique_source_names(draw, min_count: int = 1, max_count: int = 3):
    """Generate a list of unique source names."""
    count = draw(st.integers(min_value=min_count, max_value=max_count))
    sources = draw(st.lists(
        valid_source_name(),
        min_size=count,
        max_size=count,
        unique=True
    ))
    return sources


# ============================================================
# Property Tests
# ============================================================

class TestManifestRegenerationProperties:
    """
    Property-based tests for manifest regeneration from headers.
    
    Feature: ner-backoffice-api, Property 20: Manifest regeneration from headers
    Validates: Requirements 5.3
    """
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=3)
    )
    def test_property_20_manifest_contains_finalized_source(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 20: Manifest regeneration from headers
        
        For any finalized version, the manifest should contain the source
        with correct version information.
        
        Validates: Requirements 5.3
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
            
            # Read manifest
            manifest_path = annotations_dir / "manifest.json"
            assert fs.exists(manifest_path), "Manifest should exist after finalization"
            
            manifest = fs.read_json(manifest_path)
            
            # Assert: Source is in manifest
            assert "sources" in manifest, "Manifest should have 'sources' key"
            assert source in manifest["sources"], (
                f"Source '{source}' should be in manifest"
            )
            
            # Assert: Version is listed
            source_meta = manifest["sources"][source]
            assert "versions" in source_meta, "Source metadata should have 'versions'"
            assert finalized.version in source_meta["versions"], (
                f"Version '{finalized.version}' should be in source versions"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=3)
    )
    def test_property_20_manifest_reflects_latest_pointer(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 20: Manifest regeneration from headers
        
        For any finalized version, the manifest should correctly reflect
        the latest pointer for that source.
        
        Validates: Requirements 5.3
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
            
            # Read manifest
            manifest_path = annotations_dir / "manifest.json"
            manifest = fs.read_json(manifest_path)
            
            # Assert: Latest pointer is correct
            source_meta = manifest["sources"][source]
            assert "latest" in source_meta, "Source metadata should have 'latest'"
            assert source_meta["latest"] == finalized.version, (
                f"Latest should be '{finalized.version}'.\n"
                f"Got: {source_meta['latest']}"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=3)
    )
    def test_property_20_manifest_reflects_draft_status(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 20: Manifest regeneration from headers
        
        For any source with a draft, the manifest should correctly reflect
        the has_draft status.
        
        Validates: Requirements 5.3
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
            
            # Create draft (don't finalize)
            draft = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations=annotations,
                created_at=datetime.now(),
            )
            repo.save_draft(project_id, draft)
            
            # Manually trigger manifest update by finalizing and checking
            # First, let's finalize to create manifest
            finalized = repo.finalize_version(project_id, source)
            
            # Now create a new draft
            draft2 = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations=annotations,
                created_at=datetime.now(),
            )
            repo.save_draft(project_id, draft2)
            
            # Manually update manifest (simulating what happens on operations)
            repo._update_manifest(project_id)
            
            # Read manifest
            manifest_path = annotations_dir / "manifest.json"
            manifest = fs.read_json(manifest_path)
            
            # Assert: has_draft is True
            source_meta = manifest["sources"][source]
            assert "has_draft" in source_meta, "Source metadata should have 'has_draft'"
            assert source_meta["has_draft"] is True, (
                "has_draft should be True when draft exists"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations1=valid_annotation_set(min_count=1, max_count=3),
        annotations2=valid_annotation_set(min_count=1, max_count=3)
    )
    def test_property_20_manifest_lists_all_versions(
        self,
        source: str,
        annotations1: dict[int, Annotation],
        annotations2: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 20: Manifest regeneration from headers
        
        For any source with multiple versions, the manifest should list
        all finalized versions.
        
        Validates: Requirements 5.3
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
            
            # Create and finalize first version
            draft1 = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations=annotations1,
                created_at=datetime.now(),
            )
            repo.save_draft(project_id, draft1)
            finalized1 = repo.finalize_version(project_id, source)
            
            # Create and finalize second version
            draft2 = AnnotationVersion(
                source=source,
                version="draft",
                state=AnnotationState.DRAFT,
                annotations=annotations2,
                created_at=datetime.now(),
            )
            repo.save_draft(project_id, draft2)
            finalized2 = repo.finalize_version(project_id, source)
            
            # Read manifest
            manifest_path = annotations_dir / "manifest.json"
            manifest = fs.read_json(manifest_path)
            
            # Assert: Both versions are listed
            source_meta = manifest["sources"][source]
            versions = source_meta["versions"]
            
            assert finalized1.version in versions, (
                f"First version '{finalized1.version}' should be in manifest"
            )
            assert finalized2.version in versions, (
                f"Second version '{finalized2.version}' should be in manifest"
            )
            assert len(versions) == 2, (
                f"Should have exactly 2 versions.\n"
                f"Got: {versions}"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=3)
    )
    def test_property_20_manifest_regeneration_from_filesystem(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 20: Manifest regeneration from headers
        
        For any project state, deleting the manifest and regenerating it
        should produce equivalent data based on JSONL headers.
        
        Validates: Requirements 5.3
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
            
            # Read original manifest
            manifest_path = annotations_dir / "manifest.json"
            original_manifest = fs.read_json(manifest_path)
            
            # Delete manifest
            fs.delete(manifest_path)
            assert not fs.exists(manifest_path), "Manifest should be deleted"
            
            # Regenerate manifest
            repo._update_manifest(project_id)
            
            # Read regenerated manifest
            regenerated_manifest = fs.read_json(manifest_path)
            
            # Assert: Key data matches (ignoring updated_at timestamp)
            assert "sources" in regenerated_manifest
            assert source in regenerated_manifest["sources"]
            
            orig_source = original_manifest["sources"][source]
            regen_source = regenerated_manifest["sources"][source]
            
            assert orig_source["versions"] == regen_source["versions"], (
                f"Versions should match after regeneration.\n"
                f"Original: {orig_source['versions']}\n"
                f"Regenerated: {regen_source['versions']}"
            )
            
            assert orig_source["latest"] == regen_source["latest"], (
                f"Latest should match after regeneration.\n"
                f"Original: {orig_source['latest']}\n"
                f"Regenerated: {regen_source['latest']}"
            )
            
            assert orig_source["has_draft"] == regen_source["has_draft"], (
                f"has_draft should match after regeneration.\n"
                f"Original: {orig_source['has_draft']}\n"
                f"Regenerated: {regen_source['has_draft']}"
            )
    
    @settings(max_examples=100)
    @given(
        sources=unique_source_names(min_count=2, max_count=3),
        annotations=valid_annotation_set(min_count=1, max_count=3)
    )
    def test_property_20_manifest_contains_all_sources(
        self,
        sources: list[str],
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 20: Manifest regeneration from headers
        
        For any project with multiple sources, the manifest should contain
        all sources with their respective metadata.
        
        Validates: Requirements 5.3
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
            fs.ensure_directory(annotations_dir)
            
            finalized_versions = {}
            
            # Create and finalize a version for each source
            for source in sources:
                source_dir = annotations_dir / source
                fs.ensure_directory(source_dir)
                
                draft = AnnotationVersion(
                    source=source,
                    version="draft",
                    state=AnnotationState.DRAFT,
                    annotations=annotations,
                    created_at=datetime.now(),
                )
                repo.save_draft(project_id, draft)
                finalized = repo.finalize_version(project_id, source)
                finalized_versions[source] = finalized
            
            # Read manifest
            manifest_path = annotations_dir / "manifest.json"
            manifest = fs.read_json(manifest_path)
            
            # Assert: All sources are in manifest
            for source in sources:
                assert source in manifest["sources"], (
                    f"Source '{source}' should be in manifest"
                )
                
                source_meta = manifest["sources"][source]
                expected_version = finalized_versions[source].version
                
                assert expected_version in source_meta["versions"], (
                    f"Version '{expected_version}' should be in source '{source}'"
                )
                assert source_meta["latest"] == expected_version, (
                    f"Latest for '{source}' should be '{expected_version}'"
                )
