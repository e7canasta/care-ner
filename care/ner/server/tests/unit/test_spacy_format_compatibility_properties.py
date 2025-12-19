"""
Property-based tests for SpaCy format compatibility.

Feature: ner-backoffice-api, Property 21: SpaCy format compatibility
Validates: Requirements 6.1

Tests that exported annotations produce valid SpaCy training format
that can be loaded and used for ML training.
"""

import pytest
from hypothesis import given, strategies as st, settings, assume

from care.ner.server.domain.value_objects import (
    SpacyFormat,
    SpacyExample,
    AnnotationState,
    VersionMetadata,
)
from care.ner.server.domain.aggregates.annotation_version import AnnotationVersion
from care.ner.server.domain.services.export_service import ExportService
from datetime import datetime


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
def valid_spacy_example(draw):
    """Generate a valid SpaCy example."""
    text, entities = draw(valid_text_with_entities())
    line = draw(st.one_of(st.none(), st.integers(min_value=1, max_value=10000)))
    
    return SpacyExample(
        text=text,
        entities=tuple(entities),
        line=line
    )


@st.composite
def valid_spacy_format(draw):
    """Generate a valid SpaCy format with examples and metadata."""
    examples = draw(st.lists(valid_spacy_example(), min_size=0, max_size=20))
    
    # Generate optional metadata
    meta = {}
    if draw(st.booleans()):
        meta["source"] = draw(st.text(min_size=1, max_size=30).filter(lambda x: x.strip()))
    if draw(st.booleans()):
        meta["version"] = draw(st.text(min_size=1, max_size=20).filter(lambda x: x.strip()))
    if draw(st.booleans()):
        meta["project"] = draw(st.text(min_size=1, max_size=50).filter(lambda x: x.strip()))
    
    return SpacyFormat(examples=tuple(examples), meta=meta)


@st.composite
def valid_annotation_version_with_annotations(draw):
    """Generate a valid AnnotationVersion with annotations."""
    source = draw(st.text(min_size=1, max_size=30).filter(lambda x: x.strip() and x.isidentifier()))
    version = draw(st.sampled_from(["draft", "v1", "v2", "v3"]))
    state = AnnotationState.DRAFT if version == "draft" else AnnotationState.FINALIZED
    
    # Generate annotations
    num_annotations = draw(st.integers(min_value=1, max_value=10))
    annotations = {}
    
    for i in range(num_annotations):
        line = i + 1
        text, entities = draw(valid_text_with_entities())
        annotations[line] = {
            "text": text,
            "entities": [list(e) for e in entities]
        }
    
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
    
    # Add annotations to the version
    for line, ann_data in annotations.items():
        annotation_version.add_annotation_from_dict(line, ann_data)
    
    return annotation_version


# ============================================================
# Property Tests
# ============================================================

class TestSpacyFormatCompatibilityProperties:
    """
    Property-based tests for SpaCy format compatibility.
    
    Feature: ner-backoffice-api, Property 21: SpaCy format compatibility
    Validates: Requirements 6.1
    """
    
    @settings(max_examples=100)
    @given(spacy_format=valid_spacy_format())
    def test_property_21_spacy_format_json_round_trip(
        self,
        spacy_format: SpacyFormat,
    ):
        """
        Feature: ner-backoffice-api, Property 21: SpaCy format compatibility
        
        For any valid SpaCy format, serializing to JSON and deserializing back
        should produce an equivalent SpacyFormat object.
        
        Validates: Requirements 6.1
        """
        # Act: Serialize to JSON and parse back
        json_str = spacy_format.to_json()
        parsed = SpacyFormat.from_json(json_str)
        
        # Assert: Round-trip produces equivalent format
        assert parsed.example_count == spacy_format.example_count, (
            f"Example count should match after round-trip.\n"
            f"Original: {spacy_format.example_count}\n"
            f"Parsed: {parsed.example_count}"
        )
        
        assert parsed.entity_count == spacy_format.entity_count, (
            f"Entity count should match after round-trip.\n"
            f"Original: {spacy_format.entity_count}\n"
            f"Parsed: {parsed.entity_count}"
        )
        
        # Check each example
        for i, (original, parsed_ex) in enumerate(zip(spacy_format.examples, parsed.examples)):
            assert parsed_ex.text == original.text, (
                f"Example {i} text should match.\n"
                f"Original: {original.text}\n"
                f"Parsed: {parsed_ex.text}"
            )
            assert parsed_ex.entities == original.entities, (
                f"Example {i} entities should match.\n"
                f"Original: {original.entities}\n"
                f"Parsed: {parsed_ex.entities}"
            )
            assert parsed_ex.line == original.line, (
                f"Example {i} line should match.\n"
                f"Original: {original.line}\n"
                f"Parsed: {parsed_ex.line}"
            )
        
        # Check metadata
        assert parsed.meta == spacy_format.meta, (
            f"Metadata should match after round-trip.\n"
            f"Original: {spacy_format.meta}\n"
            f"Parsed: {parsed.meta}"
        )
    
    @settings(max_examples=100)
    @given(spacy_format=valid_spacy_format())
    def test_property_21_spacy_format_pretty_json_round_trip(
        self,
        spacy_format: SpacyFormat,
    ):
        """
        Feature: ner-backoffice-api, Property 21: SpaCy format compatibility
        
        For any valid SpaCy format, serializing to pretty JSON and deserializing back
        should produce an equivalent SpacyFormat object.
        
        Validates: Requirements 6.1
        """
        # Act: Serialize to pretty JSON and parse back
        json_str = spacy_format.to_json(pretty=True)
        parsed = SpacyFormat.from_json(json_str)
        
        # Assert: Round-trip produces equivalent format
        assert parsed.example_count == spacy_format.example_count
        assert parsed.entity_count == spacy_format.entity_count
        assert parsed.meta == spacy_format.meta
        
        for original, parsed_ex in zip(spacy_format.examples, parsed.examples):
            assert parsed_ex.text == original.text
            assert parsed_ex.entities == original.entities
    
    @settings(max_examples=100)
    @given(spacy_format=valid_spacy_format())
    def test_property_21_spacy_format_dict_round_trip(
        self,
        spacy_format: SpacyFormat,
    ):
        """
        Feature: ner-backoffice-api, Property 21: SpaCy format compatibility
        
        For any valid SpaCy format, converting to dict and back should produce
        an equivalent SpacyFormat object.
        
        Validates: Requirements 6.1
        """
        # Act: Convert to dict and back
        data = spacy_format.to_dict()
        parsed = SpacyFormat.from_dict(data)
        
        # Assert: Round-trip produces equivalent format
        assert parsed.example_count == spacy_format.example_count
        assert parsed.entity_count == spacy_format.entity_count
        assert parsed.meta == spacy_format.meta
    
    @settings(max_examples=100)
    @given(spacy_format=valid_spacy_format())
    def test_property_21_spacy_format_has_valid_structure(
        self,
        spacy_format: SpacyFormat,
    ):
        """
        Feature: ner-backoffice-api, Property 21: SpaCy format compatibility
        
        For any valid SpaCy format, the serialized JSON should have the expected
        structure with 'examples' and 'meta' keys.
        
        Validates: Requirements 6.1
        """
        import json
        
        # Act: Serialize to JSON
        json_str = spacy_format.to_json()
        data = json.loads(json_str)
        
        # Assert: Has required structure
        assert "examples" in data, "SpaCy format must have 'examples' key"
        assert "meta" in data, "SpaCy format must have 'meta' key"
        assert isinstance(data["examples"], list), "'examples' must be a list"
        assert isinstance(data["meta"], dict), "'meta' must be a dict"
        
        # Assert: Each example has required fields
        for i, example in enumerate(data["examples"]):
            assert "text" in example, f"Example {i} must have 'text' field"
            assert "entities" in example, f"Example {i} must have 'entities' field"
            assert isinstance(example["text"], str), f"Example {i} 'text' must be string"
            assert isinstance(example["entities"], list), f"Example {i} 'entities' must be list"
            
            # Each entity must be a list of [start, end, label]
            for j, entity in enumerate(example["entities"]):
                assert isinstance(entity, list), f"Example {i} entity {j} must be a list"
                assert len(entity) == 3, f"Example {i} entity {j} must have 3 elements"
                assert isinstance(entity[0], int), f"Example {i} entity {j} start must be int"
                assert isinstance(entity[1], int), f"Example {i} entity {j} end must be int"
                assert isinstance(entity[2], str), f"Example {i} entity {j} label must be string"
    
    @settings(max_examples=100)
    @given(spacy_format=valid_spacy_format())
    def test_property_21_format_for_training_produces_valid_tuples(
        self,
        spacy_format: SpacyFormat,
    ):
        """
        Feature: ner-backoffice-api, Property 21: SpaCy format compatibility
        
        For any valid SpaCy format, format_for_training should produce a list
        of (text, {"entities": [...]}) tuples compatible with spaCy training.
        
        Validates: Requirements 6.1
        """
        export_service = ExportService()
        
        # Act: Convert to training format
        training_data = export_service.format_for_training(spacy_format)
        
        # Assert: Correct number of training examples
        assert len(training_data) == len(spacy_format.examples), (
            f"Training data should have same number of examples.\n"
            f"SpaCy format: {len(spacy_format.examples)}\n"
            f"Training data: {len(training_data)}"
        )
        
        # Assert: Each training example has correct structure
        for i, (text, annotations) in enumerate(training_data):
            original = spacy_format.examples[i]
            
            assert text == original.text, (
                f"Training example {i} text should match.\n"
                f"Original: {original.text}\n"
                f"Training: {text}"
            )
            
            assert "entities" in annotations, (
                f"Training example {i} must have 'entities' key"
            )
            
            assert isinstance(annotations["entities"], list), (
                f"Training example {i} 'entities' must be a list"
            )
            
            # Entities should match
            assert len(annotations["entities"]) == len(original.entities), (
                f"Training example {i} should have same number of entities.\n"
                f"Original: {len(original.entities)}\n"
                f"Training: {len(annotations['entities'])}"
            )
    
    @settings(max_examples=100)
    @given(example=valid_spacy_example())
    def test_property_21_spacy_example_round_trip(
        self,
        example: SpacyExample,
    ):
        """
        Feature: ner-backoffice-api, Property 21: SpaCy format compatibility
        
        For any valid SpaCy example, converting to dict and back should produce
        an equivalent SpacyExample object.
        
        Validates: Requirements 6.1
        """
        # Act: Convert to dict and back
        data = example.to_dict()
        parsed = SpacyExample.from_dict(data)
        
        # Assert: Round-trip produces equivalent example
        assert parsed.text == example.text
        assert parsed.entities == example.entities
        assert parsed.line == example.line
    
    @settings(max_examples=100)
    @given(example=valid_spacy_example())
    def test_property_21_spacy_example_entities_are_valid_tuples(
        self,
        example: SpacyExample,
    ):
        """
        Feature: ner-backoffice-api, Property 21: SpaCy format compatibility
        
        For any valid SpaCy example, all entities should be valid (start, end, label)
        tuples where start < end and both are within text bounds.
        
        Validates: Requirements 6.1
        """
        text_len = len(example.text)
        
        for i, entity in enumerate(example.entities):
            assert len(entity) == 3, f"Entity {i} must have 3 elements"
            start, end, label = entity
            
            assert isinstance(start, int), f"Entity {i} start must be int"
            assert isinstance(end, int), f"Entity {i} end must be int"
            assert isinstance(label, str), f"Entity {i} label must be string"
            
            assert start >= 0, f"Entity {i} start must be >= 0"
            assert end > start, f"Entity {i} end must be > start"
            assert end <= text_len, f"Entity {i} end must be <= text length"
    
    def test_property_21_empty_spacy_format_is_valid(self):
        """
        Feature: ner-backoffice-api, Property 21: SpaCy format compatibility
        
        An empty SpaCy format should serialize and deserialize correctly.
        
        Validates: Requirements 6.1
        """
        # Arrange
        empty_format = SpacyFormat.empty()
        
        # Act: Round-trip
        json_str = empty_format.to_json()
        parsed = SpacyFormat.from_json(json_str)
        
        # Assert
        assert parsed.example_count == 0
        assert parsed.entity_count == 0
        assert parsed.meta == {}
