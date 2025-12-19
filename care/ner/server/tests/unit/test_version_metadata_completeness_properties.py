"""
Property-based tests for version metadata completeness.

Feature: ner-backoffice-api, Property 18: Version metadata completeness
Validates: Requirements 5.1

This tests that when a draft is finalized:
1. The metadata includes a valid timestamp (created_at)
2. The metadata includes source information (source, version)
3. The metadata includes complete statistics (annotation_count, entity_count)

Key behaviors tested:
1. Finalized version has metadata with created_at timestamp
2. Finalized version metadata has correct source and version
3. Finalized version metadata has accurate statistics
4. Statistics match actual annotation and entity counts
"""

import pytest
from datetime import datetime, timedelta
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

class TestVersionMetadataCompletenessProperties:
    """
    Property-based tests for version metadata completeness.
    
    Feature: ner-backoffice-api, Property 18: Version metadata completeness
    Validates: Requirements 5.1
    """
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        version_name=valid_version_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_18_finalized_version_has_timestamp(
        self,
        source: str,
        version_name: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 18: Version metadata completeness
        
        For any finalized version, the metadata should include a valid timestamp.
        
        Validates: Requirements 5.1
        """
        before_finalize = datetime.now()
        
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
        
        after_finalize = datetime.now()
        
        # Assert: Metadata exists
        assert finalized.metadata is not None, (
            "Finalized version should have metadata"
        )
        
        # Assert: created_at timestamp exists and is valid
        assert finalized.metadata.created_at is not None, (
            "Metadata should have created_at timestamp"
        )
        
        # Assert: Timestamp is within expected range
        assert before_finalize <= finalized.metadata.created_at <= after_finalize, (
            f"Timestamp should be within finalization window.\n"
            f"Before: {before_finalize}\n"
            f"Timestamp: {finalized.metadata.created_at}\n"
            f"After: {after_finalize}"
        )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        version_name=valid_version_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_18_finalized_version_has_source_info(
        self,
        source: str,
        version_name: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 18: Version metadata completeness
        
        For any finalized version, the metadata should include correct source
        and version information.
        
        Validates: Requirements 5.1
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
        
        # Assert: Metadata exists
        assert finalized.metadata is not None, (
            "Finalized version should have metadata"
        )
        
        # Assert: Source is correct
        assert finalized.metadata.source == source, (
            f"Metadata source should match.\n"
            f"Expected: {source}\n"
            f"Got: {finalized.metadata.source}"
        )
        
        # Assert: Version is correct
        assert finalized.metadata.version == version_name, (
            f"Metadata version should match.\n"
            f"Expected: {version_name}\n"
            f"Got: {finalized.metadata.version}"
        )
        
        # Assert: State is FINALIZED
        assert finalized.metadata.state == AnnotationState.FINALIZED, (
            f"Metadata state should be FINALIZED.\n"
            f"Got: {finalized.metadata.state}"
        )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        version_name=valid_version_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_18_finalized_version_has_complete_statistics(
        self,
        source: str,
        version_name: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 18: Version metadata completeness
        
        For any finalized version, the metadata should include complete statistics
        with annotation_count and entity_count.
        
        Validates: Requirements 5.1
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
        
        # Assert: Stats exist
        assert finalized.metadata.stats is not None, (
            "Metadata should have stats"
        )
        
        # Assert: annotation_count is present and correct
        assert "annotation_count" in finalized.metadata.stats, (
            "Stats should include annotation_count"
        )
        assert finalized.metadata.stats["annotation_count"] == expected_ann_count, (
            f"Annotation count should match.\n"
            f"Expected: {expected_ann_count}\n"
            f"Got: {finalized.metadata.stats['annotation_count']}"
        )
        
        # Assert: entity_count is present and correct
        assert "entity_count" in finalized.metadata.stats, (
            "Stats should include entity_count"
        )
        assert finalized.metadata.stats["entity_count"] == expected_entity_count, (
            f"Entity count should match.\n"
            f"Expected: {expected_entity_count}\n"
            f"Got: {finalized.metadata.stats['entity_count']}"
        )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        version_name=valid_version_name(),
        annotations=valid_annotation_set(min_count=0, max_count=5)
    )
    def test_property_18_statistics_match_actual_counts(
        self,
        source: str,
        version_name: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 18: Version metadata completeness
        
        For any finalized version, the statistics in metadata should exactly match
        the actual annotation and entity counts in the version.
        
        Validates: Requirements 5.1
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
        
        # Assert: Metadata exists
        assert finalized.metadata is not None, (
            "Finalized version should have metadata"
        )
        
        # Assert: Stats match actual counts
        assert finalized.metadata.stats["annotation_count"] == finalized.annotation_count, (
            f"Stats annotation_count should match actual count.\n"
            f"Stats: {finalized.metadata.stats['annotation_count']}\n"
            f"Actual: {finalized.annotation_count}"
        )
        
        assert finalized.metadata.stats["entity_count"] == finalized.entity_count, (
            f"Stats entity_count should match actual count.\n"
            f"Stats: {finalized.metadata.stats['entity_count']}\n"
            f"Actual: {finalized.entity_count}"
        )
    
    @settings(max_examples=100)
    @given(
        source=valid_source_name(),
        version_name=valid_version_name(),
        annotations=valid_annotation_set(min_count=1, max_count=5)
    )
    def test_property_18_metadata_serializable_to_dict(
        self,
        source: str,
        version_name: str,
        annotations: dict[int, Annotation],
    ):
        """
        Feature: ner-backoffice-api, Property 18: Version metadata completeness
        
        For any finalized version, the metadata should be serializable to a
        dictionary containing all required fields.
        
        Validates: Requirements 5.1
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
        
        # Assert: Metadata exists
        assert finalized.metadata is not None, (
            "Finalized version should have metadata"
        )
        
        # Serialize to dict
        meta_dict = finalized.metadata.to_dict()
        
        # Assert: Required fields are present
        assert "source" in meta_dict, "Serialized metadata should have 'source'"
        assert "version" in meta_dict, "Serialized metadata should have 'version'"
        assert "created_at" in meta_dict, "Serialized metadata should have 'created_at'"
        assert "state" in meta_dict, "Serialized metadata should have 'state'"
        assert "stats" in meta_dict, "Serialized metadata should have 'stats'"
        
        # Assert: Values are correct
        assert meta_dict["source"] == source
        assert meta_dict["version"] == version_name
        assert meta_dict["state"] == "finalized"
        
        # Assert: Stats are complete
        assert "annotation_count" in meta_dict["stats"]
        assert "entity_count" in meta_dict["stats"]
