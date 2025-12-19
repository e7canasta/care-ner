"""
Property-based tests for JSONL serialization round-trip.

Feature: ner-backoffice-api, Property 25: Serialization round-trip consistency
Validates: Requirements 6.5, 8.3
"""

import pytest
import tempfile
from pathlib import Path
from hypothesis import given, strategies as st, settings, assume

from care.ner.server.infrastructure.storage.jsonl_storage import JSONLStorage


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
