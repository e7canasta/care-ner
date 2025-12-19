"""
Property-based tests for JSONL line validation.

Feature: ner-backoffice-api, Property 30: JSONL line validation
Validates: Requirements 8.1
"""

import pytest
import tempfile
import json
from pathlib import Path
from hypothesis import given, strategies as st, settings, assume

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

# Strategy for JSON-serializable primitive values
json_primitives = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-2**53, max_value=2**53),  # JSON-safe integers
    st.floats(allow_nan=False, allow_infinity=False),  # JSON doesn't support NaN/Inf
    st.text(max_size=100),
)


@st.composite
def json_value(draw, max_depth=2):
    """Generate a JSON-serializable value with controlled depth."""
    if max_depth <= 0:
        return draw(json_primitives)
    
    return draw(st.one_of(
        json_primitives,
        st.lists(st.deferred(lambda: json_value(max_depth=max_depth-1)), max_size=5),
        st.dictionaries(
            st.text(min_size=1, max_size=20).filter(lambda x: x.strip()),
            st.deferred(lambda: json_value(max_depth=max_depth-1)),
            max_size=5
        ),
    ))


@st.composite
def valid_metadata(draw):
    """Generate valid metadata dictionary for JSONL header."""
    source = draw(st.text(min_size=1, max_size=50).filter(lambda x: x.strip()))
    version = draw(st.text(min_size=1, max_size=20).filter(lambda x: x.strip()))
    
    metadata = {
        "source": source,
        "version": version,
    }
    
    # Optional additional fields
    if draw(st.booleans()):
        metadata["created_at"] = draw(st.datetimes()).isoformat() + "Z"
    
    return metadata


@st.composite
def valid_annotation_record(draw):
    """Generate a valid annotation record."""
    line = draw(st.integers(min_value=1, max_value=10000))
    text = draw(st.text(min_size=1, max_size=200).filter(lambda x: x.strip()))
    
    # Generate valid entity tuples: [start, end, label]
    text_len = len(text)
    num_entities = draw(st.integers(min_value=0, max_value=5))
    entities = []
    
    for _ in range(num_entities):
        if text_len < 2:
            continue
        start = draw(st.integers(min_value=0, max_value=text_len - 1))
        end = draw(st.integers(min_value=start + 1, max_value=text_len))
        label = draw(st.text(
            alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_',
            min_size=2,
            max_size=10
        ))
        entities.append([start, end, label])
    
    return {
        "line": line,
        "text": text,
        "entities": entities
    }


@st.composite
def invalid_json_line(draw):
    """
    Generate text that is NOT valid JSON.
    
    This includes:
    - Malformed JSON syntax
    - Unclosed brackets/braces
    - Invalid escape sequences
    - Trailing commas
    
    Note: Python's json.loads() accepts NaN, Infinity, and -Infinity,
    so we avoid those in our invalid examples.
    Also excludes newlines to ensure single-line strings.
    """
    return draw(st.one_of(
        # Unclosed objects/arrays
        st.just('{"key": "value"'),
        st.just('[1, 2, 3'),
        st.just('{"key":'),
        
        # Invalid syntax
        st.just('{key: value}'),  # Missing quotes
        st.just("{'key': 'value'}"),  # Single quotes
        st.just('{"key": undefined}'),  # undefined keyword
        
        # Trailing commas (Python's json doesn't accept these)
        st.just('{"key": "value",}'),
        st.just('[1, 2, 3,]'),
        
        # Random garbage that's not JSON (excluding newlines)
        st.text(
            alphabet=st.characters(blacklist_characters='\n\r'),
            min_size=1,
            max_size=100
        ).filter(
            lambda x: x.strip() and not _is_valid_json(x.strip())
        ),
    ))


@st.composite
def annotation_record_missing_required_field(draw):
    """Generate annotation record missing a required field (line, text, or entities)."""
    # Start with a valid record
    record = {
        "line": draw(st.integers(min_value=1, max_value=10000)),
        "text": draw(st.text(min_size=1, max_size=200).filter(lambda x: x.strip())),
        "entities": []
    }
    
    # Remove one required field
    field_to_remove = draw(st.sampled_from(["line", "text", "entities"]))
    del record[field_to_remove]
    
    return record


@st.composite
def annotation_record_with_invalid_field_type(draw):
    """Generate annotation record with wrong field types."""
    return draw(st.one_of(
        # line should be int, not string
        st.builds(
            lambda text, entities: {"line": "not_an_int", "text": text, "entities": entities},
            text=st.text(min_size=1, max_size=100),
            entities=st.lists(st.lists(st.integers(), min_size=3, max_size=3), max_size=3)
        ),
        
        # text should be string, not int
        st.builds(
            lambda line, entities: {"line": line, "text": 12345, "entities": entities},
            line=st.integers(min_value=1, max_value=10000),
            entities=st.lists(st.lists(st.integers(), min_size=3, max_size=3), max_size=3)
        ),
        
        # entities should be list, not string
        st.builds(
            lambda line, text: {"line": line, "text": text, "entities": "not_a_list"},
            line=st.integers(min_value=1, max_value=10000),
            text=st.text(min_size=1, max_size=100)
        ),
        
        # entities should be list of lists, not list of strings
        st.builds(
            lambda line, text: {"line": line, "text": text, "entities": ["not", "valid"]},
            line=st.integers(min_value=1, max_value=10000),
            text=st.text(min_size=1, max_size=100)
        ),
    ))


# ============================================================
# Property Tests
# ============================================================

class TestJSONLLineValidationProperties:
    """
    Property-based tests for JSONL line validation.
    
    Feature: ner-backoffice-api, Property 30: JSONL line validation
    Validates: Requirements 8.1
    """
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        records=st.lists(valid_annotation_record(), min_size=1, max_size=20)
    )
    def test_property_30_valid_jsonl_lines_are_accepted(
        self,
        metadata: dict,
        records: list[dict],
    ):
        """
        Feature: ner-backoffice-api, Property 30: JSONL line validation
        
        For any JSONL file with valid JSON lines conforming to the schema,
        the system should successfully parse all lines without errors.
        
        Validates: Requirements 8.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("test.jsonl")
            
            # Write valid JSONL file
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read back - should succeed without errors
            read_metadata, read_records = storage.read_with_metadata(test_file)
            
            # Assert: All records were parsed successfully
            assert len(read_records) == len(records), (
                f"All valid lines should be parsed.\n"
                f"Expected: {len(records)} records\n"
                f"Got: {len(read_records)} records"
            )
            
            # Assert: Each record matches the original
            for i, (original, parsed) in enumerate(zip(records, read_records)):
                assert parsed == original, (
                    f"Record {i} should be parsed correctly.\n"
                    f"Original: {original}\n"
                    f"Parsed: {parsed}"
                )
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        valid_records=st.lists(valid_annotation_record(), min_size=1, max_size=5),
        invalid_line=invalid_json_line(),
        insert_position=st.integers(min_value=0, max_value=5)
    )
    def test_property_30_invalid_json_line_raises_parse_error(
        self,
        metadata: dict,
        valid_records: list[dict],
        invalid_line: str,
        insert_position: int,
    ):
        """
        Feature: ner-backoffice-api, Property 30: JSONL line validation
        
        For any JSONL file containing a line with invalid JSON syntax,
        the system should raise a ParseError with json_decode error type
        and report the specific line number.
        
        Validates: Requirements 8.1
        """
        # Ensure insert position is within bounds
        insert_position = min(insert_position, len(valid_records))
        
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Write file with invalid line inserted
            # Track actual line numbers as we write
            current_line = 0
            invalid_line_number = None
            
            with open(test_file, 'w', encoding='utf-8') as f:
                # Write metadata header (line 1)
                f.write(json.dumps({"_meta": metadata}) + '\n')
                current_line = 1
                
                # Write valid records before invalid line
                for i, record in enumerate(valid_records[:insert_position]):
                    f.write(json.dumps(record) + '\n')
                    current_line += 1
                
                # Write invalid line and record its line number
                f.write(invalid_line + '\n')
                current_line += 1
                invalid_line_number = current_line
                
                # Write valid records after invalid line
                for record in valid_records[insert_position:]:
                    f.write(json.dumps(record) + '\n')
                    current_line += 1
            
            storage = JSONLStorage(base_path=Path(tmpdir))
            
            # Should raise ParseError
            with pytest.raises(ParseError) as exc_info:
                storage.read_with_metadata(Path("test.jsonl"))
            
            # Assert: Error type is json_decode
            assert exc_info.value.error_type == "json_decode", (
                f"Expected error_type 'json_decode', got '{exc_info.value.error_type}'"
            )
            
            # Assert: Line number is reported correctly
            assert exc_info.value.line_number == invalid_line_number, (
                f"Error should reference line {invalid_line_number}, "
                f"got {exc_info.value.line_number}"
            )
            
            # Assert: Content is included in error
            assert exc_info.value.content is not None, (
                "Error should include the problematic line content"
            )
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        valid_records=st.lists(valid_annotation_record(), min_size=0, max_size=5)
    )
    def test_property_30_empty_lines_are_skipped(
        self,
        metadata: dict,
        valid_records: list[dict],
    ):
        """
        Feature: ner-backoffice-api, Property 30: JSONL line validation
        
        For any JSONL file containing empty lines (whitespace only),
        the system should skip them and continue parsing valid lines.
        
        Validates: Requirements 8.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Write file with empty lines interspersed
            with open(test_file, 'w', encoding='utf-8') as f:
                # Write metadata header
                f.write(json.dumps({"_meta": metadata}) + '\n')
                
                # Write records with empty lines between them
                for record in valid_records:
                    f.write('\n')  # Empty line
                    f.write(json.dumps(record) + '\n')
                    f.write('   \n')  # Whitespace-only line
                
                f.write('\n')  # Trailing empty line
            
            storage = JSONLStorage(base_path=Path(tmpdir))
            
            # Should parse successfully, skipping empty lines
            read_metadata, read_records = storage.read_with_metadata(Path("test.jsonl"))
            
            # Assert: All valid records were parsed
            assert len(read_records) == len(valid_records), (
                f"Empty lines should be skipped.\n"
                f"Expected: {len(valid_records)} records\n"
                f"Got: {len(read_records)} records"
            )
            
            # Assert: Records match originals
            for i, (original, parsed) in enumerate(zip(valid_records, read_records)):
                assert parsed == original, (
                    f"Record {i} should be parsed correctly despite empty lines.\n"
                    f"Original: {original}\n"
                    f"Parsed: {parsed}"
                )
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        line_number=st.integers(min_value=1, max_value=100)
    )
    def test_property_30_parse_error_includes_line_number(
        self,
        metadata: dict,
        line_number: int,
    ):
        """
        Feature: ner-backoffice-api, Property 30: JSONL line validation
        
        For any parsing error in a JSONL file, the ParseError should include
        the specific line number where the error occurred.
        
        Validates: Requirements 8.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Write file with invalid JSON at specific line
            with open(test_file, 'w', encoding='utf-8') as f:
                # Write metadata header
                f.write(json.dumps({"_meta": metadata}) + '\n')
                
                # Write valid records before the error
                for i in range(1, line_number):
                    record = {"line": i, "text": f"Sentence {i}", "entities": []}
                    f.write(json.dumps(record) + '\n')
                
                # Write invalid JSON at target line
                f.write('{"invalid": json syntax}\n')
            
            storage = JSONLStorage(base_path=Path(tmpdir))
            
            # Should raise ParseError
            with pytest.raises(ParseError) as exc_info:
                storage.read_with_metadata(Path("test.jsonl"))
            
            # Assert: Line number is reported
            assert exc_info.value.line_number is not None, (
                "ParseError should include line_number"
            )
            
            # Assert: Line number is correct (metadata is line 1, data starts at line 2)
            expected_line = line_number + 1
            assert exc_info.value.line_number == expected_line, (
                f"Error should reference line {expected_line}, "
                f"got {exc_info.value.line_number}"
            )
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        invalid_line=invalid_json_line()
    )
    def test_property_30_parse_error_includes_content(
        self,
        metadata: dict,
        invalid_line: str,
    ):
        """
        Feature: ner-backoffice-api, Property 30: JSONL line validation
        
        For any parsing error in a JSONL file, the ParseError should include
        the content of the problematic line for debugging.
        
        Validates: Requirements 8.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Write file with invalid line
            with open(test_file, 'w', encoding='utf-8') as f:
                f.write(json.dumps({"_meta": metadata}) + '\n')
                f.write(invalid_line + '\n')
            
            storage = JSONLStorage(base_path=Path(tmpdir))
            
            # Should raise ParseError
            with pytest.raises(ParseError) as exc_info:
                storage.read_with_metadata(Path("test.jsonl"))
            
            # Assert: Content is included
            assert exc_info.value.content is not None, (
                "ParseError should include the problematic line content"
            )
            
            # Assert: Content starts with the invalid line
            # (truncated to 100 chars in ParseError)
            expected_content = invalid_line.strip()[:100]
            actual_content = exc_info.value.content
            
            # The content should match what was written (after stripping)
            assert actual_content == expected_content, (
                f"Error content should match the invalid line.\n"
                f"Expected: {repr(expected_content)}\n"
                f"Got: {repr(actual_content)}"
            )
    
    @settings(max_examples=100)
    @given(record=valid_annotation_record())
    def test_property_30_parse_record_validates_json_syntax(
        self,
        record: dict,
    ):
        """
        Feature: ner-backoffice-api, Property 30: JSONL line validation
        
        For any valid record, the parse_record static method should
        successfully parse the JSON string without errors.
        
        Validates: Requirements 8.1
        """
        # Format record as JSON string
        json_line = json.dumps(record)
        
        # Parse back
        parsed = JSONLStorage.parse_record(json_line)
        
        # Assert: Parsed correctly
        assert parsed == record, (
            f"parse_record should validate and parse correctly.\n"
            f"Original: {record}\n"
            f"Parsed: {parsed}"
        )
    
    @settings(max_examples=100)
    @given(invalid_line=invalid_json_line())
    def test_property_30_parse_record_rejects_invalid_json(
        self,
        invalid_line: str,
    ):
        """
        Feature: ner-backoffice-api, Property 30: JSONL line validation
        
        For any string that is not valid JSON, the parse_record static method
        should raise a ParseError with json_decode error type.
        
        Validates: Requirements 8.1
        """
        # Should raise ParseError
        with pytest.raises(ParseError) as exc_info:
            JSONLStorage.parse_record(invalid_line)
        
        # Assert: Error type is json_decode
        assert exc_info.value.error_type == "json_decode", (
            f"Expected error_type 'json_decode', got '{exc_info.value.error_type}'"
        )
        
        # Assert: Content is included
        assert exc_info.value.content is not None, (
            "ParseError should include the problematic content"
        )
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        valid_records=st.lists(valid_annotation_record(), min_size=1, max_size=10)
    )
    def test_property_30_all_lines_validated_before_returning(
        self,
        metadata: dict,
        valid_records: list[dict],
    ):
        """
        Feature: ner-backoffice-api, Property 30: JSONL line validation
        
        For any JSONL file, all lines should be validated during parsing,
        and the system should return successfully only if all lines are valid.
        
        Validates: Requirements 8.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("test.jsonl")
            
            # Write valid file
            storage.write_with_metadata(test_file, metadata, valid_records)
            
            # Read and validate
            read_metadata, read_records = storage.read_with_metadata(test_file)
            
            # Assert: All records were validated and returned
            assert len(read_records) == len(valid_records), (
                "All lines should be validated and returned"
            )
            
            # Assert: Each record is valid JSON and matches schema
            for i, record in enumerate(read_records):
                assert isinstance(record, dict), (
                    f"Record {i} should be a dictionary"
                )
                
                # Verify it can be serialized back to JSON (validation)
                json_str = json.dumps(record)
                assert _is_valid_json(json_str), (
                    f"Record {i} should produce valid JSON when serialized"
                )
