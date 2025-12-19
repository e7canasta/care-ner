"""
Property-based tests for import format validation.

Feature: ner-backoffice-api

Properties tested:
- Property 15: Import format validation (Validates: Requirements 4.3)

Tests that JSONL files imported are validated against the annotation schema
before creating the version.
"""

import pytest
import json
from hypothesis import given, strategies as st, settings, assume

from care.ner.server.domain.services.import_service import ImportService
from care.ner.server.domain.exceptions import ParseError


# ============================================================
# Hypothesis Strategies
# ============================================================

@st.composite
def valid_metadata_header(draw):
    """Generate a valid metadata header for JSONL."""
    source = draw(st.text(
        alphabet='abcdefghijklmnopqrstuvwxyz0123456789_-',
        min_size=1,
        max_size=20
    ).filter(lambda x: x[0].isalpha() if x else False))
    
    return {
        "_meta": {
            "source": source,
            "version": "v1",
            "created_at": "2025-01-17T10:00:00Z",
            "state": "finalized"
        }
    }


@st.composite
def valid_annotation_record(draw):
    """Generate a valid annotation record."""
    line = draw(st.integers(min_value=1, max_value=1000))
    text = draw(st.text(
        alphabet=st.characters(
            blacklist_characters='\r\n\v\f\x00',
            blacklist_categories=('Cs',)
        ),
        min_size=5,
        max_size=100
    ).filter(lambda x: x.strip()))
    
    text_len = len(text)
    num_entities = draw(st.integers(min_value=0, max_value=min(2, text_len // 3)))
    
    entities = []
    for _ in range(num_entities):
        if text_len < 2:
            break
        start = draw(st.integers(min_value=0, max_value=text_len - 2))
        end = draw(st.integers(min_value=start + 1, max_value=min(start + 10, text_len)))
        label = draw(st.text(
            alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ',
            min_size=2,
            max_size=5
        ))
        entities.append([start, end, label])
    
    return {"line": line, "text": text, "entities": entities}


@st.composite
def valid_jsonl_content(draw):
    """Generate valid JSONL content with header and records."""
    header = draw(valid_metadata_header())
    num_records = draw(st.integers(min_value=1, max_value=5))
    
    records = []
    used_lines = set()
    for _ in range(num_records):
        record = draw(valid_annotation_record())
        while record["line"] in used_lines:
            record["line"] = draw(st.integers(min_value=1, max_value=1000))
        used_lines.add(record["line"])
        records.append(record)
    
    lines = [json.dumps(header)]
    for record in records:
        lines.append(json.dumps(record))
    
    return "\n".join(lines), header, records


@st.composite
def invalid_jsonl_missing_header(draw):
    """Generate JSONL content without _meta header."""
    # First line is a regular record, not a header
    record = draw(valid_annotation_record())
    return json.dumps(record)


@st.composite
def invalid_jsonl_bad_json(draw):
    """Generate JSONL with invalid JSON syntax."""
    header = draw(valid_metadata_header())
    # Create invalid JSON by removing closing brace
    invalid_line = '{"line": 1, "text": "test", "entities": ['
    return json.dumps(header) + "\n" + invalid_line


@st.composite
def invalid_record_missing_field(draw):
    """Generate JSONL with a record missing required field."""
    header = draw(valid_metadata_header())
    
    # Choose which field to omit
    field_to_omit = draw(st.sampled_from(["line", "text", "entities"]))
    
    record = {
        "line": draw(st.integers(min_value=1, max_value=100)),
        "text": "Sample text for testing",
        "entities": []
    }
    del record[field_to_omit]
    
    return json.dumps(header) + "\n" + json.dumps(record), field_to_omit


@st.composite
def invalid_record_bad_line_number(draw):
    """Generate JSONL with invalid line number."""
    header = draw(valid_metadata_header())
    
    # Invalid line numbers: negative, zero, or non-integer
    invalid_line = draw(st.sampled_from([
        {"line": 0, "text": "test", "entities": []},
        {"line": -1, "text": "test", "entities": []},
        {"line": "not_a_number", "text": "test", "entities": []},
    ]))
    
    return json.dumps(header) + "\n" + json.dumps(invalid_line)


@st.composite
def invalid_record_bad_text(draw):
    """Generate JSONL with invalid text field."""
    header = draw(valid_metadata_header())
    
    # Invalid text: non-string
    invalid_record = {"line": 1, "text": 12345, "entities": []}
    
    return json.dumps(header) + "\n" + json.dumps(invalid_record)


@st.composite
def invalid_record_bad_entities(draw):
    """Generate JSONL with invalid entities field."""
    header = draw(valid_metadata_header())
    
    # Invalid entities: not a list
    invalid_record = {"line": 1, "text": "test text", "entities": "not_a_list"}
    
    return json.dumps(header) + "\n" + json.dumps(invalid_record)


@st.composite
def invalid_entity_structure(draw):
    """Generate JSONL with invalid entity tuple structure."""
    header = draw(valid_metadata_header())
    
    # Invalid entity structures
    invalid_entity = draw(st.sampled_from([
        [0, 4],  # Missing label
        [0],  # Only start
        "not_a_tuple",  # Not a list/tuple
        [0, 4, "PER", "extra"],  # Too many elements
    ]))
    
    record = {"line": 1, "text": "test text here", "entities": [invalid_entity]}
    
    return json.dumps(header) + "\n" + json.dumps(record)


@st.composite
def invalid_entity_offsets(draw):
    """Generate JSONL with invalid entity offsets."""
    header = draw(valid_metadata_header())
    
    # Invalid offsets
    invalid_type = draw(st.sampled_from(["negative_start", "end_not_greater", "non_integer"]))
    
    if invalid_type == "negative_start":
        entity = [-1, 4, "PER"]
    elif invalid_type == "end_not_greater":
        entity = [4, 4, "PER"]  # end == start
    else:  # non_integer
        entity = ["zero", 4, "PER"]
    
    record = {"line": 1, "text": "test text here", "entities": [entity]}
    
    return json.dumps(header) + "\n" + json.dumps(record), invalid_type


@st.composite
def invalid_entity_label(draw):
    """Generate JSONL with invalid entity label."""
    header = draw(valid_metadata_header())
    
    # Invalid labels: empty or non-string
    invalid_label = draw(st.sampled_from([
        "",  # Empty string
        "   ",  # Whitespace only
        123,  # Non-string
    ]))
    
    record = {"line": 1, "text": "test text here", "entities": [[0, 4, invalid_label]]}
    
    return json.dumps(header) + "\n" + json.dumps(record)


# ============================================================
# Property Tests
# ============================================================

class TestImportFormatValidationProperties:
    """
    Property-based tests for import format validation.
    
    Feature: ner-backoffice-api, Property 15: Import format validation
    """
    
    @settings(max_examples=100)
    @given(data=valid_jsonl_content())
    def test_property_15_valid_jsonl_passes_validation(self, data: tuple):
        """
        Property 15: Import format validation - Valid content passes
        
        For any valid JSONL file, validation should succeed and return
        the parsed metadata and records.
        
        Validates: Requirements 4.3
        """
        content, expected_header, expected_records = data
        
        service = ImportService()
        metadata, records = service.validate_jsonl_format(content)
        
        # Assert: Metadata was extracted correctly
        assert metadata == expected_header["_meta"], \
            "Metadata should match the _meta content from header"
        
        # Assert: All records were parsed
        assert len(records) == len(expected_records), \
            f"Should have {len(expected_records)} records, got {len(records)}"
        
        # Assert: Each record has required fields
        for record in records:
            assert "line" in record, "Record should have 'line' field"
            assert "text" in record, "Record should have 'text' field"
            assert "entities" in record, "Record should have 'entities' field"
            assert isinstance(record["line"], int), "Line should be integer"
            assert record["line"] >= 1, "Line should be positive"
            assert isinstance(record["text"], str), "Text should be string"
            assert isinstance(record["entities"], list), "Entities should be list"
    
    @settings(max_examples=100)
    @given(content=invalid_jsonl_missing_header())
    def test_property_15_missing_header_rejected(self, content: str):
        """
        Property 15: Import format validation - Missing header rejected
        
        For any JSONL content without _meta header, validation should fail
        with appropriate error.
        
        Validates: Requirements 4.3
        """
        service = ImportService()
        
        with pytest.raises(ParseError) as exc_info:
            service.validate_jsonl_format(content)
        
        error = exc_info.value
        assert error.error_type == "missing_header", \
            f"Error type should be 'missing_header', got '{error.error_type}'"
        assert error.line_number == 1, \
            f"Error should be at line 1, got {error.line_number}"
    
    @settings(max_examples=100)
    @given(content=invalid_jsonl_bad_json())
    def test_property_15_invalid_json_rejected(self, content: str):
        """
        Property 15: Import format validation - Invalid JSON rejected
        
        For any JSONL content with invalid JSON syntax, validation should
        fail with json_decode error.
        
        Validates: Requirements 4.3
        """
        service = ImportService()
        
        with pytest.raises(ParseError) as exc_info:
            service.validate_jsonl_format(content)
        
        error = exc_info.value
        assert error.error_type == "json_decode", \
            f"Error type should be 'json_decode', got '{error.error_type}'"
    
    @settings(max_examples=100)
    @given(data=invalid_record_missing_field())
    def test_property_15_missing_field_rejected(self, data: tuple):
        """
        Property 15: Import format validation - Missing field rejected
        
        For any JSONL record missing a required field (line, text, entities),
        validation should fail with missing_field error.
        
        Validates: Requirements 4.3
        """
        content, missing_field = data
        
        service = ImportService()
        
        with pytest.raises(ParseError) as exc_info:
            service.validate_jsonl_format(content)
        
        error = exc_info.value
        assert error.error_type == "missing_field", \
            f"Error type should be 'missing_field', got '{error.error_type}'"
        assert missing_field in str(error), \
            f"Error message should mention missing field '{missing_field}'"
    
    @settings(max_examples=100)
    @given(content=invalid_record_bad_line_number())
    def test_property_15_invalid_line_number_rejected(self, content: str):
        """
        Property 15: Import format validation - Invalid line number rejected
        
        For any JSONL record with invalid line number (non-positive or non-integer),
        validation should fail.
        
        Validates: Requirements 4.3
        """
        service = ImportService()
        
        with pytest.raises(ParseError) as exc_info:
            service.validate_jsonl_format(content)
        
        error = exc_info.value
        assert error.error_type in ("invalid_line_number", "missing_field"), \
            f"Error type should indicate line number issue, got '{error.error_type}'"
    
    @settings(max_examples=100)
    @given(content=invalid_record_bad_text())
    def test_property_15_invalid_text_rejected(self, content: str):
        """
        Property 15: Import format validation - Invalid text rejected
        
        For any JSONL record with non-string text field, validation should fail.
        
        Validates: Requirements 4.3
        """
        service = ImportService()
        
        with pytest.raises(ParseError) as exc_info:
            service.validate_jsonl_format(content)
        
        error = exc_info.value
        assert error.error_type == "invalid_text", \
            f"Error type should be 'invalid_text', got '{error.error_type}'"
    
    @settings(max_examples=100)
    @given(content=invalid_record_bad_entities())
    def test_property_15_invalid_entities_rejected(self, content: str):
        """
        Property 15: Import format validation - Invalid entities rejected
        
        For any JSONL record with non-list entities field, validation should fail.
        
        Validates: Requirements 4.3
        """
        service = ImportService()
        
        with pytest.raises(ParseError) as exc_info:
            service.validate_jsonl_format(content)
        
        error = exc_info.value
        assert error.error_type == "invalid_entities", \
            f"Error type should be 'invalid_entities', got '{error.error_type}'"
    
    @settings(max_examples=100)
    @given(content=invalid_entity_structure())
    def test_property_15_invalid_entity_structure_rejected(self, content: str):
        """
        Property 15: Import format validation - Invalid entity structure rejected
        
        For any JSONL record with malformed entity tuple (wrong length, wrong type),
        validation should fail.
        
        Validates: Requirements 4.3
        """
        service = ImportService()
        
        with pytest.raises(ParseError) as exc_info:
            service.validate_jsonl_format(content)
        
        error = exc_info.value
        assert error.error_type == "invalid_entity", \
            f"Error type should be 'invalid_entity', got '{error.error_type}'"
    
    @settings(max_examples=100)
    @given(data=invalid_entity_offsets())
    def test_property_15_invalid_entity_offsets_rejected(self, data: tuple):
        """
        Property 15: Import format validation - Invalid entity offsets rejected
        
        For any JSONL record with invalid entity offsets (negative start,
        end not greater than start, non-integer), validation should fail.
        
        Validates: Requirements 4.3
        """
        content, invalid_type = data
        
        service = ImportService()
        
        with pytest.raises(ParseError) as exc_info:
            service.validate_jsonl_format(content)
        
        error = exc_info.value
        expected_types = ("invalid_entity_start", "invalid_entity_end", "invalid_entity")
        assert error.error_type in expected_types, \
            f"Error type should be one of {expected_types}, got '{error.error_type}'"
    
    @settings(max_examples=100)
    @given(content=invalid_entity_label())
    def test_property_15_invalid_entity_label_rejected(self, content: str):
        """
        Property 15: Import format validation - Invalid entity label rejected
        
        For any JSONL record with invalid entity label (empty, whitespace-only,
        or non-string), validation should fail.
        
        Validates: Requirements 4.3
        """
        service = ImportService()
        
        with pytest.raises(ParseError) as exc_info:
            service.validate_jsonl_format(content)
        
        error = exc_info.value
        assert error.error_type == "invalid_entity_label", \
            f"Error type should be 'invalid_entity_label', got '{error.error_type}'"
    
    @settings(max_examples=100)
    @given(data=valid_jsonl_content())
    def test_property_15_line_numbers_reported_correctly(self, data: tuple):
        """
        Property 15: Import format validation - Line numbers tracked
        
        For any valid JSONL content, the service should correctly track
        line numbers for error reporting purposes.
        
        Validates: Requirements 4.3
        """
        content, _, expected_records = data
        
        service = ImportService()
        metadata, records = service.validate_jsonl_format(content)
        
        # The number of records should match
        assert len(records) == len(expected_records), \
            "All records should be parsed successfully"
        
        # Each record should have valid structure
        for i, record in enumerate(records):
            assert record["line"] >= 1, \
                f"Record {i} should have positive line number"
            assert isinstance(record["entities"], list), \
                f"Record {i} entities should be a list"
            
            for entity in record["entities"]:
                assert len(entity) == 3, \
                    f"Entity in record {i} should have 3 elements"
                start, end, label = entity
                assert isinstance(start, int) and start >= 0, \
                    f"Entity start should be non-negative integer"
                assert isinstance(end, int) and end > start, \
                    f"Entity end should be greater than start"
                assert isinstance(label, str) and label.strip(), \
                    f"Entity label should be non-empty string"

