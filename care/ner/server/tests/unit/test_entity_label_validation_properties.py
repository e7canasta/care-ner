"""
Property-based tests for entity label validation against project schema.

Feature: ner-backoffice-api, Property 12: Entity label validation against project schema
Validates: Requirements 3.5
"""

import pytest
from hypothesis import given, strategies as st, settings, assume, HealthCheck

from care.ner.server.domain.value_objects import (
    EntityClass,
    EntityTuple,
    EntityState,
    ProjectId,
    ProjectState,
)
from care.ner.server.domain.aggregates.project import Project
from care.ner.server.domain.services.entity_class_service import EntityClassService
from care.ner.server.domain.exceptions import ValidationError


# ============================================================
# Hypothesis Strategies
# ============================================================

# Pre-defined codes for faster generation
SAMPLE_CODES = [
    "PER", "ORG", "LOC", "DATE", "TIME", "MONEY", "PERCENT", 
    "PRODUCT", "EVENT", "WORK", "LAW", "LANGUAGE", "NORP",
    "FAC", "GPE", "CARDINAL", "ORDINAL", "QUANTITY"
]

SAMPLE_LABELS = [
    "Person", "Organization", "Location", "Date", "Time", 
    "Money", "Percent", "Product", "Event", "Work of Art"
]

SAMPLE_COLORS = [
    "#FF5733", "#33FF57", "#3357FF", "#FF33F5", "#F5FF33",
    "#33FFF5", "#FF8C00", "#8B0000", "#006400", "#00008B"
]


@st.composite
def valid_entity_code(draw):
    """
    Generate a valid entity class code.
    
    Uses pre-defined codes for efficiency, with fallback to generated ones.
    """
    # 80% chance to use predefined code for efficiency
    if draw(st.booleans()):
        return draw(st.sampled_from(SAMPLE_CODES))
    
    # Generate a simple code
    first_char = draw(st.sampled_from("ABCDEFGHIJKLMNOPQRSTUVWXYZ"))
    rest = draw(st.text(
        alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
        min_size=1,
        max_size=4
    ))
    return first_char + rest


@st.composite
def valid_entity_class(draw):
    """Generate a valid EntityClass."""
    code = draw(valid_entity_code())
    label = draw(st.sampled_from(SAMPLE_LABELS))
    color = draw(st.sampled_from(SAMPLE_COLORS))
    state = draw(st.sampled_from([EntityState.ACTIVE, EntityState.DEPRECATED]))
    
    return EntityClass(code=code, label=label, color=color, state=state)


@st.composite
def unique_entity_classes(draw, min_size=1, max_size=5):
    """Generate a list of entity classes with unique codes."""
    # Use a subset of predefined codes for uniqueness
    available_codes = list(SAMPLE_CODES)
    count = draw(st.integers(min_value=min_size, max_value=min(max_size, len(available_codes))))
    
    selected_codes = draw(st.permutations(available_codes).map(lambda x: x[:count]))
    
    classes = []
    for code in selected_codes:
        label = draw(st.sampled_from(SAMPLE_LABELS))
        color = draw(st.sampled_from(SAMPLE_COLORS))
        state = draw(st.sampled_from([EntityState.ACTIVE, EntityState.DEPRECATED]))
        classes.append(EntityClass(code=code, label=label, color=color, state=state))
    
    return classes


@st.composite
def project_with_entity_classes(draw, min_classes=1, max_classes=5):
    """Generate a project with entity classes."""
    name = draw(st.sampled_from(["Test Project", "NER Project", "Medical NER", "Legal NER"]))
    entity_classes = draw(unique_entity_classes(min_size=min_classes, max_size=max_classes))
    
    project = Project(
        id=ProjectId.generate(),
        name=name,
        state=ProjectState.DRAFT,
        entity_classes=entity_classes
    )
    return project


@st.composite
def invalid_label(draw, valid_codes: set[str]):
    """Generate a label that is NOT in the valid codes set."""
    # Use codes that are unlikely to be in the valid set
    invalid_options = ["INVALID1", "NOTEXIST", "FAKE123", "UNKNOWN", "MISSING"]
    label = draw(st.sampled_from(invalid_options))
    assume(label not in valid_codes)
    return label


# ============================================================
# Property Tests
# ============================================================

class TestEntityLabelValidationProperties:
    """
    Property-based tests for entity label validation against project schema.
    
    Feature: ner-backoffice-api, Property 12: Entity label validation against project schema
    """
    
    @settings(max_examples=100)
    @given(project=project_with_entity_classes(min_classes=1, max_classes=10))
    def test_property_12_valid_labels_accepted(
        self,
        project: Project,
    ):
        """
        Property 12: Entity label validation against project schema
        
        For any annotation queried, all entity labels should exist in 
        the project's entity classes.
        
        Validates: Requirements 3.5
        """
        # Get all valid codes (both active and deprecated for this test)
        all_codes = {ec.code for ec in project.entity_classes}
        
        # For each valid code, validation should pass
        for code in all_codes:
            exists = EntityClassService.validate_label_exists(
                project.entity_classes, 
                code, 
                active_only=False
            )
            assert exists, (
                f"Label '{code}' should exist in project schema but was not found"
            )
    
    @settings(max_examples=100)
    @given(project=project_with_entity_classes(min_classes=1, max_classes=10))
    def test_property_12_active_labels_only_when_active_only_true(
        self,
        project: Project,
    ):
        """
        Property 12: Entity label validation (active_only mode)
        
        When active_only=True, only active entity class codes should 
        be considered valid.
        
        Validates: Requirements 3.5
        """
        active_codes = EntityClassService.get_active_codes(project.entity_classes)
        deprecated_codes = {
            ec.code for ec in project.entity_classes 
            if ec.state == EntityState.DEPRECATED
        }
        
        # Active codes should be valid
        for code in active_codes:
            exists = EntityClassService.validate_label_exists(
                project.entity_classes, 
                code, 
                active_only=True
            )
            assert exists, (
                f"Active label '{code}' should be valid but was rejected"
            )
        
        # Deprecated codes should be invalid when active_only=True
        for code in deprecated_codes:
            exists = EntityClassService.validate_label_exists(
                project.entity_classes, 
                code, 
                active_only=True
            )
            assert not exists, (
                f"Deprecated label '{code}' should be invalid when active_only=True"
            )
    
    @settings(max_examples=100)
    @given(project=project_with_entity_classes(min_classes=1, max_classes=5))
    def test_property_12_invalid_labels_rejected(
        self,
        project: Project,
    ):
        """
        Property 12: Entity label validation (invalid labels)
        
        For any label not in the project schema, validation should fail.
        
        Validates: Requirements 3.5
        """
        all_codes = {ec.code for ec in project.entity_classes}
        
        # Generate some invalid labels
        invalid_labels = ["INVALID_LABEL", "NOTEXIST", "FAKE123"]
        
        for label in invalid_labels:
            if label not in all_codes:  # Make sure it's actually invalid
                exists = EntityClassService.validate_label_exists(
                    project.entity_classes, 
                    label, 
                    active_only=False
                )
                assert not exists, (
                    f"Invalid label '{label}' should not exist in project schema"
                )
    
    @settings(max_examples=100)
    @given(project=project_with_entity_classes(min_classes=2, max_classes=10))
    def test_property_12_batch_validation_returns_invalid_labels(
        self,
        project: Project,
    ):
        """
        Property 12: Entity label validation (batch validation)
        
        For any set of labels, validate_annotations_labels should return
        exactly the labels that don't exist in the project schema.
        
        Validates: Requirements 3.5
        """
        all_codes = {ec.code for ec in project.entity_classes}
        
        # Create a mix of valid and invalid labels
        valid_subset = set(list(all_codes)[:2])  # Take first 2 valid codes
        invalid_labels = {"INVALID1", "NOTEXIST2"}
        
        # Ensure invalid labels are actually invalid
        invalid_labels = {l for l in invalid_labels if l not in all_codes}
        assume(len(invalid_labels) > 0)
        
        test_labels = valid_subset | invalid_labels
        
        # Batch validation
        result = EntityClassService.validate_annotations_labels(
            project.entity_classes,
            test_labels
        )
        
        # Result should contain exactly the invalid labels
        assert set(result) == invalid_labels, (
            f"Expected invalid labels {invalid_labels}, got {set(result)}"
        )
    
    @settings(max_examples=100)
    @given(project=project_with_entity_classes(min_classes=1, max_classes=10))
    def test_property_12_all_valid_labels_returns_empty(
        self,
        project: Project,
    ):
        """
        Property 12: Entity label validation (all valid)
        
        When all labels are valid, validate_annotations_labels should 
        return an empty list.
        
        Validates: Requirements 3.5
        """
        all_codes = {ec.code for ec in project.entity_classes}
        
        # Use only valid labels
        result = EntityClassService.validate_annotations_labels(
            project.entity_classes,
            all_codes
        )
        
        assert result == [], (
            f"Expected empty list for all valid labels, got {result}"
        )
    
    @settings(max_examples=100)
    @given(project=project_with_entity_classes(min_classes=1, max_classes=10))
    def test_property_12_get_active_codes_excludes_deprecated(
        self,
        project: Project,
    ):
        """
        Property 12: Entity label validation (active codes retrieval)
        
        get_active_codes should return only codes from active entity classes,
        excluding deprecated ones.
        
        Validates: Requirements 3.5
        """
        active_codes = EntityClassService.get_active_codes(project.entity_classes)
        
        # Verify all returned codes are from active entity classes
        for code in active_codes:
            ec = EntityClassService.find_by_code(project.entity_classes, code)
            assert ec is not None, f"Code '{code}' not found in entity classes"
            assert ec.state == EntityState.ACTIVE, (
                f"Code '{code}' is deprecated but was returned by get_active_codes"
            )
        
        # Verify no active codes are missing
        expected_active = {
            ec.code for ec in project.entity_classes 
            if ec.state == EntityState.ACTIVE
        }
        assert active_codes == expected_active, (
            f"Active codes mismatch. Expected {expected_active}, got {active_codes}"
        )
    
    @settings(max_examples=100)
    @given(project=project_with_entity_classes(min_classes=1, max_classes=5))
    def test_property_12_empty_labels_set_returns_empty(
        self,
        project: Project,
    ):
        """
        Property 12: Entity label validation (empty input)
        
        When validating an empty set of labels, should return empty list.
        
        Validates: Requirements 3.5
        """
        result = EntityClassService.validate_annotations_labels(
            project.entity_classes,
            set()
        )
        
        assert result == [], (
            f"Expected empty list for empty input, got {result}"
        )
    
    @settings(max_examples=100)
    @given(
        entity_classes=unique_entity_classes(min_size=3, max_size=5),
    )
    def test_property_12_find_by_code_returns_correct_entity(
        self,
        entity_classes: list[EntityClass],
    ):
        """
        Property 12: Entity label validation (find by code)
        
        For any entity class in the list, find_by_code should return
        the exact same entity class.
        
        Validates: Requirements 3.5
        """
        for ec in entity_classes:
            found = EntityClassService.find_by_code(entity_classes, ec.code)
            
            assert found is not None, (
                f"Entity class with code '{ec.code}' not found"
            )
            assert found.code == ec.code, (
                f"Found entity class has wrong code. Expected '{ec.code}', got '{found.code}'"
            )
            assert found.label == ec.label, (
                f"Found entity class has wrong label. Expected '{ec.label}', got '{found.label}'"
            )
            assert found.state == ec.state, (
                f"Found entity class has wrong state. Expected '{ec.state}', got '{found.state}'"
            )
