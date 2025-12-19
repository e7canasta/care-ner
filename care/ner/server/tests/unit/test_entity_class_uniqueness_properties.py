"""
Property-based tests for entity class uniqueness validation.

Feature: ner-backoffice-api, Property 2: Entity class uniqueness validation
Validates: Requirements 1.2
"""

import pytest
from hypothesis import given, strategies as st, settings, assume, HealthCheck

from care.ner.server.domain.value_objects import EntityClass, EntityState
from care.ner.server.domain.services.entity_class_service import EntityClassService
from care.ner.server.domain.exceptions import DuplicateResource


# ============================================================
# Hypothesis Strategies - Optimized for performance
# ============================================================

# Pre-defined valid entity codes for faster generation
VALID_CODES = [
    "PER", "ORG", "LOC", "DATE", "TIME", "MONEY", "PERCENT", "MISC",
    "GPE", "FAC", "PRODUCT", "EVENT", "WORK_OF_ART", "LAW", "LANGUAGE",
    "NORP", "QUANTITY", "ORDINAL", "CARDINAL", "EMAIL", "URL", "PHONE"
]

# Pre-defined colors for faster generation
VALID_COLORS = [
    "#FF5733", "#33FF57", "#3357FF", "#FF33F5", "#F5FF33",
    "#33FFF5", "#FF3333", "#33FF33", "#3333FF", "#FFFF33"
]

# Pre-defined labels for faster generation
VALID_LABELS = [
    "Person", "Organization", "Location", "Date", "Time",
    "Money", "Percent", "Miscellaneous", "Geo-Political Entity",
    "Facility", "Product", "Event", "Work of Art", "Law", "Language"
]


@st.composite
def valid_entity_class(draw, code=None):
    """Generate a valid EntityClass instance with optional fixed code."""
    if code is None:
        code = draw(st.sampled_from(VALID_CODES))
    label = draw(st.sampled_from(VALID_LABELS))
    color = draw(st.sampled_from(VALID_COLORS))
    state = draw(st.sampled_from([EntityState.ACTIVE, EntityState.DEPRECATED]))
    
    return EntityClass(
        code=code,
        label=label,
        color=color,
        state=state
    )


@st.composite
def list_of_unique_entity_classes(draw, min_size=0, max_size=10):
    """Generate a list of entity classes with unique codes."""
    # Limit max_size to available codes
    actual_max = min(max_size, len(VALID_CODES))
    actual_min = min(min_size, actual_max)
    
    num_classes = draw(st.integers(min_value=actual_min, max_value=actual_max))
    
    # Sample unique codes
    codes = draw(st.permutations(VALID_CODES).map(lambda x: list(x)[:num_classes]))
    
    entity_classes = []
    for code in codes:
        label = draw(st.sampled_from(VALID_LABELS))
        color = draw(st.sampled_from(VALID_COLORS))
        state = draw(st.sampled_from([EntityState.ACTIVE, EntityState.DEPRECATED]))
        
        entity_classes.append(EntityClass(
            code=code,
            label=label,
            color=color,
            state=state
        ))
    
    return entity_classes


@st.composite
def list_with_duplicate_codes(draw, min_size=2, max_size=8):
    """
    Generate a list of entity classes that contains at least one duplicate code.
    """
    # Limit max_size to available codes minus 1 (we need room for duplicate)
    actual_max = min(max_size, len(VALID_CODES) - 1)
    actual_min = min(min_size, actual_max)
    
    num_unique = draw(st.integers(min_value=actual_min, max_value=actual_max))
    
    # Sample unique codes
    codes = draw(st.permutations(VALID_CODES).map(lambda x: list(x)[:num_unique]))
    
    entity_classes = []
    for code in codes:
        label = draw(st.sampled_from(VALID_LABELS))
        color = draw(st.sampled_from(VALID_COLORS))
        state = draw(st.sampled_from([EntityState.ACTIVE, EntityState.DEPRECATED]))
        
        entity_classes.append(EntityClass(
            code=code,
            label=label,
            color=color,
            state=state
        ))
    
    # Pick a random existing code to duplicate
    duplicate_code = draw(st.sampled_from(codes))
    
    # Create duplicate with different attributes
    dup_label = draw(st.sampled_from(VALID_LABELS))
    dup_color = draw(st.sampled_from(VALID_COLORS))
    dup_state = draw(st.sampled_from([EntityState.ACTIVE, EntityState.DEPRECATED]))
    
    duplicate_entity = EntityClass(
        code=duplicate_code,
        label=dup_label,
        color=dup_color,
        state=dup_state
    )
    
    # Insert duplicate at random position
    insert_pos = draw(st.integers(min_value=0, max_value=len(entity_classes)))
    entity_classes.insert(insert_pos, duplicate_entity)
    
    return entity_classes


# ============================================================
# Property Tests
# ============================================================

class TestEntityClassUniquenessProperties:
    """
    Property-based tests for entity class uniqueness validation.
    
    Feature: ner-backoffice-api, Property 2: Entity class uniqueness validation
    Validates: Requirements 1.2
    """
    
    @settings(max_examples=100)
    @given(entity_classes=list_of_unique_entity_classes(min_size=0, max_size=10))
    def test_property_2_unique_codes_pass_validation(
        self,
        entity_classes: list[EntityClass]
    ):
        """
        Property 2: Entity class uniqueness validation (positive case)
        
        For any set of entity classes with unique codes, validation should pass
        without raising any exception.
        
        Validates: Requirements 1.2
        """
        # Act & Assert - should not raise
        EntityClassService.validate_uniqueness(entity_classes)
        
        # Additional assertion: verify all codes are indeed unique
        codes = [ec.code for ec in entity_classes]
        assert len(codes) == len(set(codes)), "All codes should be unique"
    
    @settings(max_examples=100)
    @given(entity_classes=list_with_duplicate_codes(min_size=2, max_size=8))
    def test_property_2_duplicate_codes_rejected(
        self,
        entity_classes: list[EntityClass]
    ):
        """
        Property 2: Entity class uniqueness validation (negative case)
        
        For any set of entity classes containing duplicate codes, validation
        should raise DuplicateResource exception.
        
        Validates: Requirements 1.2
        """
        # Act & Assert - should raise DuplicateResource
        with pytest.raises(DuplicateResource) as exc_info:
            EntityClassService.validate_uniqueness(entity_classes)
        
        # Verify exception contains meaningful information
        assert "EntityClass" in str(exc_info.value)
        assert "Duplicate" in str(exc_info.value) or "duplicate" in str(exc_info.value).lower()
    
    @settings(max_examples=100)
    @given(
        existing=list_of_unique_entity_classes(min_size=1, max_size=5),
        new_class=valid_entity_class()
    )
    def test_property_2_can_add_validates_uniqueness(
        self,
        existing: list[EntityClass],
        new_class: EntityClass
    ):
        """
        Property 2: can_add_entity_class validates uniqueness
        
        For any existing list and new entity class, can_add_entity_class should:
        - Pass if the new code doesn't exist in the list
        - Raise DuplicateResource if the code already exists
        
        Validates: Requirements 1.2
        """
        existing_codes = {ec.code for ec in existing}
        
        if new_class.code in existing_codes:
            # Should reject duplicate
            with pytest.raises(DuplicateResource) as exc_info:
                EntityClassService.can_add_entity_class(existing, new_class)
            assert new_class.code in str(exc_info.value)
        else:
            # Should accept unique code
            EntityClassService.can_add_entity_class(existing, new_class)
    
    @settings(max_examples=100)
    @given(entity_classes=list_of_unique_entity_classes(min_size=0, max_size=10))
    def test_property_2_get_active_codes_returns_unique_set(
        self,
        entity_classes: list[EntityClass]
    ):
        """
        Property 2: get_active_codes returns unique set
        
        For any list of entity classes, get_active_codes should return
        a set (inherently unique) of only active entity codes.
        
        Validates: Requirements 1.2
        """
        # Act
        active_codes = EntityClassService.get_active_codes(entity_classes)
        
        # Assert - result is a set (unique by definition)
        assert isinstance(active_codes, set)
        
        # Assert - only contains codes from active entities
        expected_active = {
            ec.code for ec in entity_classes 
            if ec.state == EntityState.ACTIVE
        }
        assert active_codes == expected_active
