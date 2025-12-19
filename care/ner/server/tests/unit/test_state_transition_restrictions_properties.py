"""
Property-based tests for state transition restrictions.

Feature: ner-backoffice-api, Property 4: State transition restrictions
Validates: Requirements 1.4

Requirements:
- 1.4: WHEN a project transitions to active state THEN the system SHALL 
       allow only adding new entity classes (edit and delete should be rejected)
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
    "PER",
    "ORG",
    "LOC",
    "DATE",
    "TIME",
    "MONEY",
    "PERCENT",
    "MISC",
    "GPE",
    "FAC",
    "PRODUCT",
    "EVENT",
    "WORK_OF_ART",
    "LAW",
    "LANGUAGE",
    "NORP",
    "QUANTITY",
    "ORDINAL",
    "CARDINAL",
    "EMAIL",
    "URL",
    "PHONE",
    "DISEASE",
    "DRUG",
    "SYMPTOM",
    "TREATMENT",
    "ANATOMY",
    "GENE",
    "PROTEIN",
]

# Pre-defined colors for faster generation
VALID_COLORS = [
    "#FF5733",
    "#33FF57",
    "#3357FF",
    "#FF33F5",
    "#F5FF33",
    "#33FFF5",
    "#FF3333",
    "#33FF33",
    "#3333FF",
    "#FFFF33",
]

# Pre-defined labels for faster generation
VALID_LABELS = [
    "Person",
    "Organization",
    "Location",
    "Date",
    "Time",
    "Money",
    "Percent",
    "Miscellaneous",
    "Geo-Political Entity",
    "Facility",
    "Product",
    "Event",
    "Work of Art",
    "Law",
    "Language",
]


@st.composite
def project_in_active_state(draw):
    """Generate a Project in active state with some entity classes."""
    project_id = ProjectId.generate()
    name = draw(st.text(min_size=1, max_size=50).filter(lambda x: x.strip()))

    # Generate 1-5 unique entity classes (need at least 1 to activate)
    num_classes = draw(st.integers(min_value=1, max_value=5))
    codes = draw(st.permutations(VALID_CODES).map(lambda x: list(x)[:num_classes]))

    entity_classes = []
    for code in codes:
        label = draw(st.sampled_from(VALID_LABELS))
        color = draw(st.sampled_from(VALID_COLORS))
        entity_classes.append(
            EntityClass(code=code, label=label, color=color, state=EntityState.ACTIVE)
        )

    # Create project in draft state first
    project = Project(
        id=project_id,
        name=name,
        state=ProjectState.DRAFT,
        entity_classes=entity_classes,
    )

    # Transition to active state
    project.activate()

    return project


# ============================================================
# Property Tests
# ============================================================


class TestStateTransitionRestrictionsProperties:
    """
    Property-based tests for state transition restrictions.

    Feature: ner-backoffice-api, Property 4: State transition restrictions
    Validates: Requirements 1.4
    """

    # --------------------------------------------------------
    # Active State - ADD is allowed (Requirement 1.4)
    # --------------------------------------------------------

    @settings(max_examples=100)
    @given(project=project_in_active_state())
    def test_property_4_active_allows_add_entity_class(self, project: Project):
        """
        Property 4: Active state allows adding entity classes

        For any project in active state, adding a new entity class with a
        unique code should succeed.

        Validates: Requirements 1.4
        """
        # Get existing codes to avoid duplicates
        existing_codes = {ec.code for ec in project.entity_classes}
        available_codes = [c for c in VALID_CODES if c not in existing_codes]
        assume(len(available_codes) > 0)

        # Create a new entity class with unique code
        new_code = available_codes[0]
        new_entity = EntityClass(
            code=new_code, label="Test Label", color="#AABBCC", state=EntityState.ACTIVE
        )

        original_count = len(project.entity_classes)

        # Act - should succeed in active state
        project.add_entity_class(new_entity)

        # Assert
        assert len(project.entity_classes) == original_count + 1
        assert any(ec.code == new_code for ec in project.entity_classes)

    # --------------------------------------------------------
    # Active State - EDIT is rejected (Requirement 1.4)
    # --------------------------------------------------------

    @settings(max_examples=100)
    @given(project=project_in_active_state())
    def test_property_4_active_rejects_update_entity_class(self, project: Project):
        """
        Property 4: Active state rejects updating entity classes

        For any project in active state with at least one entity class,
        attempting to update an entity class should raise InvalidStateTransition.

        Validates: Requirements 1.4
        """
        assume(len(project.entity_classes) > 0)

        existing_ec = project.entity_classes[0]
        updated_ec = EntityClass(
            code=existing_ec.code,
            label="Updated Label",
            color="#DDEEFF",
            state=EntityState.ACTIVE,
        )

        original_classes = list(project.entity_classes)

        # Act & Assert - should raise InvalidStateTransition
        with pytest.raises(InvalidStateTransition) as exc_info:
            project.update_entity_class(existing_ec.code, updated_ec)

        # Verify exception details
        assert "active" in str(exc_info.value).lower()

        # Verify entity classes unchanged
        assert project.entity_classes == original_classes

    # --------------------------------------------------------
    # Active State - DELETE is rejected (Requirement 1.4)
    # --------------------------------------------------------

    @settings(max_examples=100)
    @given(project=project_in_active_state())
    def test_property_4_active_rejects_remove_entity_class(self, project: Project):
        """
        Property 4: Active state rejects removing entity classes

        For any project in active state with at least one entity class,
        attempting to remove an entity class should raise InvalidStateTransition.

        Validates: Requirements 1.4
        """
        assume(len(project.entity_classes) > 0)

        code_to_remove = project.entity_classes[0].code
        original_classes = list(project.entity_classes)

        # Act & Assert - should raise InvalidStateTransition
        with pytest.raises(InvalidStateTransition) as exc_info:
            project.remove_entity_class(code_to_remove)

        # Verify exception details
        assert "active" in str(exc_info.value).lower()

        # Verify entity classes unchanged
        assert project.entity_classes == original_classes

    # --------------------------------------------------------
    # Active State - DEPRECATE is allowed (soft-delete alternative)
    # --------------------------------------------------------

    @settings(max_examples=100)
    @given(project=project_in_active_state())
    def test_property_4_active_allows_deprecate_entity_class(self, project: Project):
        """
        Property 4: Active state allows deprecating entity classes

        For any project in active state with at least one active entity class,
        deprecating (soft-delete) should succeed as an alternative to hard delete.

        Note: This is allowed because deprecation is append-only (adds state change)
        rather than destructive modification.

        Validates: Requirements 1.4
        """
        # Find an active entity class to deprecate
        active_classes = [
            ec for ec in project.entity_classes if ec.state == EntityState.ACTIVE
        ]
        assume(len(active_classes) > 0)

        code_to_deprecate = active_classes[0].code

        # Act - should succeed in active state
        project.deprecate_entity_class(code_to_deprecate)

        # Assert - entity class should now be deprecated
        deprecated_ec = project.get_entity_class(code_to_deprecate)
        assert deprecated_ec is not None
        assert deprecated_ec.state == EntityState.DEPRECATED
