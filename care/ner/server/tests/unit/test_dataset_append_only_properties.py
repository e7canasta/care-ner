"""
Property-based tests for dataset append-only behavior.

Feature: ner-backoffice-api, Property 5: Dataset append-only behavior
Validates: Requirements 2.2
"""

import pytest
from hypothesis import given, strategies as st, settings, assume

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
def mutable_dataset_with_sentences(draw):
    """Generate a mutable dataset with some initial sentences."""
    name = draw(st.text(min_size=1, max_size=50).filter(lambda x: x.strip()))
    initial_sentences = draw(valid_sentence_list(min_size=0, max_size=10))
    
    dataset = Dataset(
        id=DatasetId.generate(),
        name=name,
        state=DatasetState.MUTABLE,
        sentences=[s.strip() for s in initial_sentences if s.strip()]
    )
    return dataset


# ============================================================
# Property Tests
# ============================================================

class TestDatasetAppendOnlyProperties:
    """
    Property-based tests for dataset append-only behavior.
    
    Feature: ner-backoffice-api, Property 5: Dataset append-only behavior
    """
    
    @settings(max_examples=100)
    @given(
        dataset=mutable_dataset_with_sentences(),
        new_sentences=valid_sentence_list(min_size=1, max_size=10)
    )
    def test_property_5_append_preserves_existing_sentences(
        self,
        dataset: Dataset,
        new_sentences: list[str],
    ):
        """
        Property 5: Dataset append-only behavior
        
        For any dataset in mutable state, adding sentences should append 
        to the end without modifying existing lines, preserving line numbers.
        
        Validates: Requirements 2.2
        """
        # Arrange - Capture original state
        original_sentences = list(dataset.sentences)
        original_count = len(original_sentences)
        
        # Act - Append new sentences
        added_count = dataset.append_sentences(new_sentences)
        
        # Assert: Original sentences are unchanged
        for i, original in enumerate(original_sentences):
            assert dataset.sentences[i] == original, (
                f"Original sentence at index {i} was modified. "
                f"Expected '{original}', got '{dataset.sentences[i]}'"
            )
        
        # Assert: Line numbers (1-indexed) for original sentences are preserved
        for line_num in range(1, original_count + 1):
            if original_count > 0:
                expected = original_sentences[line_num - 1]
                actual = dataset.get_sentence(line_num)
                assert actual == expected, (
                    f"Line {line_num} changed after append. "
                    f"Expected '{expected}', got '{actual}'"
                )
        
        # Assert: New sentences are appended at the end
        cleaned_new = [s.strip() for s in new_sentences if s.strip()]
        assert added_count == len(cleaned_new), (
            f"Added count mismatch. Expected {len(cleaned_new)}, got {added_count}"
        )
        
        # Assert: Total count is original + new
        assert len(dataset.sentences) == original_count + len(cleaned_new), (
            f"Total count mismatch. Expected {original_count + len(cleaned_new)}, "
            f"got {len(dataset.sentences)}"
        )
        
        # Assert: New sentences appear at correct positions
        for i, new_sent in enumerate(cleaned_new):
            expected_index = original_count + i
            assert dataset.sentences[expected_index] == new_sent, (
                f"New sentence at index {expected_index} incorrect. "
                f"Expected '{new_sent}', got '{dataset.sentences[expected_index]}'"
            )
    
    @settings(max_examples=100)
    @given(
        dataset=mutable_dataset_with_sentences(),
        batch1=valid_sentence_list(min_size=1, max_size=5),
        batch2=valid_sentence_list(min_size=1, max_size=5)
    )
    def test_property_5_multiple_appends_preserve_order(
        self,
        dataset: Dataset,
        batch1: list[str],
        batch2: list[str],
    ):
        """
        Property 5: Dataset append-only behavior (multiple appends)
        
        For any sequence of append operations, all previously added 
        sentences should remain unchanged at their original positions.
        
        Validates: Requirements 2.2
        """
        # Arrange - Capture initial state
        initial_sentences = list(dataset.sentences)
        
        # Act - First append
        dataset.append_sentences(batch1)
        state_after_batch1 = list(dataset.sentences)
        
        # Act - Second append
        dataset.append_sentences(batch2)
        
        # Assert: Initial sentences unchanged after both appends
        for i, original in enumerate(initial_sentences):
            assert dataset.sentences[i] == original, (
                f"Initial sentence at index {i} was modified after multiple appends"
            )
        
        # Assert: Batch1 sentences unchanged after batch2 append
        cleaned_batch1 = [s.strip() for s in batch1 if s.strip()]
        for i, sent in enumerate(cleaned_batch1):
            expected_index = len(initial_sentences) + i
            assert dataset.sentences[expected_index] == sent, (
                f"Batch1 sentence at index {expected_index} was modified after batch2 append"
            )
        
        # Assert: State after batch1 is prefix of final state
        for i, sent in enumerate(state_after_batch1):
            assert dataset.sentences[i] == sent, (
                f"State after batch1 was not preserved as prefix"
            )
    
    @settings(max_examples=100)
    @given(
        dataset=mutable_dataset_with_sentences(),
        new_sentence=valid_sentence()
    )
    def test_property_5_single_append_returns_correct_line_number(
        self,
        dataset: Dataset,
        new_sentence: str,
    ):
        """
        Property 5: Dataset append-only behavior (single append)
        
        For any single sentence append, the returned line number should 
        be the correct 1-indexed position of the new sentence.
        
        Validates: Requirements 2.2
        """
        # Arrange
        original_count = len(dataset.sentences)
        expected_line = original_count + 1
        
        # Act
        actual_line = dataset.append_sentence(new_sentence)
        
        # Assert: Returned line number is correct
        assert actual_line == expected_line, (
            f"Returned line number incorrect. Expected {expected_line}, got {actual_line}"
        )
        
        # Assert: Sentence is retrievable at that line number
        retrieved = dataset.get_sentence(actual_line)
        assert retrieved == new_sentence.strip(), (
            f"Sentence at line {actual_line} incorrect. "
            f"Expected '{new_sentence.strip()}', got '{retrieved}'"
        )
    
    @settings(max_examples=100)
    @given(
        name=st.text(min_size=1, max_size=50).filter(lambda x: x.strip()),
        sentences=valid_sentence_list(min_size=1, max_size=10)
    )
    def test_property_5_frozen_dataset_rejects_append(
        self,
        name: str,
        sentences: list[str],
    ):
        """
        Property 5: Dataset append-only behavior (frozen state)
        
        For any frozen dataset, append operations should be rejected,
        preserving the immutability guarantee.
        
        Validates: Requirements 2.2 (append-only implies no modification when frozen)
        """
        # Arrange - Create and freeze dataset
        dataset = Dataset(
            id=DatasetId.generate(),
            name=name,
            state=DatasetState.MUTABLE,
            sentences=[]
        )
        dataset.freeze()
        
        original_sentences = list(dataset.sentences)
        
        # Act & Assert - Append should raise InvalidStateTransition
        with pytest.raises(InvalidStateTransition):
            dataset.append_sentences(sentences)
        
        # Assert: Sentences unchanged after failed append
        assert dataset.sentences == original_sentences, (
            "Sentences were modified despite InvalidStateTransition"
        )

