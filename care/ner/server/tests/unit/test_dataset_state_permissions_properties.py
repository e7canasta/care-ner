"""
Property-based tests for dataset state permissions.

Feature: ner-backoffice-api, Property 6: Dataset state permissions
Validates: Requirements 2.3, 2.4
"""

import pytest
from hypothesis import given, strategies as st, settings

from care.ner.server.domain.aggregates.dataset import Dataset
from care.ner.server.domain.value_objects import DatasetId, DatasetState
from care.ner.server.domain.exceptions import InvalidStateTransition


# ============================================================
# Hypothesis Strategies
# ============================================================

@st.composite
def valid_sentence(draw):
    """
    Generate a valid non-empty sentence.
    
    Excludes line-breaking characters and ensures non-empty after strip.
    """
    text = draw(st.text(
        alphabet=st.characters(
            blacklist_characters='\r\n\v\f\x1c\x1d\x1e\x1f\x85\u2028\u2029',
            blacklist_categories=('Cs',)  # Surrogate characters
        ),
        min_size=1,
        max_size=200
    ).filter(lambda x: x.strip()))
    return text


@st.composite
def valid_sentence_list(draw, min_size=1, max_size=20):
    """Generate a list of valid sentences."""
    return draw(st.lists(
        valid_sentence(),
        min_size=min_size,
        max_size=max_size
    ))


@st.composite
def valid_dataset_name(draw):
    """Generate a valid dataset name."""
    return draw(st.text(min_size=1, max_size=50).filter(lambda x: x.strip()))


# ============================================================
# Property Tests
# ============================================================

class TestDatasetStatePermissionsProperties:
    """
    Property-based tests for dataset state permissions.
    
    Feature: ner-backoffice-api, Property 6: Dataset state permissions
    """
    
    @settings(max_examples=100)
    @given(
        name=valid_dataset_name(),
        initial_sentences=valid_sentence_list(min_size=0, max_size=5),
        new_sentences=valid_sentence_list(min_size=1, max_size=5)
    )
    def test_property_6_mutable_state_allows_additions(
        self,
        name: str,
        initial_sentences: list[str],
        new_sentences: list[str],
    ):
        """
        Property 6: Dataset state permissions (mutable allows additions)
        
        For any dataset in mutable state, operations to add sentences 
        should be allowed and succeed.
        
        Validates: Requirements 2.3
        """
        # Arrange - Create mutable dataset
        dataset = Dataset(
            id=DatasetId.generate(),
            name=name,
            state=DatasetState.MUTABLE,
            sentences=[s.strip() for s in initial_sentences if s.strip()]
        )
        
        initial_count = len(dataset.sentences)
        
        # Assert: Dataset is in mutable state
        assert dataset.state == DatasetState.MUTABLE
        
        # Act - Append sentences (should succeed)
        added_count = dataset.append_sentences(new_sentences)
        
        # Assert: Sentences were added successfully
        cleaned_new = [s.strip() for s in new_sentences if s.strip()]
        assert added_count == len(cleaned_new), (
            f"Expected {len(cleaned_new)} sentences added, got {added_count}"
        )
        
        # Assert: Total count increased
        assert len(dataset.sentences) == initial_count + len(cleaned_new), (
            f"Expected {initial_count + len(cleaned_new)} total sentences, "
            f"got {len(dataset.sentences)}"
        )
        
        # Assert: State remains mutable after addition
        assert dataset.state == DatasetState.MUTABLE
    
    @settings(max_examples=100)
    @given(
        name=valid_dataset_name(),
        initial_sentences=valid_sentence_list(min_size=0, max_size=5),
        new_sentence=valid_sentence()
    )
    def test_property_6_mutable_state_allows_single_addition(
        self,
        name: str,
        initial_sentences: list[str],
        new_sentence: str,
    ):
        """
        Property 6: Dataset state permissions (mutable allows single addition)
        
        For any dataset in mutable state, adding a single sentence 
        should be allowed and return the correct line number.
        
        Validates: Requirements 2.3
        """
        # Arrange - Create mutable dataset
        dataset = Dataset(
            id=DatasetId.generate(),
            name=name,
            state=DatasetState.MUTABLE,
            sentences=[s.strip() for s in initial_sentences if s.strip()]
        )
        
        initial_count = len(dataset.sentences)
        expected_line = initial_count + 1
        
        # Act - Append single sentence (should succeed)
        line_number = dataset.append_sentence(new_sentence)
        
        # Assert: Correct line number returned
        assert line_number == expected_line, (
            f"Expected line number {expected_line}, got {line_number}"
        )
        
        # Assert: Sentence is retrievable
        assert dataset.get_sentence(line_number) == new_sentence.strip()
    
    @settings(max_examples=100)
    @given(
        name=valid_dataset_name(),
        initial_sentences=valid_sentence_list(min_size=0, max_size=5),
        new_sentences=valid_sentence_list(min_size=1, max_size=5)
    )
    def test_property_6_frozen_state_rejects_batch_additions(
        self,
        name: str,
        initial_sentences: list[str],
        new_sentences: list[str],
    ):
        """
        Property 6: Dataset state permissions (frozen rejects batch additions)
        
        For any dataset in frozen state, batch append operations 
        should be rejected with InvalidStateTransition.
        
        Validates: Requirements 2.4
        """
        # Arrange - Create and freeze dataset
        cleaned_initial = [s.strip() for s in initial_sentences if s.strip()]
        dataset = Dataset(
            id=DatasetId.generate(),
            name=name,
            state=DatasetState.MUTABLE,
            sentences=cleaned_initial
        )
        dataset.freeze()
        
        # Capture state before attempted modification
        sentences_before = list(dataset.sentences)
        count_before = len(dataset.sentences)
        
        # Assert: Dataset is frozen
        assert dataset.state == DatasetState.FROZEN
        
        # Act & Assert - Append should raise InvalidStateTransition
        with pytest.raises(InvalidStateTransition) as exc_info:
            dataset.append_sentences(new_sentences)
        
        # Assert: Error message indicates frozen state
        assert "frozen" in str(exc_info.value).lower()
        
        # Assert: Sentences unchanged after failed operation
        assert dataset.sentences == sentences_before, (
            "Sentences were modified despite InvalidStateTransition"
        )
        assert len(dataset.sentences) == count_before
    
    @settings(max_examples=100)
    @given(
        name=valid_dataset_name(),
        initial_sentences=valid_sentence_list(min_size=0, max_size=5),
        new_sentence=valid_sentence()
    )
    def test_property_6_frozen_state_rejects_single_addition(
        self,
        name: str,
        initial_sentences: list[str],
        new_sentence: str,
    ):
        """
        Property 6: Dataset state permissions (frozen rejects single addition)
        
        For any dataset in frozen state, single sentence append 
        should be rejected with InvalidStateTransition.
        
        Validates: Requirements 2.4
        """
        # Arrange - Create and freeze dataset
        cleaned_initial = [s.strip() for s in initial_sentences if s.strip()]
        dataset = Dataset(
            id=DatasetId.generate(),
            name=name,
            state=DatasetState.MUTABLE,
            sentences=cleaned_initial
        )
        dataset.freeze()
        
        # Capture state before attempted modification
        sentences_before = list(dataset.sentences)
        
        # Act & Assert - Single append should raise InvalidStateTransition
        with pytest.raises(InvalidStateTransition) as exc_info:
            dataset.append_sentence(new_sentence)
        
        # Assert: Error indicates frozen state
        assert "frozen" in str(exc_info.value).lower()
        
        # Assert: Sentences unchanged
        assert dataset.sentences == sentences_before
    
    @settings(max_examples=100)
    @given(
        name=valid_dataset_name(),
        initial_sentences=valid_sentence_list(min_size=0, max_size=5)
    )
    def test_property_6_freeze_transition_is_one_way(
        self,
        name: str,
        initial_sentences: list[str],
    ):
        """
        Property 6: Dataset state permissions (freeze is irreversible)
        
        For any dataset, once frozen, the state cannot be changed back 
        to mutable, and attempting to freeze again should raise an error.
        
        Validates: Requirements 2.4
        """
        # Arrange - Create mutable dataset
        cleaned_initial = [s.strip() for s in initial_sentences if s.strip()]
        dataset = Dataset(
            id=DatasetId.generate(),
            name=name,
            state=DatasetState.MUTABLE,
            sentences=cleaned_initial
        )
        
        # Act - Freeze the dataset
        dataset.freeze()
        
        # Assert: State is now frozen
        assert dataset.state == DatasetState.FROZEN
        
        # Act & Assert - Attempting to freeze again should raise error
        with pytest.raises(InvalidStateTransition) as exc_info:
            dataset.freeze()
        
        # Assert: Error indicates already frozen
        assert "already frozen" in str(exc_info.value).lower()
    
    @settings(max_examples=100)
    @given(
        name=valid_dataset_name(),
        sentences_batch1=valid_sentence_list(min_size=1, max_size=3),
        sentences_batch2=valid_sentence_list(min_size=1, max_size=3),
        sentences_batch3=valid_sentence_list(min_size=1, max_size=3)
    )
    def test_property_6_state_transition_preserves_content(
        self,
        name: str,
        sentences_batch1: list[str],
        sentences_batch2: list[str],
        sentences_batch3: list[str],
    ):
        """
        Property 6: Dataset state permissions (freeze preserves content)
        
        For any dataset, freezing should preserve all existing content 
        exactly as it was before the state transition.
        
        Validates: Requirements 2.4
        """
        # Arrange - Create dataset and add sentences
        dataset = Dataset(
            id=DatasetId.generate(),
            name=name,
            state=DatasetState.MUTABLE,
            sentences=[]
        )
        
        dataset.append_sentences(sentences_batch1)
        dataset.append_sentences(sentences_batch2)
        
        # Capture content before freeze
        content_before_freeze = list(dataset.sentences)
        count_before_freeze = len(dataset.sentences)
        
        # Act - Freeze the dataset
        dataset.freeze()
        
        # Assert: Content is exactly preserved
        assert dataset.sentences == content_before_freeze, (
            "Content was modified during freeze transition"
        )
        assert len(dataset.sentences) == count_before_freeze
        
        # Assert: Each sentence is accessible at same line number
        for i, expected in enumerate(content_before_freeze, start=1):
            actual = dataset.get_sentence(i)
            assert actual == expected, (
                f"Sentence at line {i} changed after freeze. "
                f"Expected '{expected}', got '{actual}'"
            )
        
        # Assert: Subsequent modifications are rejected
        with pytest.raises(InvalidStateTransition):
            dataset.append_sentences(sentences_batch3)

