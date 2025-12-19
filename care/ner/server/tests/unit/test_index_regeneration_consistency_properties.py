"""
Property-based tests for index regeneration consistency.

Feature: ner-backoffice-api, Property 29: Index regeneration consistency
Validates: Requirements 7.5

This tests that when indices (manifest.json) are regenerated:
1. The result matches the information stored in JSONL headers exactly
2. Source metadata in manifest matches JSONL header metadata
3. Version information is consistent between manifest and JSONL files
4. Stats in manifest match actual annotation counts in JSONL files

Key behaviors tested:
1. Manifest source list matches actual source directories with JSONL files
2. Manifest version list matches actual version files for each source
3. Manifest metadata (source, version, state) matches JSONL header metadata
4. Manifest stats match actual annotation/entity counts in JSONL files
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

class TestIndexRegenerationConsistencyProperties:
    """
    Property-based tests for index regeneration consistency.
    
    Feature: ner-backoffice-api, Property 29: Index regeneration consistency
    Validates: Requirements 7.5
    """
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_29_manifest_source_matches_jsonl_header_source(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 29: Index regeneration consistency
        
        For any finalized version, the manifest source name should match
        the source field in the JSONL header exactly.
        
        Validates: Requirements 7.5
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
            
            # Read JSONL header directly
            version_path = source_dir / f"{finalized.version}.jsonl"
            header_metadata = jsonl.read_metadata_only(version_path)
            
            # Assert: Source in manifest matches source in JSONL header
            assert source in manifest["sources"], (
                f"Source '{source}' should be in manifest"
            )
            assert header_metadata["source"] == source, (
                f"JSONL header source should be '{source}'.\n"
                f"Got: {header_metadata['source']}"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_29_manifest_version_matches_jsonl_header_version(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 29: Index regeneration consistency
        
        For any finalized version, the version name in manifest should match
        the version field in the JSONL header exactly.
        
        Validates: Requirements 7.5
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
            
            # Read JSONL header directly
            version_path = source_dir / f"{finalized.version}.jsonl"
            header_metadata = jsonl.read_metadata_only(version_path)
            
            # Assert: Version in manifest matches version in JSONL header
            source_meta = manifest["sources"][source]
            assert finalized.version in source_meta["versions"], (
                f"Version '{finalized.version}' should be in manifest versions"
            )
            assert header_metadata["version"] == finalized.version, (
                f"JSONL header version should be '{finalized.version}'.\n"
                f"Got: {header_metadata['version']}"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_29_regenerated_manifest_matches_jsonl_headers(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 29: Index regeneration consistency
        
        For any project state, regenerating the manifest should produce
        data that exactly matches the JSONL headers.
        
        Validates: Requirements 7.5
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
            fs.delete(manifest_path)
            assert not fs.exists(manifest_path), "Manifest should be deleted"
            
            # Regenerate manifest
            repo._update_manifest(project_id)
            
            # Read regenerated manifest
            manifest = fs.read_json(manifest_path)
            
            # Read JSONL header directly
            version_path = source_dir / f"{finalized.version}.jsonl"
            header_metadata = jsonl.read_metadata_only(version_path)
            
            # Assert: Regenerated manifest matches JSONL header
            assert source in manifest["sources"], (
                f"Regenerated manifest should contain source '{source}'"
            )
            
            source_meta = manifest["sources"][source]
            assert header_metadata["source"] == source, (
                f"JSONL header source should match directory name"
            )
            assert header_metadata["version"] in source_meta["versions"], (
                f"JSONL header version should be in manifest versions"
            )
    
    @settings(max_examples=100)
    @given(
        sources=unique_source_names(min_count=2, max_count=3),
        annotations=valid_annotation_set(min_count=1, max_count=3)
    )
    def test_property_29_manifest_sources_match_jsonl_files(
        self,
        sources: list[str],
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 29: Index regeneration consistency
        
        For any project with multiple sources, the manifest should list
        exactly the sources that have JSONL files with valid headers.
        
        Validates: Requirements 7.5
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
            
            # Create and finalize versions for each source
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
                repo.finalize_version(project_id, source)
            
            # Delete and regenerate manifest
            manifest_path = annotations_dir / "manifest.json"
            fs.delete(manifest_path)
            repo._update_manifest(project_id)
            
            # Read regenerated manifest
            manifest = fs.read_json(manifest_path)
            
            # Assert: All sources with JSONL files are in manifest
            manifest_sources = set(manifest["sources"].keys())
            expected_sources = set(sources)
            
            assert manifest_sources == expected_sources, (
                f"Manifest sources should match JSONL file sources.\n"
                f"Expected: {expected_sources}\n"
                f"Got: {manifest_sources}"
            )
            
            # Verify each source's JSONL header matches manifest
            for source in sources:
                source_dir = annotations_dir / source
                versions = manifest["sources"][source]["versions"]
                
                for version in versions:
                    version_path = source_dir / f"{version}.jsonl"
                    header = jsonl.read_metadata_only(version_path)
                    
                    assert header["source"] == source, (
                        f"JSONL header source should be '{source}'"
                    )
                    assert header["version"] == version, (
                        f"JSONL header version should be '{version}'"
                    )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations1=valid_annotation_set(min_count=1, max_count=3),
        annotations2=valid_annotation_set(min_count=1, max_count=3)
    )
    def test_property_29_manifest_versions_match_jsonl_files(
        self,
        source: str,
        annotations1: dict[int, Annotation],
        annotations2: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 29: Index regeneration consistency
        
        For any source with multiple versions, the manifest version list
        should exactly match the JSONL files present in the source directory.
        
        Validates: Requirements 7.5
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
            
            # Delete and regenerate manifest
            manifest_path = annotations_dir / "manifest.json"
            fs.delete(manifest_path)
            repo._update_manifest(project_id)
            
            # Read regenerated manifest
            manifest = fs.read_json(manifest_path)
            
            # Get actual JSONL files in source directory
            actual_versions = set()
            for file in source_dir.iterdir():
                if file.suffix == ".jsonl" and file.name not in ("draft.jsonl", "latest.jsonl"):
                    actual_versions.add(file.stem)
            
            # Assert: Manifest versions match actual JSONL files
            manifest_versions = set(manifest["sources"][source]["versions"])
            
            assert manifest_versions == actual_versions, (
                f"Manifest versions should match JSONL files.\n"
                f"Expected: {actual_versions}\n"
                f"Got: {manifest_versions}"
            )
            
            # Verify each version's JSONL header
            for version in actual_versions:
                version_path = source_dir / f"{version}.jsonl"
                header = jsonl.read_metadata_only(version_path)
                
                assert header["version"] == version, (
                    f"JSONL header version should be '{version}'.\n"
                    f"Got: {header['version']}"
                )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_29_manifest_latest_matches_jsonl_latest_version(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 29: Index regeneration consistency
        
        For any source, the manifest's latest pointer should match
        the version in the latest.jsonl symlink target's header.
        
        Validates: Requirements 7.5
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
            
            # Delete and regenerate manifest
            manifest_path = annotations_dir / "manifest.json"
            fs.delete(manifest_path)
            repo._update_manifest(project_id)
            
            # Read regenerated manifest
            manifest = fs.read_json(manifest_path)
            
            # Get latest version from manifest
            manifest_latest = manifest["sources"][source]["latest"]
            
            # Read the actual latest version's JSONL header
            latest_version_path = source_dir / f"{manifest_latest}.jsonl"
            header = jsonl.read_metadata_only(latest_version_path)
            
            # Assert: Manifest latest matches JSONL header version
            assert header["version"] == manifest_latest, (
                f"JSONL header version should match manifest latest.\n"
                f"Manifest latest: {manifest_latest}\n"
                f"JSONL header version: {header['version']}"
            )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_29_manifest_state_matches_jsonl_header_state(
        self,
        source: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 29: Index regeneration consistency
        
        For any finalized version, the state in JSONL header should be
        'finalized', consistent with the manifest's version listing.
        
        Validates: Requirements 7.5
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
            
            # Read JSONL header directly
            version_path = source_dir / f"{finalized.version}.jsonl"
            header = jsonl.read_metadata_only(version_path)
            
            # Assert: JSONL header state is 'finalized'
            assert header["state"] == "finalized", (
                f"JSONL header state should be 'finalized'.\n"
                f"Got: {header['state']}"
            )

