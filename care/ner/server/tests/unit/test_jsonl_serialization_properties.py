"""
Property-based tests for JSONL serialization round-trip and metadata validation.

Feature: ner-backoffice-api, Property 25: Serialization round-trip consistency
Validates: Requirements 6.5, 8.3

Feature: ner-backoffice-api, Property 32: Metadata header structure validation
Validates: Requirements 8.4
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
    # Required fields that are commonly in metadata
    source = draw(st.text(min_size=1, max_size=50).filter(lambda x: x.strip()))
    version = draw(st.text(min_size=1, max_size=20).filter(lambda x: x.strip()))
    
    # Optional additional fields
    extra_fields = draw(st.dictionaries(
        st.text(min_size=1, max_size=20).filter(lambda x: x.strip() and x != "_meta"),
        json_value(max_depth=1),
        max_size=5
    ))
    
    metadata = {
        "source": source,
        "version": version,
        **extra_fields
    }
    
    return metadata


@st.composite
def valid_annotation_record(draw):
    """Generate a valid annotation record."""
    line = draw(st.integers(min_value=1, max_value=10000))
    text = draw(st.text(min_size=1, max_size=200).filter(lambda x: x.strip()))
    
    # Generate valid entity tuples: [start, end, label]
    # Ensure start < end and both are within text bounds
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
def valid_generic_record(draw):
    """Generate a generic JSON record (not necessarily annotation format)."""
    return draw(st.dictionaries(
        st.text(min_size=1, max_size=20).filter(lambda x: x.strip() and x != "_meta"),
        json_value(max_depth=2),
        min_size=1,
        max_size=10
    ))


# ============================================================
# Property Tests
# ============================================================

class TestJSONLSerializationProperties:
    """Property-based tests for JSONL serialization round-trip."""
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        records=st.lists(valid_annotation_record(), min_size=0, max_size=20)
    )
    def test_property_25_serialization_round_trip_with_annotations(
        self,
        metadata: dict,
        records: list[dict],
    ):
        """
        Feature: ner-backoffice-api, Property 25: Serialization round-trip consistency
        
        For any valid metadata and annotation records, writing to JSONL format
        and reading back should produce equivalent data structures.
        
        Validates: Requirements 6.5, 8.3
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("test.jsonl")
            
            # Act: Write and read back
            storage.write_with_metadata(test_file, metadata, records)
            read_metadata, read_records = storage.read_with_metadata(test_file)
            
            # Assert: Metadata round-trips correctly
            assert read_metadata == metadata, (
                f"Metadata should round-trip correctly.\n"
                f"Original: {metadata}\n"
                f"Read back: {read_metadata}"
            )
            
            # Assert: Records round-trip correctly
            assert len(read_records) == len(records), (
                f"Number of records should match.\n"
                f"Original: {len(records)}\n"
                f"Read back: {len(read_records)}"
            )
            
            for i, (original, read_back) in enumerate(zip(records, read_records)):
                assert read_back == original, (
                    f"Record {i} should round-trip correctly.\n"
                    f"Original: {original}\n"
                    f"Read back: {read_back}"
                )
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        records=st.lists(valid_generic_record(), min_size=0, max_size=20)
    )
    def test_property_25_serialization_round_trip_with_generic_records(
        self,
        metadata: dict,
        records: list[dict],
    ):
        """
        Feature: ner-backoffice-api, Property 25: Serialization round-trip consistency
        
        For any valid metadata and generic JSON records, writing to JSONL format
        and reading back should produce equivalent data structures.
        
        This tests the general case beyond annotation-specific records.
        
        Validates: Requirements 6.5, 8.3
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("test.jsonl")
            
            # Act: Write and read back
            storage.write_with_metadata(test_file, metadata, records)
            read_metadata, read_records = storage.read_with_metadata(test_file)
            
            # Assert: Metadata round-trips correctly
            assert read_metadata == metadata, (
                f"Metadata should round-trip correctly.\n"
                f"Original: {metadata}\n"
                f"Read back: {read_metadata}"
            )
            
            # Assert: Records round-trip correctly
            assert len(read_records) == len(records), (
                f"Number of records should match.\n"
                f"Original: {len(records)}\n"
                f"Read back: {len(read_records)}"
            )
            
            for i, (original, read_back) in enumerate(zip(records, read_records)):
                assert read_back == original, (
                    f"Record {i} should round-trip correctly.\n"
                    f"Original: {original}\n"
                    f"Read back: {read_back}"
                )
    
    @settings(max_examples=100)
    @given(metadata=valid_metadata())
    def test_property_25_empty_records_round_trip(
        self,
        metadata: dict,
    ):
        """
        Feature: ner-backoffice-api, Property 25: Serialization round-trip consistency
        
        For any valid metadata with empty records list, writing to JSONL format
        and reading back should produce equivalent data structures.
        
        This tests the edge case of metadata-only files (like new drafts).
        
        Validates: Requirements 6.5, 8.3
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("test.jsonl")
            
            # Act: Write and read back with empty records
            storage.write_with_metadata(test_file, metadata, [])
            read_metadata, read_records = storage.read_with_metadata(test_file)
            
            # Assert: Metadata round-trips correctly
            assert read_metadata == metadata
            
            # Assert: Empty records list round-trips correctly
            assert read_records == []
    
    @settings(max_examples=100)
    @given(record=valid_annotation_record())
    def test_format_parse_record_round_trip(
        self,
        record: dict,
    ):
        """
        Feature: ner-backoffice-api, Property 25: Serialization round-trip consistency
        
        For any valid record, formatting to JSON string and parsing back
        should produce an equivalent record.
        
        This tests the static format/parse methods directly.
        
        Validates: Requirements 6.5, 8.3
        """
        # Act: Format and parse back
        formatted = JSONLStorage.format_record(record)
        parsed = JSONLStorage.parse_record(formatted)
        
        # Assert: Record round-trips correctly
        assert parsed == record, (
            f"Record should round-trip through format/parse.\n"
            f"Original: {record}\n"
            f"Formatted: {formatted}\n"
            f"Parsed: {parsed}"
        )
    
    @settings(max_examples=100)
    @given(record=valid_generic_record())
    def test_format_parse_generic_record_round_trip(
        self,
        record: dict,
    ):
        """
        Feature: ner-backoffice-api, Property 25: Serialization round-trip consistency
        
        For any valid generic JSON record, formatting to JSON string and parsing back
        should produce an equivalent record.
        
        Validates: Requirements 6.5, 8.3
        """
        # Act: Format and parse back
        formatted = JSONLStorage.format_record(record)
        parsed = JSONLStorage.parse_record(formatted)
        
        # Assert: Record round-trips correctly
        assert parsed == record


# ============================================================
# Property 32: Metadata Header Structure Validation
# ============================================================

@st.composite
def valid_metadata_header(draw):
    """
    Generate valid metadata headers that conform to the JSONL schema.
    
    Required fields: source, version
    Optional fields: created_at, type, description, stats, etc.
    """
    source = draw(st.text(min_size=1, max_size=50).filter(lambda x: x.strip()))
    version = draw(st.text(min_size=1, max_size=30).filter(lambda x: x.strip()))
    
    metadata = {
        "source": source,
        "version": version,
    }
    
    # Optionally add created_at
    if draw(st.booleans()):
        metadata["created_at"] = draw(st.datetimes()).isoformat() + "Z"
    
    # Optionally add type
    if draw(st.booleans()):
        metadata["type"] = draw(st.sampled_from(["human", "model", "merged"]))
    
    # Optionally add description
    if draw(st.booleans()):
        metadata["description"] = draw(st.text(max_size=200))
    
    # Optionally add stats
    if draw(st.booleans()):
        metadata["stats"] = {
            "sentence_count": draw(st.integers(min_value=0, max_value=100000)),
            "entity_count": draw(st.integers(min_value=0, max_value=500000)),
        }
    
    return metadata


@st.composite
def invalid_metadata_missing_meta_key(draw):
    """Generate JSONL first line without _meta key."""
    # Generate a valid JSON object but without _meta wrapper
    return draw(st.dictionaries(
        st.text(min_size=1, max_size=20).filter(lambda x: x.strip() and x != "_meta"),
        json_value(max_depth=1),
        min_size=1,
        max_size=5
    ))


class TestMetadataHeaderValidationProperties:
    """
    Property-based tests for metadata header structure validation.
    
    Feature: ner-backoffice-api, Property 32: Metadata header structure validation
    Validates: Requirements 8.4
    """
    
    @settings(max_examples=100)
    @given(metadata=valid_metadata_header())
    def test_property_32_valid_metadata_header_is_accepted(
        self,
        metadata: dict,
    ):
        """
        Feature: ner-backoffice-api, Property 32: Metadata header structure validation
        
        For any valid metadata header with _meta wrapper, the system should
        successfully parse and return the metadata content.
        
        Validates: Requirements 8.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("test.jsonl")
            
            # Write valid metadata header
            storage.write_with_metadata(test_file, metadata, [])
            
            # Read back - should succeed
            read_metadata, records = storage.read_with_metadata(test_file)
            
            # Assert: Metadata is correctly parsed
            assert read_metadata == metadata, (
                f"Valid metadata should be parsed correctly.\n"
                f"Original: {metadata}\n"
                f"Parsed: {read_metadata}"
            )
            
            # Assert: _meta key is properly extracted
            assert "_meta" not in read_metadata, (
                "The _meta wrapper should be stripped, returning only the content"
            )
    
    @settings(max_examples=100)
    @given(invalid_first_line=invalid_metadata_missing_meta_key())
    def test_property_32_missing_meta_key_raises_parse_error(
        self,
        invalid_first_line: dict,
    ):
        """
        Feature: ner-backoffice-api, Property 32: Metadata header structure validation
        
        For any JSONL file where the first line is valid JSON but lacks the _meta key,
        the system should raise a ParseError with appropriate error type.
        
        Validates: Requirements 8.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Write invalid first line (no _meta key)
            with open(test_file, 'w', encoding='utf-8') as f:
                f.write(json.dumps(invalid_first_line) + '\n')
            
            storage = JSONLStorage(base_path=Path(tmpdir))
            
            # Should raise ParseError
            with pytest.raises(ParseError) as exc_info:
                storage.read_with_metadata(Path("test.jsonl"))
            
            # Assert: Error type indicates missing header
            assert exc_info.value.error_type == "missing_header", (
                f"Expected error_type 'missing_header', got '{exc_info.value.error_type}'"
            )
            assert exc_info.value.line_number == 1, (
                f"Error should reference line 1, got {exc_info.value.line_number}"
            )
    
    @settings(max_examples=100)
    @given(metadata=valid_metadata_header())
    def test_property_32_read_metadata_only_validates_structure(
        self,
        metadata: dict,
    ):
        """
        Feature: ner-backoffice-api, Property 32: Metadata header structure validation
        
        For any valid metadata header, the read_metadata_only method should
        correctly parse and return only the metadata without reading records.
        
        Validates: Requirements 8.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("test.jsonl")
            
            # Write metadata with some records
            records = [{"line": i, "text": f"Sentence {i}", "entities": []} for i in range(1, 6)]
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read metadata only
            read_metadata = storage.read_metadata_only(test_file)
            
            # Assert: Metadata matches
            assert read_metadata == metadata, (
                f"read_metadata_only should return correct metadata.\n"
                f"Original: {metadata}\n"
                f"Read: {read_metadata}"
            )
    
    @settings(max_examples=100)
    @given(
        garbage=st.text(min_size=1, max_size=100).filter(
            lambda x: x.strip() and not _is_valid_json(x.strip())
        )
    )
    def test_property_32_invalid_json_first_line_raises_parse_error(
        self,
        garbage: str,
    ):
        """
        Feature: ner-backoffice-api, Property 32: Metadata header structure validation
        
        For any JSONL file where the first line is not valid JSON,
        the system should raise a ParseError with json_decode error type.
        
        Validates: Requirements 8.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Write invalid JSON as first line
            with open(test_file, 'w', encoding='utf-8') as f:
                f.write(garbage + '\n')
            
            storage = JSONLStorage(base_path=Path(tmpdir))
            
            # Should raise ParseError
            with pytest.raises(ParseError) as exc_info:
                storage.read_with_metadata(Path("test.jsonl"))
            
            # Assert: Error type indicates JSON decode failure
            assert exc_info.value.error_type == "json_decode", (
                f"Expected error_type 'json_decode', got '{exc_info.value.error_type}'"
            )
            assert exc_info.value.line_number == 1, (
                f"Error should reference line 1, got {exc_info.value.line_number}"
            )
    
    @settings(max_examples=100)
    @given(
        non_dict_json=st.one_of(
            st.integers(),
            st.floats(allow_nan=False, allow_infinity=False),
            st.text(max_size=50),
            st.lists(st.integers(), max_size=5),
            st.booleans(),
            st.none(),
        )
    )
    def test_property_32_non_dict_json_first_line_raises_missing_header(
        self,
        non_dict_json,
    ):
        """
        Feature: ner-backoffice-api, Property 32: Metadata header structure validation
        
        For any JSONL file where the first line is valid JSON but not a dictionary,
        the system should raise a ParseError with missing_header error type.
        
        Validates: Requirements 8.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Write valid JSON that is not a dict
            with open(test_file, 'w', encoding='utf-8') as f:
                f.write(json.dumps(non_dict_json) + '\n')
            
            storage = JSONLStorage(base_path=Path(tmpdir))
            
            # Should raise ParseError
            with pytest.raises(ParseError) as exc_info:
                storage.read_with_metadata(Path("test.jsonl"))
            
            # Assert: Error type indicates missing header (not a dict with _meta)
            assert exc_info.value.error_type == "missing_header", (
                f"Expected error_type 'missing_header', got '{exc_info.value.error_type}'"
            )
            assert exc_info.value.line_number == 1, (
                f"Error should reference line 1, got {exc_info.value.line_number}"
            )
    
    def test_property_32_empty_file_raises_parse_error(self):
        """
        Feature: ner-backoffice-api, Property 32: Metadata header structure validation
        
        For an empty JSONL file, the system should raise a ParseError
        indicating the file is empty or missing metadata header.
        
        Validates: Requirements 8.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Create empty file
            test_file.touch()
            
            storage = JSONLStorage(base_path=Path(tmpdir))
            
            # Should raise ParseError
            with pytest.raises(ParseError) as exc_info:
                storage.read_with_metadata(Path("test.jsonl"))
            
            # Assert: Error type indicates empty file
            assert exc_info.value.error_type == "empty_file", (
                f"Expected error_type 'empty_file', got '{exc_info.value.error_type}'"
            )
