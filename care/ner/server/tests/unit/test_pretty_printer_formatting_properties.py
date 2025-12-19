"""
Property-based tests for pretty printer formatting.

Feature: ner-backoffice-api, Property 31: Pretty printer formatting
Validates: Requirements 8.2

Tests that serialized data to JSONL/JSON format is human-readable with proper
formatting when pretty printing is enabled, while maintaining round-trip consistency.
"""

import pytest
import json
from hypothesis import given, strategies as st, settings

from care.ner.server.infrastructure.storage.jsonl_storage import JSONLStorage
from care.ner.server.domain.value_objects import SpacyFormat, SpacyExample


# ============================================================
# Hypothesis Strategies
# ============================================================

@st.composite
def valid_entity_label(draw):
    """Generate a valid entity label (uppercase alphanumeric)."""
    return draw(st.text(
        alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_',
        min_size=2,
        max_size=10
    ).filter(lambda x: x[0].isalpha() if x else False))


@st.composite
def valid_text_with_entities(draw):
    """
    Generate valid text with non-overlapping entity annotations.
    
    Returns (text, entities) where entities is a list of (start, end, label) tuples.
    """
    text = draw(st.text(
        alphabet=st.characters(whitelist_categories=('L', 'N', 'P', 'Z')),
        min_size=5,
        max_size=200
    ).filter(lambda x: x.strip()))
    
    text_len = len(text)
    if text_len < 2:
        return text, []
    
    num_entities = draw(st.integers(min_value=0, max_value=min(5, text_len // 3)))
    entities = []
    used_ranges = []
    
    for _ in range(num_entities):
        attempts = 0
        while attempts < 10:
            start = draw(st.integers(min_value=0, max_value=text_len - 2))
            max_end = min(text_len, start + 20)
            end = draw(st.integers(min_value=start + 1, max_value=max_end))
            
            overlaps = any(
                not (end <= existing_start or start >= existing_end)
                for existing_start, existing_end in used_ranges
            )
            
            if not overlaps:
                label = draw(valid_entity_label())
                entities.append((start, end, label))
                used_ranges.append((start, end))
                break
            attempts += 1
    
    return text, entities


@st.composite
def valid_spacy_example(draw):
    """Generate a valid SpaCy example."""
    text, entities = draw(valid_text_with_entities())
    line = draw(st.one_of(st.none(), st.integers(min_value=1, max_value=10000)))
    
    return SpacyExample(
        text=text,
        entities=tuple(entities),
        line=line
    )


@st.composite
def valid_spacy_format(draw):
    """Generate a valid SpaCy format with examples and metadata."""
    examples = draw(st.lists(valid_spacy_example(), min_size=0, max_size=10))
    
    meta = {}
    if draw(st.booleans()):
        meta["source"] = draw(st.text(min_size=1, max_size=30).filter(lambda x: x.strip()))
    if draw(st.booleans()):
        meta["version"] = draw(st.text(min_size=1, max_size=20).filter(lambda x: x.strip()))
    
    return SpacyFormat(examples=tuple(examples), meta=meta)


# JSON-serializable primitive values
json_primitives = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-2**53, max_value=2**53),
    st.floats(allow_nan=False, allow_infinity=False),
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
def valid_record(draw):
    """Generate a valid JSON record for JSONL formatting."""
    return draw(st.dictionaries(
        st.text(min_size=1, max_size=20).filter(lambda x: x.strip() and x != "_meta"),
        json_value(max_depth=2),
        min_size=1,
        max_size=10
    ))


# ============================================================
# Property Tests
# ============================================================

class TestPrettyPrinterFormattingProperties:
    """
    Property-based tests for pretty printer formatting.
    
    Feature: ner-backoffice-api, Property 31: Pretty printer formatting
    Validates: Requirements 8.2
    """
    
    @settings(max_examples=100)
    @given(spacy_format=valid_spacy_format())
    def test_property_31_spacy_pretty_print_contains_indentation(
        self,
        spacy_format: SpacyFormat,
    ):
        """
        Feature: ner-backoffice-api, Property 31: Pretty printer formatting
        
        For any valid SpaCy format, pretty printing should produce output
        with proper indentation (multiple lines with spaces).
        
        Validates: Requirements 8.2
        """
        # Act: Serialize with pretty printing
        pretty_json = spacy_format.to_json(pretty=True)
        
        # Assert: Output contains newlines (multi-line format)
        assert '\n' in pretty_json, (
            "Pretty-printed JSON should contain newlines for readability"
        )
        
        # Assert: Output contains indentation (spaces at start of lines)
        lines = pretty_json.split('\n')
        indented_lines = [line for line in lines if line.startswith('  ')]
        
        # If there's any content (examples or meta), there should be indentation
        if spacy_format.examples or spacy_format.meta:
            assert len(indented_lines) > 0, (
                "Pretty-printed JSON should have indented lines for nested content"
            )
    
    @settings(max_examples=100)
    @given(spacy_format=valid_spacy_format())
    def test_property_31_spacy_pretty_print_round_trip(
        self,
        spacy_format: SpacyFormat,
    ):
        """
        Feature: ner-backoffice-api, Property 31: Pretty printer formatting
        
        For any valid SpaCy format, pretty-printed output should parse back
        to an equivalent SpacyFormat object (round-trip consistency).
        
        Validates: Requirements 8.2
        """
        # Act: Serialize with pretty printing and parse back
        pretty_json = spacy_format.to_json(pretty=True)
        parsed = SpacyFormat.from_json(pretty_json)
        
        # Assert: Round-trip produces equivalent format
        assert parsed.example_count == spacy_format.example_count, (
            f"Example count should match after pretty-print round-trip.\n"
            f"Original: {spacy_format.example_count}\n"
            f"Parsed: {parsed.example_count}"
        )
        
        assert parsed.entity_count == spacy_format.entity_count, (
            f"Entity count should match after pretty-print round-trip.\n"
            f"Original: {spacy_format.entity_count}\n"
            f"Parsed: {parsed.entity_count}"
        )
        
        assert parsed.meta == spacy_format.meta, (
            f"Metadata should match after pretty-print round-trip.\n"
            f"Original: {spacy_format.meta}\n"
            f"Parsed: {parsed.meta}"
        )
        
        for i, (original, parsed_ex) in enumerate(zip(spacy_format.examples, parsed.examples)):
            assert parsed_ex.text == original.text, (
                f"Example {i} text should match after round-trip"
            )
            assert parsed_ex.entities == original.entities, (
                f"Example {i} entities should match after round-trip"
            )
    
    @settings(max_examples=100)
    @given(spacy_format=valid_spacy_format())
    def test_property_31_pretty_vs_compact_produce_equivalent_data(
        self,
        spacy_format: SpacyFormat,
    ):
        """
        Feature: ner-backoffice-api, Property 31: Pretty printer formatting
        
        For any valid SpaCy format, both pretty and compact serialization
        should produce equivalent data when parsed.
        
        Validates: Requirements 8.2
        """
        # Act: Serialize both ways
        compact_json = spacy_format.to_json(pretty=False)
        pretty_json = spacy_format.to_json(pretty=True)
        
        # Parse both
        from_compact = SpacyFormat.from_json(compact_json)
        from_pretty = SpacyFormat.from_json(pretty_json)
        
        # Assert: Both produce equivalent results
        assert from_compact.example_count == from_pretty.example_count
        assert from_compact.entity_count == from_pretty.entity_count
        assert from_compact.meta == from_pretty.meta
        
        for compact_ex, pretty_ex in zip(from_compact.examples, from_pretty.examples):
            assert compact_ex.text == pretty_ex.text
            assert compact_ex.entities == pretty_ex.entities
    
    @settings(max_examples=100)
    @given(record=valid_record())
    def test_property_31_jsonl_format_record_pretty_contains_indentation(
        self,
        record: dict,
    ):
        """
        Feature: ner-backoffice-api, Property 31: Pretty printer formatting
        
        For any valid record, JSONLStorage.format_record with pretty=True
        should produce output with proper indentation.
        
        Validates: Requirements 8.2
        """
        # Act: Format with pretty printing
        pretty_output = JSONLStorage.format_record(record, pretty=True)
        
        # Assert: Output contains newlines for nested structures
        if any(isinstance(v, (dict, list)) for v in record.values()):
            assert '\n' in pretty_output, (
                "Pretty-printed record with nested structures should contain newlines"
            )
            
            # Check for indentation
            lines = pretty_output.split('\n')
            indented_lines = [line for line in lines if line.startswith('  ')]
            assert len(indented_lines) > 0, (
                "Pretty-printed record should have indented lines for nested content"
            )
    
    @settings(max_examples=100)
    @given(record=valid_record())
    def test_property_31_jsonl_format_record_pretty_round_trip(
        self,
        record: dict,
    ):
        """
        Feature: ner-backoffice-api, Property 31: Pretty printer formatting
        
        For any valid record, pretty-formatted output should parse back
        to an equivalent record (round-trip consistency).
        
        Validates: Requirements 8.2
        """
        # Act: Format with pretty printing and parse back
        pretty_output = JSONLStorage.format_record(record, pretty=True)
        parsed = JSONLStorage.parse_record(pretty_output)
        
        # Assert: Round-trip produces equivalent record
        assert parsed == record, (
            f"Record should round-trip through pretty format/parse.\n"
            f"Original: {record}\n"
            f"Pretty: {pretty_output}\n"
            f"Parsed: {parsed}"
        )
    
    @settings(max_examples=100)
    @given(record=valid_record())
    def test_property_31_jsonl_pretty_vs_compact_produce_equivalent_data(
        self,
        record: dict,
    ):
        """
        Feature: ner-backoffice-api, Property 31: Pretty printer formatting
        
        For any valid record, both pretty and compact formatting should
        produce equivalent data when parsed.
        
        Validates: Requirements 8.2
        """
        # Act: Format both ways
        compact_output = JSONLStorage.format_record(record, pretty=False)
        pretty_output = JSONLStorage.format_record(record, pretty=True)
        
        # Parse both
        from_compact = JSONLStorage.parse_record(compact_output)
        from_pretty = JSONLStorage.parse_record(pretty_output)
        
        # Assert: Both produce equivalent results
        assert from_compact == from_pretty, (
            f"Compact and pretty formats should parse to equivalent data.\n"
            f"From compact: {from_compact}\n"
            f"From pretty: {from_pretty}"
        )
    
    @settings(max_examples=100)
    @given(spacy_format=valid_spacy_format())
    def test_property_31_pretty_output_is_valid_json(
        self,
        spacy_format: SpacyFormat,
    ):
        """
        Feature: ner-backoffice-api, Property 31: Pretty printer formatting
        
        For any valid SpaCy format, pretty-printed output should be valid JSON
        that can be parsed by standard JSON parser.
        
        Validates: Requirements 8.2
        """
        # Act: Serialize with pretty printing
        pretty_json = spacy_format.to_json(pretty=True)
        
        # Assert: Output is valid JSON
        try:
            parsed = json.loads(pretty_json)
            assert isinstance(parsed, dict), "Parsed JSON should be a dictionary"
            assert "examples" in parsed, "Parsed JSON should have 'examples' key"
            assert "meta" in parsed, "Parsed JSON should have 'meta' key"
        except json.JSONDecodeError as e:
            pytest.fail(f"Pretty-printed output is not valid JSON: {e}")
    
    def test_property_31_empty_spacy_format_pretty_print(self):
        """
        Feature: ner-backoffice-api, Property 31: Pretty printer formatting
        
        An empty SpaCy format should pretty-print correctly with proper structure.
        
        Validates: Requirements 8.2
        """
        # Arrange
        empty_format = SpacyFormat.empty()
        
        # Act: Pretty print
        pretty_json = empty_format.to_json(pretty=True)
        
        # Assert: Valid structure
        assert '\n' in pretty_json, "Pretty output should have newlines"
        
        parsed = json.loads(pretty_json)
        assert parsed["examples"] == []
        assert parsed["meta"] == {}
    
    def test_property_31_nested_structure_indentation_depth(self):
        """
        Feature: ner-backoffice-api, Property 31: Pretty printer formatting
        
        Nested structures should have increasing indentation levels.
        
        Validates: Requirements 8.2
        """
        # Arrange: Create format with nested structure
        example = SpacyExample(
            text="Test sentence",
            entities=((0, 4, "TEST"),),
            line=1
        )
        spacy_format = SpacyFormat(
            examples=(example,),
            meta={"nested": {"key": "value"}}
        )
        
        # Act: Pretty print
        pretty_json = spacy_format.to_json(pretty=True)
        
        # Assert: Multiple indentation levels exist
        lines = pretty_json.split('\n')
        indent_levels = set()
        for line in lines:
            stripped = line.lstrip()
            if stripped:
                indent = len(line) - len(stripped)
                indent_levels.add(indent)
        
        # Should have at least 3 levels: 0, 2, 4 (or similar)
        assert len(indent_levels) >= 3, (
            f"Pretty output should have multiple indentation levels.\n"
            f"Found levels: {sorted(indent_levels)}\n"
            f"Output:\n{pretty_json}"
        )

