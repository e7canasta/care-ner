"""
Property-based tests for entity offset validation.

Feature: ner-backoffice-api, Property 9: Entity offset validation
Validates: Requirements 3.2
"""

import pytest
from hypothesis import given, strategies as st, settings, assume

from care.ner.server.domain.value_objects import EntityTuple
from care.ner.server.domain.exceptions import ValidationError


# ============================================================
# Hypothesis Strategies
# ============================================================

@st.composite
def valid_text(draw, min_size=1, max_size=200):
    """
    Generate valid non-empty text for entity annotation.
    
    Excludes problematic characters and ensures non-empty after strip.
    """
    text = draw(st.text(
        alphabet=st.characters(
            blacklist_categories=('Cs',),  # Surrogate characters
            min_codepoint=32,  # Printable characters
            max_codepoint=126  # ASCII printable range for simplicity
        ),
        min_size=min_size,
        max_size=max_size
    ).filter(lambda x: len(x.strip()) >= min_size))
    return text


@st.composite
def valid_entity_offsets_for_text(draw, text: str):
    """
    Generate valid entity offsets for a given text.
    
    Ensures:
    - start >= 0
    - end > start
    - start < len(text)
    - end <= len(text)
    """
    text_len = len(text)
    assume(text_len >= 1)
    
    # Generate valid start (0 to text_len - 1)
    start = draw(st.integers(min_value=0, max_value=text_len - 1))
    
    # Generate valid end (start + 1 to text_len)
    end = draw(st.integers(min_value=start + 1, max_value=text_len))
    
    return start, end


@st.composite
def valid_label(draw):
    """Generate a valid entity label."""
    return draw(st.text(
        alphabet=st.characters(
            whitelist_categories=('Lu', 'Ll', 'Nd'),  # Letters and digits
            min_codepoint=65,
            max_codepoint=90
        ),
        min_size=2,
        max_size=10
    ).filter(lambda x: x.strip()))


@st.composite
def valid_entity_tuple_for_text(draw, text: str):
    """Generate a valid EntityTuple for a given text."""
    start, end = draw(valid_entity_offsets_for_text(text))
    label = draw(valid_label())
    return EntityTuple(start=start, end=end, label=label)


# ============================================================
# Property Tests
# ============================================================

class TestEntityOffsetValidationProperties:
    """
    Property-based tests for entity offset validation.
    
    Feature: ner-backoffice-api, Property 9: Entity offset validation
    """
    
    @settings(max_examples=100)
    @given(
        text=valid_text(min_size=1, max_size=100),
        label=valid_label()
    )
    def test_property_9_valid_offsets_within_text_bounds(
        self,
        text: str,
        label: str,
    ):
        """
        Property 9: Entity offset validation
        
        For any entity added to an annotation, the character offsets 
        should be within the bounds of the sentence text and end 
        should be greater than start.
        
        Validates: Requirements 3.2
        """
        assume(len(text) >= 1)
        
        # Generate valid offsets within text bounds
        text_len = len(text)
        
        # Test multiple valid offset combinations
        for start in range(min(text_len, 5)):  # Test first few positions
            for end in range(start + 1, min(text_len + 1, start + 6)):  # Test a few end positions
                entity = EntityTuple(start=start, end=end, label=label)
                
                # Should not raise - offsets are valid
                entity.validate_against_text(text)
                
                # Extracted text should match the slice
                extracted = entity.extract_text(text)
                assert extracted == text[start:end], (
                    f"Extracted text mismatch. "
                    f"Expected '{text[start:end]}', got '{extracted}'"
                )
    
    @settings(max_examples=100)
    @given(
        text=valid_text(min_size=2, max_size=100),
    )
    def test_property_9_start_exceeding_text_length_rejected(
        self,
        text: str,
    ):
        """
        Property 9: Entity offset validation (start out of bounds)
        
        For any entity with start offset >= text length, validation 
        against the text should fail.
        
        Validates: Requirements 3.2
        """
        text_len = len(text)
        
        # Create entity with start >= text length
        invalid_start = text_len  # Exactly at length (invalid)
        invalid_end = invalid_start + 1
        
        entity = EntityTuple(start=invalid_start, end=invalid_end, label="PER")
        
        with pytest.raises(ValidationError) as exc_info:
            entity.validate_against_text(text)
        
        assert "exceeds text length" in str(exc_info.value).lower() or \
               "start" in str(exc_info.value).lower(), (
            f"Expected error about start offset, got: {exc_info.value}"
        )
    
    @settings(max_examples=100)
    @given(
        text=valid_text(min_size=2, max_size=100),
    )
    def test_property_9_end_exceeding_text_length_rejected(
        self,
        text: str,
    ):
        """
        Property 9: Entity offset validation (end out of bounds)
        
        For any entity with end offset > text length, validation 
        against the text should fail.
        
        Validates: Requirements 3.2
        """
        text_len = len(text)
        
        # Create entity with valid start but end > text length
        valid_start = 0
        invalid_end = text_len + 1  # One past the end (invalid)
        
        entity = EntityTuple(start=valid_start, end=invalid_end, label="PER")
        
        with pytest.raises(ValidationError) as exc_info:
            entity.validate_against_text(text)
        
        assert "exceeds text length" in str(exc_info.value).lower() or \
               "end" in str(exc_info.value).lower(), (
            f"Expected error about end offset, got: {exc_info.value}"
        )
    
    @settings(max_examples=100)
    @given(
        negative_start=st.integers(min_value=-1000, max_value=-1),
        end=st.integers(min_value=1, max_value=100),
        label=valid_label()
    )
    def test_property_9_negative_start_rejected(
        self,
        negative_start: int,
        end: int,
        label: str,
    ):
        """
        Property 9: Entity offset validation (negative start)
        
        For any entity with negative start offset, creation should fail.
        
        Validates: Requirements 3.2
        """
        with pytest.raises(ValidationError) as exc_info:
            EntityTuple(start=negative_start, end=end, label=label)
        
        assert "negative" in str(exc_info.value).lower(), (
            f"Expected error about negative offset, got: {exc_info.value}"
        )
    
    @settings(max_examples=100)
    @given(
        start=st.integers(min_value=0, max_value=100),
        label=valid_label()
    )
    def test_property_9_end_not_greater_than_start_rejected(
        self,
        start: int,
        label: str,
    ):
        """
        Property 9: Entity offset validation (end <= start)
        
        For any entity where end is not greater than start, creation 
        should fail.
        
        Validates: Requirements 3.2
        """
        # Test end == start
        with pytest.raises(ValidationError) as exc_info:
            EntityTuple(start=start, end=start, label=label)
        
        assert "greater than start" in str(exc_info.value).lower(), (
            f"Expected error about end > start, got: {exc_info.value}"
        )
        
        # Test end < start (if start > 0)
        if start > 0:
            with pytest.raises(ValidationError) as exc_info:
                EntityTuple(start=start, end=start - 1, label=label)
            
            assert "greater than start" in str(exc_info.value).lower(), (
                f"Expected error about end > start, got: {exc_info.value}"
            )
    
    @settings(max_examples=100)
    @given(
        text=valid_text(min_size=5, max_size=100),
    )
    def test_property_9_boundary_offsets_valid(
        self,
        text: str,
    ):
        """
        Property 9: Entity offset validation (boundary cases)
        
        For any text, entities at exact boundaries (start=0, end=len) 
        should be valid.
        
        Validates: Requirements 3.2
        """
        text_len = len(text)
        
        # Entity spanning entire text
        full_entity = EntityTuple(start=0, end=text_len, label="FULL")
        full_entity.validate_against_text(text)
        assert full_entity.extract_text(text) == text
        
        # Entity at start (first character)
        start_entity = EntityTuple(start=0, end=1, label="START")
        start_entity.validate_against_text(text)
        assert start_entity.extract_text(text) == text[0]
        
        # Entity at end (last character)
        end_entity = EntityTuple(start=text_len - 1, end=text_len, label="END")
        end_entity.validate_against_text(text)
        assert end_entity.extract_text(text) == text[-1]
    
    @settings(max_examples=100)
    @given(
        text=valid_text(min_size=10, max_size=100),
    )
    def test_property_9_extracted_text_matches_offsets(
        self,
        text: str,
    ):
        """
        Property 9: Entity offset validation (extraction consistency)
        
        For any valid entity offsets, the extracted text should exactly 
        match the text slice at those offsets.
        
        Validates: Requirements 3.2
        """
        text_len = len(text)
        
        # Generate random valid offsets
        import random
        for _ in range(5):  # Test 5 random positions
            start = random.randint(0, text_len - 1)
            end = random.randint(start + 1, text_len)
            
            entity = EntityTuple(start=start, end=end, label="TEST")
            extracted = entity.extract_text(text)
            expected = text[start:end]
            
            assert extracted == expected, (
                f"Extraction mismatch at [{start}:{end}]. "
                f"Expected '{expected}', got '{extracted}'"
            )
            
            # Verify length matches
            assert len(extracted) == end - start, (
                f"Extracted length mismatch. "
                f"Expected {end - start}, got {len(extracted)}"
            )
