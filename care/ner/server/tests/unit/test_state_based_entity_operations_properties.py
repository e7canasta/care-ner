"""
Property-based tests for state-based entity class operations.

Feature: ner-backoffice-api, Property 3: State-based entity class operations
Validates: Requirements 1.3, 1.5

Requirements:
- 1.3: WHEN a project is in draft state THEN the system SHALL allow adding, 
       editing, and deleting entity classes
- 1.5: WHEN a project is in archived state THEN the system SHALL prevent 
       any modification to entity classes
"""

import pytest
from hypothesis import given, strategies as st, settings, assume

from care.ner.server.domain.aggregates.project import Project
from care.ner.server.domain.value_objects import (
    ProjectId,
    ProjectState,
    EntityClass,
    EntityState,
)
from care.ner.server.domain.exceptions import InvalidStateTransition


# ============================================================
# Hypothesis Strategies
# ============================================================

# Pre-defined valid entity codes for faster generation
VALID_CODES = [
    "PER", "ORG", "LOC", "DATE", "TIME", "MONEY", "PERCENT", "MISC",
    "GPE", "FAC", "PRODUCT", "EVENT", "WORK_OF_ART", "LAW", "LANGUAGE",
    "NORP", "QUANTITY", "ORDINAL", "CARDINAL", "EMAIL", "URL", "PHONE",
    "DISEASE", "DRUG", "SYMPTOM", "TREATMENT", "ANATOMY", "GENE", "PROTEIN"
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
def valid_entity_class(draw, exclude_codes=None):
    """Generate a valid EntityClass instance, optionally excluding certain codes."""
    exclude_codes = exclude_codes or set()
    available_codes = [c for c in VALID_CODES if c not in exclude_codes]
    assume(len(available_codes) > 0)
    
    code = draw(st.sampled_from(available_codes))
    label = draw(st.sampled_from(VALID_LABELS))
    color = draw(st.sampled_from(VALID_COLORS))
    
    return EntityClass(
        code=code,
        label=label,
        color=color,
        state=EntityState.ACTIVE
    )


@st.composite
def project_in_draft_state(draw):
    """Generate a Project in draft state with some entity classes."""
    project_id = ProjectId.generate()
    name = draw(st.text(min_size=1, max_size=50).filter(lambda x: x.strip()))
    
    # Generate 1-5 unique entity classes
    num_classes = draw(st.integers(min_value=1, max_value=5))
    codes = draw(st.permutations(VALID_CODES).map(lambda x: list(x)[:num_classes]))
    
    entity_classes = []
    for code in codes:
        label = draw(st.sampled_from(VALID_LABELS))
        color = draw(st.sampled_from(VALID_COLORS))
        entity_classes.append(EntityClass(
            code=code,
            label=label,
            color=color,
            state=EntityState.ACTIVE
        ))
    
    return Project(
        id=project_id,
        name=name,
        state=ProjectState.DRAFT,
        entity_classes=entity_classes
    )


@st.composite
def project_in_active_state(draw):
    """Generate a Project in active state with some entity classes."""
    # First create a draft project
    project = draw(project_in_draft_state())
    # Transition to active
    project.activate()
    return project


@st.composite
def project_in_archived_state(draw):
    """Generate a Project in archived state with some entity classes."""
    # First create an active project
    project = draw(project_in_active_state())
    # Transition to archived
    project.archive()
    return project


# ============================================================
# Property Tests
# ============================================================

class TestStateBasedEntityOperationsProperties:
    """
    Property-based tests for state-based entity class operations.
    
    Feature: ner-backoffice-api, Property 3: State-based entity class operations
    Validates: Requirements 1.3, 1.5
    """
    
    # --------------------------------------------------------
    # Draft State Tests (Requirement 1.3)
    # --------------------------------------------------------
    
    @settings(max_examples=100)
    @given(project=project_in_draft_state())
    def test_property_3_draft_allows_add_entity_class(self, project: Project):
        """
        Property 3: Draft state allows adding entity classes
        
        For any project in draft state, adding a new entity class with a 
        unique code should succeed.
        
        Validates: Requirements 1.3
        """
        # Get existing codes to avoid duplicates
        existing_codes = {ec.code for ec in project.entity_classes}
        available_codes = [c for c in VALID_CODES if c not in existing_codes]
        assume(len(available_codes) > 0)
        
        # Create a new entity class with unique code
        new_code = available_codes[0]
        new_entity = EntityClass(
            code=new_code,
            label="Test Label",
            color="#AABBCC",
            state=EntityState.ACTIVE
        )
        
        original_count = len(project.entity_classes)
        
        # Act - should succeed in draft state
        project.add_entity_class(new_entity)
        
        # Assert
        assert len(project.entity_classes) == original_count + 1
        assert any(ec.code == new_code for ec in project.entity_classes)
    
    @settings(max_examples=100)
    @given(project=project_in_draft_state())
    def test_property_3_draft_allows_update_entity_class(self, project: Project):
        """
        Property 3: Draft state allows updating entity classes
        
        For any project in draft state with at least one entity class,
        updating an existing entity class should succeed.
        
        Validates: Requirements 1.3
        """
        assume(len(project.entity_classes) > 0)
        
        # Pick an existing entity class to update
        existing_ec = project.entity_classes[0]
        
        # Create updated version with same code but different label
        updated_ec = EntityClass(
            code=existing_ec.code,
            label="Updated Label",
            color="#DDEEFF",
            state=EntityState.ACTIVE
        )
        
        # Act - should succeed in draft state
        project.update_entity_class(existing_ec.code, updated_ec)
        
        # Assert
        found_ec = project.get_entity_class(existing_ec.code)
        assert found_ec is not None
        assert found_ec.label == "Updated Label"
        assert found_ec.color == "#DDEEFF"
    
    @settings(max_examples=100)
    @given(project=project_in_draft_state())
    def test_property_3_draft_allows_remove_entity_class(self, project: Project):
        """
        Property 3: Draft state allows removing entity classes
        
        For any project in draft state with at least one entity class,
        removing an existing entity class should succeed.
        
        Validates: Requirements 1.3
        """
        assume(len(project.entity_classes) > 0)
        
        # Pick an existing entity class to remove
        code_to_remove = project.entity_classes[0].code
        original_count = len(project.entity_classes)
        
        # Act - should succeed in draft state
        project.remove_entity_class(code_to_remove)
        
        # Assert
        assert len(project.entity_classes) == original_count - 1
        assert not any(ec.code == code_to_remove for ec in project.entity_classes)
    
    # --------------------------------------------------------
    # Archived State Tests (Requirement 1.5)
    # --------------------------------------------------------
    
    @settings(max_examples=100)
    @given(project=project_in_archived_state())
    def test_property_3_archived_rejects_add_entity_class(self, project: Project):
        """
        Property 3: Archived state rejects adding entity classes
        
        For any project in archived state, attempting to add a new entity 
        class should raise InvalidStateTransition.
        
        Validates: Requirements 1.5
        """
        # Get existing codes to create a unique new entity
        existing_codes = {ec.code for ec in project.entity_classes}
        available_codes = [c for c in VALID_CODES if c not in existing_codes]
        assume(len(available_codes) > 0)
        
        new_entity = EntityClass(
            code=available_codes[0],
            label="Test Label",
            color="#AABBCC",
            state=EntityState.ACTIVE
        )
        
        original_classes = list(project.entity_classes)
        
        # Act & Assert - should raise InvalidStateTransition
        with pytest.raises(InvalidStateTransition) as exc_info:
            project.add_entity_class(new_entity)
        
        # Verify exception details
        assert "archived" in str(exc_info.value).lower()
        
        # Verify entity classes unchanged
        assert project.entity_classes == original_classes
    
    @settings(max_examples=100)
    @given(project=project_in_archived_state())
    def test_property_3_archived_rejects_update_entity_class(self, project: Project):
        """
        Property 3: Archived state rejects updating entity classes
        
        For any project in archived state with at least one entity class,
        attempting to update an entity class should raise InvalidStateTransition.
        
        Validates: Requirements 1.5
        """
        assume(len(project.entity_classes) > 0)
        
        existing_ec = project.entity_classes[0]
        updated_ec = EntityClass(
            code=existing_ec.code,
            label="Updated Label",
            color="#DDEEFF",
            state=EntityState.ACTIVE
        )
        
        original_classes = list(project.entity_classes)
        
        # Act & Assert - should raise InvalidStateTransition
        with pytest.raises(InvalidStateTransition) as exc_info:
            project.update_entity_class(existing_ec.code, updated_ec)
        
        # Verify exception details
        assert "archived" in str(exc_info.value).lower()
        
        # Verify entity classes unchanged
        assert project.entity_classes == original_classes
    
    @settings(max_examples=100)
    @given(project=project_in_archived_state())
    def test_property_3_archived_rejects_remove_entity_class(self, project: Project):
        """
        Property 3: Archived state rejects removing entity classes
        
        For any project in archived state with at least one entity class,
        attempting to remove an entity class should raise InvalidStateTransition.
        
        Validates: Requirements 1.5
        """
        assume(len(project.entity_classes) > 0)
        
        code_to_remove = project.entity_classes[0].code
        original_classes = list(project.entity_classes)
        
        # Act & Assert - should raise InvalidStateTransition
        with pytest.raises(InvalidStateTransition) as exc_info:
            project.remove_entity_class(code_to_remove)
        
        # Verify exception details
        assert "archived" in str(exc_info.value).lower()
        
        # Verify entity classes unchanged
        assert project.entity_classes == original_classes
    
    @settings(max_examples=100)
    @given(project=project_in_archived_state())
    def test_property_3_archived_rejects_deprecate_entity_class(self, project: Project):
        """
        Property 3: Archived state rejects deprecating entity classes
        
        For any project in archived state with at least one entity class,
        attempting to deprecate an entity class should raise InvalidStateTransition.
        
        Validates: Requirements 1.5
        """
        assume(len(project.entity_classes) > 0)
        
        code_to_deprecate = project.entity_classes[0].code
        original_classes = list(project.entity_classes)
        
        # Act & Assert - should raise InvalidStateTransition
        with pytest.raises(InvalidStateTransition) as exc_info:
            project.deprecate_entity_class(code_to_deprecate)
        
        # Verify exception details
        assert "archived" in str(exc_info.value).lower()
        
        # Verify entity classes unchanged
        assert project.entity_classes == original_classes
