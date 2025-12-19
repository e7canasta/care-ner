"""
Property-based tests for project creation.

Feature: ner-backoffice-api
"""

import pytest
import tempfile
from pathlib import Path
from hypothesis import given, strategies as st, settings

from care.ner.server.application.use_cases.create_project import (
    CreateProjectUseCase,
    CreateProjectCommand,
)
from care.ner.server.infrastructure.repositories.filesystem_project_repository import (
    FileSystemProjectRepository,
)
from care.ner.server.infrastructure.repositories.filesystem_dataset_repository import (
    FileSystemDatasetRepository,
)
from care.ner.server.infrastructure.storage.filesystem import FileSystemAdapter


# ============================================================
# Hypothesis Strategies
# ============================================================

@st.composite
def valid_entity_class(draw):
    """Generate a valid entity class dictionary."""
    # Generate uppercase code matching ^[A-Z][A-Z0-9_]*$
    # First character must be A-Z
    first_char = draw(st.sampled_from('ABCDEFGHIJKLMNOPQRSTUVWXYZ'))
    
    # Remaining characters can be A-Z, 0-9, or _
    code_length = draw(st.integers(min_value=1, max_value=9))  # 1-9 more chars (total 2-10)
    remaining_chars = draw(st.text(
        alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_',
        min_size=code_length,
        max_size=code_length
    ))
    
    code = first_char + remaining_chars
    
    # Generate non-empty label
    label = draw(st.text(min_size=1, max_size=50).filter(lambda x: x.strip()))
    
    # Generate valid hex color
    color = draw(st.from_regex(r'#[0-9A-F]{6}', fullmatch=True))
    
    return {
        "code": code,
        "label": label,
        "color": color,
    }


@st.composite
def valid_project_command(draw):
    """Generate a valid CreateProjectCommand."""
    # Generate project name
    name = draw(st.text(min_size=1, max_size=100).filter(lambda x: x.strip()))
    
    # Generate 1-5 unique entity classes
    num_classes = draw(st.integers(min_value=1, max_value=5))
    entity_classes = []
    used_codes = set()
    
    for _ in range(num_classes):
        ec = draw(valid_entity_class())
        # Ensure unique codes
        while ec["code"] in used_codes:
            ec = draw(valid_entity_class())
        used_codes.add(ec["code"])
        entity_classes.append(ec)
    
    # Optional description
    description = draw(st.one_of(
        st.none(),
        st.text(min_size=0, max_size=200)
    ))
    
    # Optional sentences (exclude line-breaking characters and invalid UTF-8)
    # Exclude: \n (LF), \r (CR), \v (VT), \f (FF), line/paragraph separators, surrogates
    sentences = draw(st.one_of(
        st.none(),
        st.lists(
            st.text(
                alphabet=st.characters(
                    blacklist_characters='\r\n\v\f\x1c\x1d\x1e\x1f\x85\u2028\u2029',
                    blacklist_categories=('Cs',)  # Surrogate characters
                ),
                min_size=1, 
                max_size=200
            ).filter(lambda x: x.strip()),
            min_size=0,
            max_size=10
        )
    ))
    
    return CreateProjectCommand(
        name=name,
        entity_classes=entity_classes,
        description=description,
        sentences=sentences,
    )


# ============================================================
# Property Tests
# ============================================================

class TestProjectCreationProperties:
    """Property-based tests for project creation."""
    
    @settings(max_examples=100)
    @given(command=valid_project_command())
    def test_property_1_project_creation_generates_valid_file_structure(
        self, 
        command: CreateProjectCommand,
    ):
        """
        Property 1: Project creation generates valid file structure
        
        For any valid project creation request, the system should generate 
        a complete directory structure with project.json, annotations/ 
        directory, and proper metadata.
        
        Validates: Requirements 1.1
        """
        # Arrange - Create temp directory for this test run
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_storage_path = Path(tmpdir)
            fs = FileSystemAdapter(temp_storage_path)
            project_repo = FileSystemProjectRepository(fs)
            dataset_repo = FileSystemDatasetRepository(fs)
            use_case = CreateProjectUseCase(project_repo, dataset_repo)
            
            # Act
            project = use_case.execute(command)
        
            # Assert: Project directory exists
            project_dir = temp_storage_path / "projects" / str(project.id)
            assert project_dir.exists(), "Project directory should exist"
            assert project_dir.is_dir(), "Project path should be a directory"
            
            # Assert: project.json exists and is valid
            project_file = project_dir / "project.json"
            assert project_file.exists(), "project.json should exist"
            assert project_file.is_file(), "project.json should be a file"
            
            # Assert: project.json contains valid metadata
            project_data = fs.read_json(project_file)
            assert "id" in project_data, "project.json should contain id"
            assert "name" in project_data, "project.json should contain name"
            assert "state" in project_data, "project.json should contain state"
            assert "entity_classes" in project_data, "project.json should contain entity_classes"
            assert "created_at" in project_data, "project.json should contain created_at"
            assert "updated_at" in project_data, "project.json should contain updated_at"
            
            # Assert: Entity classes match command
            assert len(project_data["entity_classes"]) == len(command.entity_classes)
            for ec_data, ec_cmd in zip(project_data["entity_classes"], command.entity_classes):
                assert ec_data["code"] == ec_cmd["code"]
                assert ec_data["label"] == ec_cmd["label"]
                assert ec_data["color"] == ec_cmd["color"]
            
            # Assert: annotations/ directory exists
            annotations_dir = project_dir / "annotations"
            assert annotations_dir.exists(), "annotations/ directory should exist"
            assert annotations_dir.is_dir(), "annotations/ should be a directory"
            
            # Assert: If sentences provided, dataset should exist
            if command.sentences:
                sentences_file = project_dir / "sentences.txt"
                assert sentences_file.exists(), "sentences.txt should exist when sentences provided"
                assert project_data["dataset_ref"] == "sentences.txt"
                
                # Verify sentences content
                # Note: Dataset strips whitespace from sentences, so compare stripped versions
                lines = fs.read_lines(sentences_file)
                expected_sentences = [s.strip() for s in command.sentences if s.strip()]
                assert len(lines) == len(expected_sentences)
                for line, sentence in zip(lines, expected_sentences):
                    assert line == sentence
            
            # Assert: Project state is draft by default
            assert project_data["state"] == "draft"
            
            # Assert: Project name matches command
            assert project_data["name"] == command.name
            
            # Assert: Description matches if provided
            if command.description is not None:
                assert project_data["description"] == command.description
