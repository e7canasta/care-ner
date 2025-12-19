"""
Pytest configuration and fixtures for NER Backoffice API tests.
"""

import pytest
import tempfile
from pathlib import Path
from hypothesis import settings, Verbosity

# Configure Hypothesis for property-based testing
settings.register_profile("ci", max_examples=100)
settings.register_profile("dev", max_examples=20)
settings.register_profile("debug", max_examples=10, verbosity=Verbosity.verbose)
settings.load_profile("dev")


@pytest.fixture
def temp_storage_path():
    """Create a temporary directory for file storage tests."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def sample_entity_classes():
    """Sample entity classes for testing."""
    return [
        {"code": "PER", "label": "Person", "color": "#FF5733"},
        {"code": "ORG", "label": "Organization", "color": "#33FF57"},
        {"code": "LOC", "label": "Location", "color": "#3357FF"},
    ]


@pytest.fixture
def sample_sentences():
    """Sample sentences for testing."""
    return [
        "John works at Apple in California.",
        "Microsoft announced new products yesterday.",
        "The meeting is scheduled for tomorrow.",
    ]


@pytest.fixture
def sample_annotations():
    """Sample annotations for testing."""
    return [
        {
            "line": 1,
            "text": "John works at Apple in California.",
            "entities": [[0, 4, "PER"], [14, 19, "ORG"], [23, 33, "LOC"]]
        },
        {
            "line": 2,
            "text": "Microsoft announced new products yesterday.",
            "entities": [[0, 9, "ORG"]]
        }
    ]
