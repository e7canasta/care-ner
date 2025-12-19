"""
Property-based tests for dataset line indexing consistency.

Feature: ner-backoffice-api, Property 7: Line indexing consistency
Validates: Requirements 2.5
"""

import pytest
from hypothesis import given, strategies as st, settings, assume

from care.ner.server.domain.aggregates.dataset import Dataset
from care.ner.server.domain.value_objects import DatasetId, DatasetState
from care.ner.server.domain.exceptions import ValidationError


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


@st.composite
def dataset_with_sentences(draw, min_sentences=1, max_sentences=20):
    """Generate a dataset with a known list of sentences."""
    name = draw(valid_dataset_name())
    sentences = draw(valid_sentence_list(min_size=min_sentences, max_size=max_sentences))
    
    # Clean sentences (as Dataset does)
    cleaned = [s.strip() for s in sentences if s.strip()]
    assume(len(cleaned) >= min_sentences)
    
    dataset = Dataset(
        id=DatasetId.generate(),
        name=name,
        state=DatasetState.MUTABLE,
        sentences=cleaned
    )
    return dataset, cleaned


# ============================================================
# Property Tests
# ============================================================

class TestDatasetLineIndexingProperties:
    """
    Property-based tests for dataset line indexing consistency.
    
    Feature: ner-backoffice-api, Property 7: Line indexing consistency
    """
    
    @settings(max_examples=100)
    @given(data=dataset_with_sentences(min_sentences=1, max_sentences=20))
    def test_property_7_one_indexed_retrieval(
        self,
        data: tuple[Dataset, list[str]],
    ):
        """
        Property 7: Line indexing consistency (1-indexed retrieval)
        
        For any valid line index (1-based), the system should return 
        the correct sentence at that position.
        
        Validates: Requirements 2.5
        """
        dataset, expected_sentences = data
        
        # Assert: Each sentence is retrievable at its 1-indexed position
        for i, expected in enumerate(expected_sentences, start=1):
            actual = dataset.get_sentence(i)
            assert actual == expected, (
                f"Line {i} mismatch. Expected '{expected}', got '{actual}'"
            )
    
    @settings(max_examples=100)
    @given(data=dataset_with_sentences(min_sentences=1, max_sentences=20))
    def test_property_7_first_line_is_one(
        self,
        data: tuple[Dataset, list[str]],
    ):
        """
        Property 7: Line indexing consistency (first line is 1)
        
        For any non-empty dataset, line 1 should return the first sentence.
        
        Validates: Requirements 2.5
        """
        dataset, expected_sentences = data
        
        # Assert: Line 1 returns the first sentence
        first_sentence = dataset.get_sentence(1)
        assert first_sentence == expected_sentences[0], (
            f"Line 1 should be first sentence. "
            f"Expected '{expected_sentences[0]}', got '{first_sentence}'"
        )
    
    @settings(max_examples=100)
    @given(data=dataset_with_sentences(min_sentences=1, max_sentences=20))
    def test_property_7_last_line_equals_count(
        self,
        data: tuple[Dataset, list[str]],
    ):
        """
        Property 7: Line indexing consistency (last line equals count)
        
        For any dataset, the last valid line number equals the total count.
        
        Validates: Requirements 2.5
        """
        dataset, expected_sentences = data
        
        last_line = len(expected_sentences)
        
        # Assert: Last line returns the last sentence
        last_sentence = dataset.get_sentence(last_line)
        assert last_sentence == expected_sentences[-1], (
            f"Line {last_line} should be last sentence. "
            f"Expected '{expected_sentences[-1]}', got '{last_sentence}'"
        )
        
        # Assert: lines_count property matches
        assert dataset.lines_count == last_line
    
    @settings(max_examples=100)
    @given(data=dataset_with_sentences(min_sentences=1, max_sentences=10))
    def test_property_7_zero_index_rejected(
        self,
        data: tuple[Dataset, list[str]],
    ):
        """
        Property 7: Line indexing consistency (zero index rejected)
        
        For any dataset, line 0 should be rejected as invalid 
        (1-indexed means first valid index is 1).
        
        Validates: Requirements 2.5
        """
        dataset, _ = data
        
        # Act & Assert - Line 0 should raise ValidationError
        with pytest.raises(ValidationError) as exc_info:
            dataset.get_sentence(0)
        
        # Assert: Error indicates invalid line number
        assert "positive" in str(exc_info.value).lower() or "0" in str(exc_info.value)
    
    @settings(max_examples=100)
    @given(data=dataset_with_sentences(min_sentences=1, max_sentences=10))
    def test_property_7_negative_index_rejected(
        self,
        data: tuple[Dataset, list[str]],
    ):
        """
        Property 7: Line indexing consistency (negative index rejected)
        
        For any dataset, negative line numbers should be rejected.
        
        Validates: Requirements 2.5
        """
        dataset, _ = data
        
        # Act & Assert - Negative indices should raise ValidationError
        with pytest.raises(ValidationError):
            dataset.get_sentence(-1)
        
        with pytest.raises(ValidationError):
            dataset.get_sentence(-100)
    
    @settings(max_examples=100)
    @given(data=dataset_with_sentences(min_sentences=1, max_sentences=10))
    def test_property_7_out_of_bounds_rejected(
        self,
        data: tuple[Dataset, list[str]],
    ):
        """
        Property 7: Line indexing consistency (out of bounds rejected)
        
        For any dataset, line numbers exceeding the count should be rejected.
        
        Validates: Requirements 2.5
        """
        dataset, expected_sentences = data
        count = len(expected_sentences)
        
        # Act & Assert - Line beyond count should raise ValidationError
        with pytest.raises(ValidationError) as exc_info:
            dataset.get_sentence(count + 1)
        
        # Assert: Error indicates out of bounds
        assert "out of bounds" in str(exc_info.value).lower()
    
    @settings(max_examples=100)
    @given(
        name=valid_dataset_name(),
        batch1=valid_sentence_list(min_size=1, max_size=5),
        batch2=valid_sentence_list(min_size=1, max_size=5)
    )
    def test_property_7_indexing_stable_after_append(
        self,
        name: str,
        batch1: list[str],
        batch2: list[str],
    ):
        """
        Property 7: Line indexing consistency (stable after append)
        
        For any dataset, line indices should remain stable after 
        appending new sentences - existing sentences keep their indices.
        
        Validates: Requirements 2.5
        """
        # Arrange - Create dataset with initial sentences
        cleaned_batch1 = [s.strip() for s in batch1 if s.strip()]
        assume(len(cleaned_batch1) > 0)
        
        dataset = Dataset(
            id=DatasetId.generate(),
            name=name,
            state=DatasetState.MUTABLE,
            sentences=cleaned_batch1
        )
        
        # Capture indices before append
        indices_before = {
            i: dataset.get_sentence(i) 
            for i in range(1, len(cleaned_batch1) + 1)
        }
        
        # Act - Append more sentences
        dataset.append_sentences(batch2)
        
        # Assert: Original indices unchanged
        for line_num, expected in indices_before.items():
            actual = dataset.get_sentence(line_num)
            assert actual == expected, (
                f"Line {line_num} changed after append. "
                f"Expected '{expected}', got '{actual}'"
            )
    
    @settings(max_examples=100)
    @given(data=dataset_with_sentences(min_sentences=2, max_sentences=20))
    def test_property_7_iter_sentences_matches_get_sentence(
        self,
        data: tuple[Dataset, list[str]],
    ):
        """
        Property 7: Line indexing consistency (iterator matches getter)
        
        For any dataset, iterating over sentences should yield the same 
        results as calling get_sentence for each line number.
        
        Validates: Requirements 2.5
        """
        dataset, _ = data
        
        # Collect results from iterator
        iter_results = list(dataset.iter_sentences())
        
        # Assert: Iterator yields (line_number, sentence) tuples
        for line_num, sentence in iter_results:
            expected = dataset.get_sentence(line_num)
            assert sentence == expected, (
                f"Iterator mismatch at line {line_num}. "
                f"Iterator gave '{sentence}', get_sentence gave '{expected}'"
            )
        
        # Assert: Iterator covers all lines
        assert len(iter_results) == dataset.lines_count
    
    @settings(max_examples=100)
    @given(data=dataset_with_sentences(min_sentences=3, max_sentences=20))
    def test_property_7_get_sentences_range_consistency(
        self,
        data: tuple[Dataset, list[str]],
    ):
        """
        Property 7: Line indexing consistency (range query consistency)
        
        For any dataset, get_sentences_range should return sentences 
        that match individual get_sentence calls.
        
        Validates: Requirements 2.5
        """
        dataset, expected_sentences = data
        count = len(expected_sentences)
        
        # Test various ranges
        start = 1
        end = min(count, 5)
        
        range_results = dataset.get_sentences_range(start, end)
        
        # Assert: Each result matches get_sentence
        for line_num, sentence in range_results:
            expected = dataset.get_sentence(line_num)
            assert sentence == expected, (
                f"Range query mismatch at line {line_num}"
            )
        
        # Assert: Range includes expected lines
        expected_lines = set(range(start, end + 1))
        actual_lines = {line_num for line_num, _ in range_results}
        assert actual_lines == expected_lines

