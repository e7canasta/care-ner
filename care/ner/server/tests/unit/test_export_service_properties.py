"""
Property-based tests for ExportService domain service.

Tests for sparse export, version-specific filtering, and metadata inclusion.

Feature: ner-backoffice-api
Properties: 22, 23, 24
Validates: Requirements 6.2, 6.3, 6.4
"""

import pytest
from hypothesis import given, strategies as st, settings, assume
from datetime import datetime

from care.ner.server.domain.value_objects import (
    SpacyFormat,
    SpacyExample,
    AnnotationState,
    VersionMetadata,
    ProjectId,
    ProjectState,
    EntityClass,
    EntityState,
)
from care.ner.server.domain.aggregates.annotation_version import (
    AnnotationVersion,
    Annotation,
)
from care.ner.server.domain.aggregates.project import Project
from care.ner.server.domain.services.export_service import ExportService


# ============================================================
# Hypothesis Strategies
# ============================================================

@st.composite
def valid_entity_label(draw):
    """Generate a valid entity label (uppercase alphanumeric)."""
    return draw(st.text(
        alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_',
        min_size=2,
        max_size=10
    ).filter(lambda x: x[0].isalpha() if x else False))


@st.composite
def valid_text_with_entities(draw):
    """
    Generate valid text with non-overlapping entity annotations.
    
    Returns (text, entities) where entities is a list of (start, end, label) tuples.
    """
    # Generate text with reasonable length
    text = draw(st.text(
        alphabet=st.characters(whitelist_categories=('L', 'N', 'P', 'Z')),
        min_size=5,
        max_size=200
    ).filter(lambda x: x.strip()))
    
    text_len = len(text)
    if text_len < 2:
        return text, []
    
    # Generate non-overlapping entities
    num_entities = draw(st.integers(min_value=0, max_value=min(5, text_len // 3)))
    entities = []
    used_ranges = []
    
    for _ in range(num_entities):
        # Try to find a non-overlapping range
        attempts = 0
        while attempts < 10:
            start = draw(st.integers(min_value=0, max_value=text_len - 2))
            max_end = min(text_len, start + 20)  # Limit entity length
            end = draw(st.integers(min_value=start + 1, max_value=max_end))
            
            # Check for overlap with existing entities
            overlaps = any(
                not (end <= existing_start or start >= existing_end)
                for existing_start, existing_end in used_ranges
            )
            
            if not overlaps:
                label = draw(valid_entity_label())
                entities.append((start, end, label))
                used_ranges.append((start, end))
                break
            attempts += 1
    
    return text, entities


@st.composite
def valid_source_name(draw):
    """Generate a valid source name (identifier-like)."""
    first_char = draw(st.sampled_from('abcdefghijklmnopqrstuvwxyz'))
    rest = draw(st.text(
        alphabet='abcdefghijklmnopqrstuvwxyz0123456789_',
        min_size=0,
        max_size=20
    ))
    return first_char + rest


@st.composite
def valid_version_name(draw):
    """Generate a valid version name."""
    return draw(st.sampled_from(["draft", "v1", "v2", "v3", "run1", "run2"]))


@st.composite
def sparse_annotation_version(draw):
    """
    Generate an AnnotationVersion with sparse annotations (non-consecutive lines).
    
    This simulates real-world scenarios where only some sentences are annotated.
    """
    source = draw(valid_source_name())
    version = draw(valid_version_name())
    state = AnnotationState.DRAFT if version == "draft" else AnnotationState.FINALIZED
    
    # Generate sparse line numbers (not consecutive)
    total_lines = draw(st.integers(min_value=10, max_value=100))
    num_annotations = draw(st.integers(min_value=1, max_value=min(20, total_lines // 2)))
    
    # Select random non-consecutive lines
    all_lines = list(range(1, total_lines + 1))
    selected_lines = sorted(draw(st.lists(
        st.sampled_from(all_lines),
        min_size=num_annotations,
        max_size=num_annotations,
        unique=True
    )))
    
    # Create annotations for selected lines
    annotations = {}
    for line in selected_lines:
        text, entities = draw(valid_text_with_entities())
        from care.ner.server.domain.value_objects import EntityTuple
        entity_tuples = [EntityTuple(start=e[0], end=e[1], label=e[2]) for e in entities]
        annotations[line] = Annotation(line=line, text=text, entities=entity_tuples)
    
    metadata = VersionMetadata(
        source=source,
        version=version,
        created_at=datetime.now(),
        state=state
    )
    
    annotation_version = AnnotationVersion(
        source=source,
        version=version,
        state=state,
        metadata=metadata
    )
    annotation_version.annotations = annotations
    
    return annotation_version, selected_lines



@st.composite
def valid_entity_class(draw):
    """Generate a valid EntityClass."""
    code = draw(st.text(
        alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ',
        min_size=2,
        max_size=5
    ).filter(lambda x: x[0].isalpha() if x else False))
    
    # Ensure code starts with letter and is uppercase
    if not code or not code[0].isalpha():
        code = "PER"
    
    label = draw(st.text(min_size=1, max_size=30).filter(lambda x: x.strip()))
    
    # Generate valid hex color
    hex_chars = '0123456789ABCDEF'
    color = '#' + ''.join(draw(st.sampled_from(hex_chars)) for _ in range(6))
    
    return EntityClass(
        code=code,
        label=label,
        color=color,
        state=EntityState.ACTIVE
    )


@st.composite
def valid_project_with_entity_classes(draw):
    """Generate a valid Project with entity classes."""
    project_id = ProjectId.generate()
    name = draw(st.text(min_size=1, max_size=50).filter(lambda x: x.strip()))
    
    # Generate unique entity classes
    num_classes = draw(st.integers(min_value=1, max_value=5))
    codes_used = set()
    entity_classes = []
    
    for _ in range(num_classes):
        # Generate unique code
        attempts = 0
        while attempts < 20:
            code = draw(st.text(
                alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ',
                min_size=2,
                max_size=5
            ).filter(lambda x: len(x) >= 2 and x[0].isalpha()))
            
            if code and code not in codes_used:
                codes_used.add(code)
                break
            attempts += 1
        else:
            # Fallback to guaranteed unique code
            code = f"E{len(codes_used):02d}"
            codes_used.add(code)
        
        label = draw(st.text(min_size=1, max_size=30).filter(lambda x: x.strip()))
        hex_chars = '0123456789ABCDEF'
        color = '#' + ''.join(draw(st.sampled_from(hex_chars)) for _ in range(6))
        
        entity_classes.append(EntityClass(
            code=code,
            label=label,
            color=color,
            state=EntityState.ACTIVE
        ))
    
    project = Project(
        id=project_id,
        name=name,
        state=ProjectState.ACTIVE,
        entity_classes=entity_classes
    )
    
    return project


@st.composite
def annotation_version_with_project(draw):
    """Generate an AnnotationVersion with a matching Project."""
    project = draw(valid_project_with_entity_classes())
    
    source = draw(valid_source_name())
    version = draw(valid_version_name())
    state = AnnotationState.DRAFT if version == "draft" else AnnotationState.FINALIZED
    
    # Generate annotations using project's entity classes
    num_annotations = draw(st.integers(min_value=1, max_value=10))
    annotations = {}
    
    entity_codes = [ec.code for ec in project.entity_classes]
    
    for i in range(num_annotations):
        line = i + 1
        text = draw(st.text(
            alphabet=st.characters(whitelist_categories=('L', 'N', 'P', 'Z')),
            min_size=10,
            max_size=100
        ).filter(lambda x: x.strip()))
        
        text_len = len(text)
        if text_len < 3:
            text = "Sample text for annotation"
            text_len = len(text)
        
        # Generate entities using project's entity classes
        num_entities = draw(st.integers(min_value=0, max_value=min(3, text_len // 5)))
        entities = []
        used_ranges = []
        
        for _ in range(num_entities):
            attempts = 0
            while attempts < 10:
                start = draw(st.integers(min_value=0, max_value=max(0, text_len - 3)))
                end = draw(st.integers(min_value=start + 1, max_value=min(text_len, start + 15)))
                
                overlaps = any(
                    not (end <= es or start >= ee)
                    for es, ee in used_ranges
                )
                
                if not overlaps:
                    label = draw(st.sampled_from(entity_codes))
                    from care.ner.server.domain.value_objects import EntityTuple
                    entities.append(EntityTuple(start=start, end=end, label=label))
                    used_ranges.append((start, end))
                    break
                attempts += 1
        
        annotations[line] = Annotation(line=line, text=text, entities=entities)
    
    metadata = VersionMetadata(
        source=source,
        version=version,
        created_at=datetime.now(),
        state=state,
        model_name=draw(st.one_of(st.none(), st.text(min_size=1, max_size=20).filter(lambda x: x.strip()))),
        model_version=draw(st.one_of(st.none(), st.text(min_size=1, max_size=10).filter(lambda x: x.strip()))),
        parameters=draw(st.one_of(st.none(), st.fixed_dictionaries({
            "threshold": st.floats(min_value=0.0, max_value=1.0),
            "batch_size": st.integers(min_value=1, max_value=100)
        })))
    )
    
    annotation_version = AnnotationVersion(
        source=source,
        version=version,
        state=state,
        metadata=metadata
    )
    annotation_version.annotations = annotations
    
    return annotation_version, project



# ============================================================
# Property Tests
# ============================================================

class TestSparseExportIndexPreservationProperties:
    """
    Property-based tests for sparse export index preservation.
    
    Feature: ner-backoffice-api, Property 22: Sparse export index preservation
    Validates: Requirements 6.2
    """
    
    @settings(max_examples=100)
    @given(data=sparse_annotation_version())
    def test_property_22_sparse_export_preserves_original_line_indices(
        self,
        data: tuple[AnnotationVersion, list[int]],
    ):
        """
        Feature: ner-backoffice-api, Property 22: Sparse export index preservation
        
        For any sparse annotation export, only annotated sentences should be included
        but original line indices should be preserved in the output.
        
        Validates: Requirements 6.2
        """
        version, original_lines = data
        export_service = ExportService()
        
        # Act: Export to SpaCy format (sparse by default)
        spacy_format = export_service.export_to_spacy(version, sparse=True)
        
        # Assert: Only annotated sentences are included
        assert spacy_format.example_count == len(original_lines), (
            f"Export should contain exactly the annotated sentences.\n"
            f"Expected: {len(original_lines)}\n"
            f"Got: {spacy_format.example_count}"
        )
        
        # Assert: Original line indices are preserved
        exported_lines = [ex.line for ex in spacy_format.examples]
        assert sorted(exported_lines) == sorted(original_lines), (
            f"Exported line indices should match original annotated lines.\n"
            f"Expected: {sorted(original_lines)}\n"
            f"Got: {sorted(exported_lines)}"
        )
    
    @settings(max_examples=100)
    @given(data=sparse_annotation_version())
    def test_property_22_sparse_export_maintains_line_order(
        self,
        data: tuple[AnnotationVersion, list[int]],
    ):
        """
        Feature: ner-backoffice-api, Property 22: Sparse export index preservation
        
        For any sparse export, examples should be ordered by their original line numbers.
        
        Validates: Requirements 6.2
        """
        version, original_lines = data
        export_service = ExportService()
        
        # Act: Export to SpaCy format
        spacy_format = export_service.export_to_spacy(version, sparse=True)
        
        # Assert: Examples are in line order
        exported_lines = [ex.line for ex in spacy_format.examples]
        assert exported_lines == sorted(exported_lines), (
            f"Exported examples should be in line order.\n"
            f"Got: {exported_lines}\n"
            f"Expected sorted: {sorted(exported_lines)}"
        )
    
    @settings(max_examples=100)
    @given(data=sparse_annotation_version())
    def test_property_22_sparse_export_text_matches_original(
        self,
        data: tuple[AnnotationVersion, list[int]],
    ):
        """
        Feature: ner-backoffice-api, Property 22: Sparse export index preservation
        
        For any sparse export, the text content should match the original annotations.
        
        Validates: Requirements 6.2
        """
        version, _ = data
        export_service = ExportService()
        
        # Act: Export to SpaCy format
        spacy_format = export_service.export_to_spacy(version, sparse=True)
        
        # Assert: Text matches original
        for example in spacy_format.examples:
            original_annotation = version.get_annotation(example.line)
            assert original_annotation is not None, (
                f"Line {example.line} should exist in original version"
            )
            assert example.text == original_annotation.text, (
                f"Text for line {example.line} should match.\n"
                f"Original: {original_annotation.text}\n"
                f"Exported: {example.text}"
            )
    
    @settings(max_examples=100)
    @given(data=sparse_annotation_version())
    def test_property_22_sparse_export_entities_match_original(
        self,
        data: tuple[AnnotationVersion, list[int]],
    ):
        """
        Feature: ner-backoffice-api, Property 22: Sparse export index preservation
        
        For any sparse export, entities should match the original annotations.
        
        Validates: Requirements 6.2
        """
        version, _ = data
        export_service = ExportService()
        
        # Act: Export to SpaCy format
        spacy_format = export_service.export_to_spacy(version, sparse=True)
        
        # Assert: Entities match original
        for example in spacy_format.examples:
            original_annotation = version.get_annotation(example.line)
            original_entities = tuple(e.to_tuple() for e in original_annotation.entities)
            
            assert example.entities == original_entities, (
                f"Entities for line {example.line} should match.\n"
                f"Original: {original_entities}\n"
                f"Exported: {example.entities}"
            )



class TestVersionSpecificExportFilteringProperties:
    """
    Property-based tests for version-specific export filtering.
    
    Feature: ner-backoffice-api, Property 23: Version-specific export filtering
    Validates: Requirements 6.3
    """
    
    @settings(max_examples=100)
    @given(data=annotation_version_with_project())
    def test_property_23_version_specific_export_contains_only_version_annotations(
        self,
        data: tuple[AnnotationVersion, Project],
    ):
        """
        Feature: ner-backoffice-api, Property 23: Version-specific export filtering
        
        For any export with specified version, only annotations from that exact
        version should appear in the output.
        
        Validates: Requirements 6.3
        """
        version, project = data
        export_service = ExportService()
        
        # Act: Export version-specific
        spacy_format = export_service.export_version_specific(version, project)
        
        # Assert: All exported annotations come from this version
        assert spacy_format.example_count == version.annotation_count, (
            f"Export should contain exactly the version's annotations.\n"
            f"Version annotations: {version.annotation_count}\n"
            f"Exported: {spacy_format.example_count}"
        )
        
        # Assert: Each exported example matches an annotation in the version
        for example in spacy_format.examples:
            assert version.has_annotation(example.line), (
                f"Exported line {example.line} should exist in version"
            )
    
    @settings(max_examples=100)
    @given(data=annotation_version_with_project())
    def test_property_23_version_specific_export_metadata_reflects_version(
        self,
        data: tuple[AnnotationVersion, Project],
    ):
        """
        Feature: ner-backoffice-api, Property 23: Version-specific export filtering
        
        For any version-specific export, the metadata should reflect the
        source and version being exported.
        
        Validates: Requirements 6.3
        """
        version, project = data
        export_service = ExportService()
        
        # Act: Export version-specific with metadata
        spacy_format = export_service.export_version_specific(
            version, project, include_metadata=True
        )
        
        # Assert: Metadata reflects the version
        assert spacy_format.meta.get("source") == version.source, (
            f"Metadata source should match version source.\n"
            f"Expected: {version.source}\n"
            f"Got: {spacy_format.meta.get('source')}"
        )
        assert spacy_format.meta.get("version") == version.version, (
            f"Metadata version should match version name.\n"
            f"Expected: {version.version}\n"
            f"Got: {spacy_format.meta.get('version')}"
        )
    
    @settings(max_examples=100)
    @given(data=annotation_version_with_project())
    def test_property_23_version_specific_export_entity_count_matches(
        self,
        data: tuple[AnnotationVersion, Project],
    ):
        """
        Feature: ner-backoffice-api, Property 23: Version-specific export filtering
        
        For any version-specific export, the total entity count should match
        the version's entity count.
        
        Validates: Requirements 6.3
        """
        version, project = data
        export_service = ExportService()
        
        # Act: Export version-specific
        spacy_format = export_service.export_version_specific(version, project)
        
        # Assert: Entity count matches
        assert spacy_format.entity_count == version.entity_count, (
            f"Export entity count should match version entity count.\n"
            f"Version entities: {version.entity_count}\n"
            f"Exported entities: {spacy_format.entity_count}"
        )



class TestExportMetadataInclusionProperties:
    """
    Property-based tests for export metadata inclusion.
    
    Feature: ner-backoffice-api, Property 24: Export metadata inclusion
    Validates: Requirements 6.4
    """
    
    @settings(max_examples=100)
    @given(data=annotation_version_with_project())
    def test_property_24_export_with_metadata_includes_entity_classes(
        self,
        data: tuple[AnnotationVersion, Project],
    ):
        """
        Feature: ner-backoffice-api, Property 24: Export metadata inclusion
        
        For any export with metadata flag, entity classes from the project
        should be included in the output.
        
        Validates: Requirements 6.4
        """
        version, project = data
        export_service = ExportService()
        
        # Act: Export with metadata
        spacy_format = export_service.export_to_spacy(
            version, project, include_metadata=True
        )
        
        # Assert: Entity classes are included
        assert "entity_classes" in spacy_format.meta, (
            "Export metadata should include entity_classes"
        )
        
        exported_classes = spacy_format.meta["entity_classes"]
        active_classes = project.get_active_entity_classes()
        
        assert len(exported_classes) == len(active_classes), (
            f"Should export all active entity classes.\n"
            f"Project active classes: {len(active_classes)}\n"
            f"Exported classes: {len(exported_classes)}"
        )
        
        # Verify each entity class is present
        exported_codes = {ec["code"] for ec in exported_classes}
        project_codes = {ec.code for ec in active_classes}
        
        assert exported_codes == project_codes, (
            f"Exported entity class codes should match project.\n"
            f"Project codes: {project_codes}\n"
            f"Exported codes: {exported_codes}"
        )
    
    @settings(max_examples=100)
    @given(data=annotation_version_with_project())
    def test_property_24_export_with_metadata_includes_project_name(
        self,
        data: tuple[AnnotationVersion, Project],
    ):
        """
        Feature: ner-backoffice-api, Property 24: Export metadata inclusion
        
        For any export with metadata flag and project, the project name
        should be included in the output.
        
        Validates: Requirements 6.4
        """
        version, project = data
        export_service = ExportService()
        
        # Act: Export with metadata
        spacy_format = export_service.export_to_spacy(
            version, project, include_metadata=True
        )
        
        # Assert: Project name is included
        assert "project" in spacy_format.meta, (
            "Export metadata should include project name"
        )
        assert spacy_format.meta["project"] == project.name, (
            f"Project name should match.\n"
            f"Expected: {project.name}\n"
            f"Got: {spacy_format.meta['project']}"
        )
    
    @settings(max_examples=100)
    @given(data=annotation_version_with_project())
    def test_property_24_export_with_metadata_includes_version_stats(
        self,
        data: tuple[AnnotationVersion, Project],
    ):
        """
        Feature: ner-backoffice-api, Property 24: Export metadata inclusion
        
        For any export with metadata flag, version statistics should be
        included in the output.
        
        Validates: Requirements 6.4
        """
        version, project = data
        export_service = ExportService()
        
        # Act: Export with metadata
        spacy_format = export_service.export_to_spacy(
            version, project, include_metadata=True
        )
        
        # Assert: Stats are included
        assert "stats" in spacy_format.meta, (
            "Export metadata should include stats"
        )
        
        stats = spacy_format.meta["stats"]
        assert "examples" in stats, "Stats should include example count"
        assert "entities" in stats, "Stats should include entity count"
        
        assert stats["examples"] == version.annotation_count, (
            f"Stats example count should match version.\n"
            f"Expected: {version.annotation_count}\n"
            f"Got: {stats['examples']}"
        )
        assert stats["entities"] == version.entity_count, (
            f"Stats entity count should match version.\n"
            f"Expected: {version.entity_count}\n"
            f"Got: {stats['entities']}"
        )
    
    @settings(max_examples=100)
    @given(data=annotation_version_with_project())
    def test_property_24_export_with_metadata_includes_model_info_when_present(
        self,
        data: tuple[AnnotationVersion, Project],
    ):
        """
        Feature: ner-backoffice-api, Property 24: Export metadata inclusion
        
        For any export with metadata flag, model information should be
        included when present in the version metadata.
        
        Validates: Requirements 6.4
        """
        version, project = data
        export_service = ExportService()
        
        # Act: Export with metadata
        spacy_format = export_service.export_to_spacy(
            version, project, include_metadata=True
        )
        
        # Assert: Model info is included when present
        if version.metadata and version.metadata.model_name:
            assert "model_name" in spacy_format.meta, (
                "Export should include model_name when present in version"
            )
            assert spacy_format.meta["model_name"] == version.metadata.model_name
        
        if version.metadata and version.metadata.model_version:
            assert "model_version" in spacy_format.meta, (
                "Export should include model_version when present in version"
            )
            assert spacy_format.meta["model_version"] == version.metadata.model_version
        
        if version.metadata and version.metadata.parameters:
            assert "parameters" in spacy_format.meta, (
                "Export should include parameters when present in version"
            )
            assert spacy_format.meta["parameters"] == version.metadata.parameters
    
    @settings(max_examples=100)
    @given(data=annotation_version_with_project())
    def test_property_24_export_without_metadata_has_empty_meta(
        self,
        data: tuple[AnnotationVersion, Project],
    ):
        """
        Feature: ner-backoffice-api, Property 24: Export metadata inclusion
        
        For any export without metadata flag, the meta dict should be empty.
        
        Validates: Requirements 6.4
        """
        version, project = data
        export_service = ExportService()
        
        # Act: Export without metadata
        spacy_format = export_service.export_to_spacy(
            version, project, include_metadata=False
        )
        
        # Assert: Meta is empty
        assert spacy_format.meta == {}, (
            f"Export without metadata should have empty meta dict.\n"
            f"Got: {spacy_format.meta}"
        )
