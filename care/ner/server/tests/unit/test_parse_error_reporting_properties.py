"""
Property-based tests for parse error reporting.

Feature: ner-backoffice-api, Property 33: Parse error reporting
Validates: Requirements 8.5
"""

import pytest
import tempfile
import json
from pathlib import Path
from hypothesis import given, strategies as st, settings

from care.ner.server.infrastructure.storage.jsonl_storage import JSONLStorage
from care.ner.server.domain.exceptions import ParseError


def _is_valid_json(text: str) -> bool:
    """Check if text is valid JSON."""
    try:
        json.loads(text)
        return True
    except (json.JSONDecodeError, ValueError):
        return False


# ============================================================
# Hypothesis Strategies
# ============================================================

@st.composite
def valid_metadata(draw):
    """Generate valid metadata dictionary for JSONL header."""
    source = draw(st.text(min_size=1, max_size=50).filter(lambda x: x.strip()))
    version = draw(st.text(min_size=1, max_size=20).filter(lambda x: x.strip()))
    
    metadata = {
        "source": source,
        "version": version,
    }
    
    if draw(st.booleans()):
        metadata["created_at"] = draw(st.datetimes()).isoformat() + "Z"
    
    return metadata


@st.composite
def invalid_json_syntax(draw):
    """
    Generate text with invalid JSON syntax.
    
    These should trigger json_decode errors.
    """
    return draw(st.one_of(
        st.just('{"key": "value"'),  # Unclosed brace
        st.just('[1, 2, 3'),  # Unclosed bracket
        st.just('{"key":'),  # Incomplete
        st.just('{key: value}'),  # Missing quotes
        st.just("{'key': 'value'}"),  # Single quotes
        st.just('{"key": undefined}'),  # undefined keyword
        st.just('{"key": "value",}'),  # Trailing comma
        st.just('[1, 2, 3,]'),  # Trailing comma in array
    ))


@st.composite
def missing_meta_header(draw):
    """
    Generate valid JSON that lacks the _meta key.
    
    These should trigger missing_header errors.
    """
    return draw(st.dictionaries(
        st.text(min_size=1, max_size=20).filter(lambda x: x.strip() and x != "_meta"),
        st.one_of(
            st.none(),
            st.booleans(),
            st.integers(),
            st.text(max_size=50),
        ),
        min_size=1,
        max_size=5
    ))


@st.composite
def non_dict_json(draw):
    """
    Generate valid JSON that is not a dictionary.
    
    These should trigger missing_header errors when used as first line.
    """
    return draw(st.one_of(
        st.integers(),
        st.floats(allow_nan=False, allow_infinity=False),
        st.text(max_size=50),
        st.lists(st.integers(), max_size=5),
        st.booleans(),
        st.none(),
    ))


# ============================================================
# Property Tests
# ============================================================

class TestParseErrorReportingProperties:
    """
    Property-based tests for parse error reporting.
    
    Feature: ner-backoffice-api, Property 33: Parse error reporting
    Validates: Requirements 8.5
    """
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        invalid_json=invalid_json_syntax(),
        line_position=st.integers(min_value=1, max_value=10)
    )
    def test_property_33_json_decode_error_reports_line_number(
        self,
        metadata: dict,
        invalid_json: str,
        line_position: int,
    ):
        """
        Feature: ner-backoffice-api, Property 33: Parse error reporting
        
        For any parsing error due to invalid JSON syntax, the system should
        report the specific line number where the error occurred.
        
        Validates: Requirements 8.5
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Write file with invalid JSON at specific position
            with open(test_file, 'w', encoding='utf-8') as f:
                # Line 1: metadata header
                f.write(json.dumps({"_meta": metadata}) + '\n')
                
                # Lines 2 to line_position: valid records
                for i in range(1, line_position):
                    record = {"line": i, "text": f"Sentence {i}", "entities": []}
                    f.write(json.dumps(record) + '\n')
                
                # Line at line_position + 1: invalid JSON
                f.write(invalid_json + '\n')
            
            storage = JSONLStorage(base_path=Path(tmpdir))
            
            # Should raise ParseError
            with pytest.raises(ParseError) as exc_info:
                storage.read_with_metadata(Path("test.jsonl"))
            
            # Assert: Line number is reported
            assert exc_info.value.line_number is not None, (
                "ParseError should include line_number for json_decode errors"
            )
            
            # Assert: Line number is correct
            expected_line = line_position + 1  # +1 for metadata header
            assert exc_info.value.line_number == expected_line, (
                f"Error should reference line {expected_line}, "
                f"got {exc_info.value.line_number}"
            )
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        invalid_json=invalid_json_syntax(),
    )
    def test_property_33_json_decode_error_reports_error_type(
        self,
        metadata: dict,
        invalid_json: str,
    ):
        """
        Feature: ner-backoffice-api, Property 33: Parse error reporting
        
        For any parsing error due to invalid JSON syntax, the system should
        report the error type as 'json_decode'.
        
        Validates: Requirements 8.5
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Write file with invalid JSON
            with open(test_file, 'w', encoding='utf-8') as f:
                f.write(json.dumps({"_meta": metadata}) + '\n')
                f.write(invalid_json + '\n')
            
            storage = JSONLStorage(base_path=Path(tmpdir))
            
            # Should raise ParseError
            with pytest.raises(ParseError) as exc_info:
                storage.read_with_metadata(Path("test.jsonl"))
            
            # Assert: Error type is reported
            assert exc_info.value.error_type is not None, (
                "ParseError should include error_type"
            )
            
            # Assert: Error type is json_decode
            assert exc_info.value.error_type == "json_decode", (
                f"Expected error_type 'json_decode', got '{exc_info.value.error_type}'"
            )
    
    @settings(max_examples=100)
    @given(invalid_header=missing_meta_header())
    def test_property_33_missing_header_error_reports_line_and_type(
        self,
        invalid_header: dict,
    ):
        """
        Feature: ner-backoffice-api, Property 33: Parse error reporting
        
        For any parsing error due to missing _meta header, the system should
        report line number 1 and error type 'missing_header'.
        
        Validates: Requirements 8.5
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Write file with invalid header (no _meta key)
            with open(test_file, 'w', encoding='utf-8') as f:
                f.write(json.dumps(invalid_header) + '\n')
            
            storage = JSONLStorage(base_path=Path(tmpdir))
            
            # Should raise ParseError
            with pytest.raises(ParseError) as exc_info:
                storage.read_with_metadata(Path("test.jsonl"))
            
            # Assert: Line number is 1
            assert exc_info.value.line_number == 1, (
                f"Missing header error should reference line 1, "
                f"got {exc_info.value.line_number}"
            )
            
            # Assert: Error type is missing_header
            assert exc_info.value.error_type == "missing_header", (
                f"Expected error_type 'missing_header', got '{exc_info.value.error_type}'"
            )
    
    @settings(max_examples=100)
    @given(non_dict=non_dict_json())
    def test_property_33_non_dict_header_reports_line_and_type(
        self,
        non_dict,
    ):
        """
        Feature: ner-backoffice-api, Property 33: Parse error reporting
        
        For any parsing error due to first line not being a dict with _meta,
        the system should report line number 1 and error type 'missing_header'.
        
        Validates: Requirements 8.5
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Write file with non-dict as first line
            with open(test_file, 'w', encoding='utf-8') as f:
                f.write(json.dumps(non_dict) + '\n')
            
            storage = JSONLStorage(base_path=Path(tmpdir))
            
            # Should raise ParseError
            with pytest.raises(ParseError) as exc_info:
                storage.read_with_metadata(Path("test.jsonl"))
            
            # Assert: Line number is 1
            assert exc_info.value.line_number == 1, (
                f"Non-dict header error should reference line 1, "
                f"got {exc_info.value.line_number}"
            )
            
            # Assert: Error type is missing_header
            assert exc_info.value.error_type == "missing_header", (
                f"Expected error_type 'missing_header', got '{exc_info.value.error_type}'"
            )
    
    def test_property_33_empty_file_reports_error_type(self):
        """
        Feature: ner-backoffice-api, Property 33: Parse error reporting
        
        For any parsing error due to empty file, the system should
        report error type 'empty_file'.
        
        Validates: Requirements 8.5
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Create empty file
            test_file.touch()
            
            storage = JSONLStorage(base_path=Path(tmpdir))
            
            # Should raise ParseError
            with pytest.raises(ParseError) as exc_info:
                storage.read_with_metadata(Path("test.jsonl"))
            
            # Assert: Error type is empty_file
            assert exc_info.value.error_type == "empty_file", (
                f"Expected error_type 'empty_file', got '{exc_info.value.error_type}'"
            )
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        invalid_json=invalid_json_syntax(),
    )
    def test_property_33_parse_error_includes_content(
        self,
        metadata: dict,
        invalid_json: str,
    ):
        """
        Feature: ner-backoffice-api, Property 33: Parse error reporting
        
        For any parsing error, the system should include the problematic
        line content in the error for debugging purposes.
        
        Validates: Requirements 8.5
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Write file with invalid JSON
            with open(test_file, 'w', encoding='utf-8') as f:
                f.write(json.dumps({"_meta": metadata}) + '\n')
                f.write(invalid_json + '\n')
            
            storage = JSONLStorage(base_path=Path(tmpdir))
            
            # Should raise ParseError
            with pytest.raises(ParseError) as exc_info:
                storage.read_with_metadata(Path("test.jsonl"))
            
            # Assert: Content is included
            assert exc_info.value.content is not None, (
                "ParseError should include the problematic line content"
            )
            
            # Assert: Content matches the invalid line (truncated to 100 chars)
            expected_content = invalid_json.strip()[:100]
            assert exc_info.value.content == expected_content, (
                f"Error content should match the invalid line.\n"
                f"Expected: {repr(expected_content)}\n"
                f"Got: {repr(exc_info.value.content)}"
            )
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        num_valid_records=st.integers(min_value=0, max_value=5),
        invalid_json=invalid_json_syntax(),
    )
    def test_property_33_error_reporting_is_consistent(
        self,
        metadata: dict,
        num_valid_records: int,
        invalid_json: str,
    ):
        """
        Feature: ner-backoffice-api, Property 33: Parse error reporting
        
        For any parsing error, the system should consistently report both
        line number and error type together in the same ParseError.
        
        Validates: Requirements 8.5
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Write file with invalid JSON after some valid records
            with open(test_file, 'w', encoding='utf-8') as f:
                # Metadata header
                f.write(json.dumps({"_meta": metadata}) + '\n')
                
                # Valid records
                for i in range(num_valid_records):
                    record = {"line": i + 1, "text": f"Sentence {i + 1}", "entities": []}
                    f.write(json.dumps(record) + '\n')
                
                # Invalid JSON
                f.write(invalid_json + '\n')
            
            storage = JSONLStorage(base_path=Path(tmpdir))
            
            # Should raise ParseError
            with pytest.raises(ParseError) as exc_info:
                storage.read_with_metadata(Path("test.jsonl"))
            
            # Assert: Both line_number and error_type are present
            assert exc_info.value.line_number is not None, (
                "ParseError should include line_number"
            )
            assert exc_info.value.error_type is not None, (
                "ParseError should include error_type"
            )
            
            # Assert: Line number is correct
            expected_line = num_valid_records + 2  # +1 for metadata, +1 for 0-indexing
            assert exc_info.value.line_number == expected_line, (
                f"Error should reference line {expected_line}, "
                f"got {exc_info.value.line_number}"
            )
            
            # Assert: Error type is json_decode
            assert exc_info.value.error_type == "json_decode", (
                f"Expected error_type 'json_decode', got '{exc_info.value.error_type}'"
            )
    
    @settings(max_examples=100)
    @given(invalid_json=invalid_json_syntax())
    def test_property_33_parse_record_reports_error_type(
        self,
        invalid_json: str,
    ):
        """
        Feature: ner-backoffice-api, Property 33: Parse error reporting
        
        For any parsing error in the static parse_record method, the system
        should report the error type.
        
        Validates: Requirements 8.5
        """
        # Should raise ParseError
        with pytest.raises(ParseError) as exc_info:
            JSONLStorage.parse_record(invalid_json)
        
        # Assert: Error type is reported
        assert exc_info.value.error_type is not None, (
            "ParseError from parse_record should include error_type"
        )
        
        # Assert: Error type is json_decode
        assert exc_info.value.error_type == "json_decode", (
            f"Expected error_type 'json_decode', got '{exc_info.value.error_type}'"
        )
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        invalid_json=invalid_json_syntax(),
        line_position=st.integers(min_value=1, max_value=10)
    )
    def test_property_33_error_message_includes_line_info(
        self,
        metadata: dict,
        invalid_json: str,
        line_position: int,
    ):
        """
        Feature: ner-backoffice-api, Property 33: Parse error reporting
        
        For any parsing error, the error message string representation
        should include the line number information.
        
        Validates: Requirements 8.5
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Write file with invalid JSON at specific position
            with open(test_file, 'w', encoding='utf-8') as f:
                # Metadata header
                f.write(json.dumps({"_meta": metadata}) + '\n')
                
                # Valid records before error
                for i in range(1, line_position):
                    record = {"line": i, "text": f"Sentence {i}", "entities": []}
                    f.write(json.dumps(record) + '\n')
                
                # Invalid JSON
                f.write(invalid_json + '\n')
            
            storage = JSONLStorage(base_path=Path(tmpdir))
            
            # Should raise ParseError
            with pytest.raises(ParseError) as exc_info:
                storage.read_with_metadata(Path("test.jsonl"))
            
            # Assert: Error message includes line number
            error_str = str(exc_info.value)
            expected_line = line_position + 1
            
            assert f"line {expected_line}" in error_str, (
                f"Error message should mention 'line {expected_line}'.\n"
                f"Got: {error_str}"
            )
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        invalid_json=invalid_json_syntax(),
    )
    def test_property_33_error_details_dict_contains_line_and_type(
        self,
        metadata: dict,
        invalid_json: str,
    ):
        """
        Feature: ner-backoffice-api, Property 33: Parse error reporting
        
        For any parsing error, the error details dictionary should contain
        both line_number and error_type for programmatic access.
        
        Validates: Requirements 8.5
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Write file with invalid JSON
            with open(test_file, 'w', encoding='utf-8') as f:
                f.write(json.dumps({"_meta": metadata}) + '\n')
                f.write(invalid_json + '\n')
            
            storage = JSONLStorage(base_path=Path(tmpdir))
            
            # Should raise ParseError
            with pytest.raises(ParseError) as exc_info:
                storage.read_with_metadata(Path("test.jsonl"))
            
            # Assert: Details dict contains line_number
            assert "line_number" in exc_info.value.details, (
                "Error details should contain 'line_number' key"
            )
            
            # Assert: Details dict contains error_type
            assert "error_type" in exc_info.value.details, (
                "Error details should contain 'error_type' key"
            )
            
            # Assert: Values match the error attributes
            assert exc_info.value.details["line_number"] == exc_info.value.line_number
            assert exc_info.value.details["error_type"] == exc_info.value.error_type
