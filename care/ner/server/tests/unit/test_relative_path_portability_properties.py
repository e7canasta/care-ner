"""
Property-based tests for relative path portability.

Feature: ner-backoffice-api, Property 26: Relative path portability
Validates: Requirements 7.1

WHEN se crea cualquier archivo THEN el NER_API SHALL usar rutas relativas sin dependencias externas
"""

import pytest
import tempfile
import shutil
import json
from pathlib import Path
from hypothesis import given, strategies as st, settings, assume

from care.ner.server.infrastructure.storage.filesystem import FileSystemAdapter
from care.ner.server.infrastructure.storage.jsonl_storage import JSONLStorage
from care.ner.server.infrastructure.repositories.filesystem_project_repository import (
    FileSystemProjectRepository,
)
from care.ner.server.infrastructure.repositories.filesystem_dataset_repository import (
    FileSystemDatasetRepository,
)
from care.ner.server.application.use_cases.create_project import (
    CreateProjectUseCase,
    CreateProjectCommand,
)


# ============================================================
# Hypothesis Strategies
# ============================================================

@st.composite
def valid_entity_class(draw):
    """Generate a valid entity class dictionary."""
    first_char = draw(st.sampled_from('ABCDEFGHIJKLMNOPQRSTUVWXYZ'))
    code_length = draw(st.integers(min_value=1, max_value=9))
    remaining_chars = draw(st.text(
        alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_',
        min_size=code_length,
        max_size=code_length
    ))
    code = first_char + remaining_chars
    label = draw(st.text(min_size=1, max_size=50).filter(lambda x: x.strip()))
    color = draw(st.from_regex(r'#[0-9A-F]{6}', fullmatch=True))
    
    return {"code": code, "label": label, "color": color}


@st.composite
def valid_project_command(draw):
    """Generate a valid CreateProjectCommand."""
    name = draw(st.text(min_size=1, max_size=100).filter(lambda x: x.strip()))
    
    num_classes = draw(st.integers(min_value=1, max_value=3))
    entity_classes = []
    used_codes = set()
    
    for _ in range(num_classes):
        ec = draw(valid_entity_class())
        while ec["code"] in used_codes:
            ec = draw(valid_entity_class())
        used_codes.add(ec["code"])
        entity_classes.append(ec)
    
    sentences = draw(st.one_of(
        st.none(),
        st.lists(
            st.text(
                alphabet=st.characters(
                    blacklist_characters='\r\n\v\f\x1c\x1d\x1e\x1f\x85\u2028\u2029',
                    blacklist_categories=('Cs',)
                ),
                min_size=1, 
                max_size=100
            ).filter(lambda x: x.strip()),
            min_size=1,
            max_size=5
        )
    ))
    
    return CreateProjectCommand(
        name=name,
        entity_classes=entity_classes,
        description=None,
        sentences=sentences,
    )


@st.composite
def valid_relative_path_parts(draw):
    """Generate valid relative path parts (no absolute paths, no ..)."""
    # Generate 1-3 path components
    num_parts = draw(st.integers(min_value=1, max_value=3))
    parts = []
    
    for _ in range(num_parts):
        # Generate safe path component (alphanumeric + underscore + hyphen)
        part = draw(st.text(
            alphabet='abcdefghijklmnopqrstuvwxyz0123456789_-',
            min_size=1,
            max_size=20
        ).filter(lambda x: x.strip() and x not in ('.', '..')))
        parts.append(part)
    
    return parts


@st.composite
def valid_json_content(draw):
    """Generate valid JSON-serializable content."""
    return draw(st.dictionaries(
        st.text(min_size=1, max_size=20).filter(lambda x: x.strip()),
        st.one_of(
            st.text(max_size=50),
            st.integers(min_value=-1000, max_value=1000),
            st.booleans(),
        ),
        min_size=1,
        max_size=5
    ))


# ============================================================
# Property Tests
# ============================================================

class TestRelativePathPortabilityProperties:
    """
    Property-based tests for relative path portability.
    
    Feature: ner-backoffice-api, Property 26: Relative path portability
    Validates: Requirements 7.1
    """
    
    @settings(max_examples=100)
    @given(
        path_parts=valid_relative_path_parts(),
        content=valid_json_content()
    )
    def test_property_26_json_files_contain_no_absolute_paths(
        self,
        path_parts: list[str],
        content: dict,
    ):
        """
        Feature: ner-backoffice-api, Property 26: Relative path portability
        
        For any JSON file created by FileSystemAdapter, the file content
        should not contain absolute paths from the original base_path.
        
        Validates: Requirements 7.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            base_path = Path(tmpdir)
            fs = FileSystemAdapter(base_path)
            
            # Create file path from parts
            file_path = "/".join(path_parts) + ".json"
            
            # Write JSON content
            fs.write_json(file_path, content)
            
            # Read raw file content
            full_path = base_path / file_path
            raw_content = full_path.read_text(encoding='utf-8')
            
            # Assert: File content does not contain the absolute base path
            assert str(base_path) not in raw_content, (
                f"JSON file should not contain absolute base path.\n"
                f"Base path: {base_path}\n"
                f"File content: {raw_content}"
            )
    
    @settings(max_examples=100)
    @given(command=valid_project_command())
    def test_property_26_project_files_use_relative_references(
        self,
        command: CreateProjectCommand,
    ):
        """
        Feature: ner-backoffice-api, Property 26: Relative path portability
        
        For any project created, all internal file references (like dataset_ref)
        should use relative paths, not absolute paths.
        
        Validates: Requirements 7.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            base_path = Path(tmpdir)
            fs = FileSystemAdapter(base_path)
            project_repo = FileSystemProjectRepository(fs)
            dataset_repo = FileSystemDatasetRepository(fs)
            use_case = CreateProjectUseCase(project_repo, dataset_repo)
            
            # Create project
            project = use_case.execute(command)
            
            # Read project.json
            project_file = base_path / "projects" / str(project.id) / "project.json"
            project_data = json.loads(project_file.read_text(encoding='utf-8'))
            
            # Assert: dataset_ref is relative (if present)
            if project_data.get("dataset_ref"):
                dataset_ref = project_data["dataset_ref"]
                assert not Path(dataset_ref).is_absolute(), (
                    f"dataset_ref should be relative, got: {dataset_ref}"
                )
                assert str(base_path) not in dataset_ref, (
                    f"dataset_ref should not contain base path.\n"
                    f"Base path: {base_path}\n"
                    f"dataset_ref: {dataset_ref}"
                )
            
            # Assert: No field in project.json contains absolute base path
            raw_content = project_file.read_text(encoding='utf-8')
            assert str(base_path) not in raw_content, (
                f"project.json should not contain absolute base path.\n"
                f"Base path: {base_path}\n"
                f"Content: {raw_content}"
            )
    
    @settings(max_examples=100)
    @given(command=valid_project_command())
    def test_property_26_project_portable_after_copy(
        self,
        command: CreateProjectCommand,
    ):
        """
        Feature: ner-backoffice-api, Property 26: Relative path portability
        
        For any project created, copying the project directory to a new location
        should result in a fully functional project that can be loaded without
        any path-related errors.
        
        Validates: Requirements 7.1
        """
        # Skip if no sentences (simpler test case)
        assume(command.sentences is not None and len(command.sentences) > 0)
        
        with tempfile.TemporaryDirectory() as tmpdir1:
            with tempfile.TemporaryDirectory() as tmpdir2:
                # Create project in first location
                base_path1 = Path(tmpdir1)
                fs1 = FileSystemAdapter(base_path1)
                project_repo1 = FileSystemProjectRepository(fs1)
                dataset_repo1 = FileSystemDatasetRepository(fs1)
                use_case1 = CreateProjectUseCase(project_repo1, dataset_repo1)
                
                project = use_case1.execute(command)
                project_id = str(project.id)
                
                # Copy project to second location
                src_project_dir = base_path1 / "projects" / project_id
                base_path2 = Path(tmpdir2)
                dst_projects_dir = base_path2 / "projects"
                dst_projects_dir.mkdir(parents=True, exist_ok=True)
                dst_project_dir = dst_projects_dir / project_id
                shutil.copytree(src_project_dir, dst_project_dir)
                
                # Load project from new location
                fs2 = FileSystemAdapter(base_path2)
                project_repo2 = FileSystemProjectRepository(fs2)
                dataset_repo2 = FileSystemDatasetRepository(fs2)
                
                # Assert: Project can be loaded from new location
                loaded_project = project_repo2.find_by_id(project_id)
                assert loaded_project is not None, (
                    "Project should be loadable from copied location"
                )
                
                # Assert: Project data matches original
                assert loaded_project.name == project.name
                assert len(loaded_project.entity_classes) == len(project.entity_classes)
                
                # Assert: Dataset can be loaded from new location (if exists)
                if project.dataset_ref:
                    loaded_dataset = dataset_repo2.find_by_id(project_id)
                    assert loaded_dataset is not None, (
                        "Dataset should be loadable from copied location"
                    )
                    # Verify sentence count matches
                    assert loaded_dataset.lines_count == len(command.sentences)
    
    @settings(max_examples=100)
    @given(
        path_parts=valid_relative_path_parts(),
        text_content=st.text(min_size=1, max_size=200).filter(lambda x: x.strip())
    )
    def test_property_26_text_files_contain_no_absolute_paths(
        self,
        path_parts: list[str],
        text_content: str,
    ):
        """
        Feature: ner-backoffice-api, Property 26: Relative path portability
        
        For any text file created by FileSystemAdapter, the file content
        should not contain absolute paths from the original base_path.
        
        Validates: Requirements 7.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            base_path = Path(tmpdir)
            fs = FileSystemAdapter(base_path)
            
            # Create file path from parts
            file_path = "/".join(path_parts) + ".txt"
            
            # Write text content
            fs.write_text(file_path, text_content)
            
            # Read raw file content
            full_path = base_path / file_path
            raw_content = full_path.read_text(encoding='utf-8')
            
            # Assert: File content does not contain the absolute base path
            # (This is trivially true for user content, but validates the adapter
            # doesn't inject paths)
            assert str(base_path) not in raw_content, (
                f"Text file should not contain absolute base path.\n"
                f"Base path: {base_path}\n"
                f"File content: {raw_content}"
            )
    
    @settings(max_examples=100)
    @given(
        metadata=st.fixed_dictionaries({
            "source": st.text(min_size=1, max_size=20).filter(lambda x: x.strip()),
            "version": st.text(min_size=1, max_size=10).filter(lambda x: x.strip()),
        }),
        records=st.lists(
            st.fixed_dictionaries({
                "line": st.integers(min_value=1, max_value=100),
                "text": st.text(min_size=1, max_size=100).filter(lambda x: x.strip()),
                "entities": st.just([]),
            }),
            min_size=0,
            max_size=5
        )
    )
    def test_property_26_jsonl_files_contain_no_absolute_paths(
        self,
        metadata: dict,
        records: list[dict],
    ):
        """
        Feature: ner-backoffice-api, Property 26: Relative path portability
        
        For any JSONL file created by JSONLStorage, the file content
        should not contain absolute paths from the original base_path.
        
        Validates: Requirements 7.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            base_path = Path(tmpdir)
            storage = JSONLStorage(base_path=base_path)
            
            # Write JSONL file
            test_file = Path("test.jsonl")
            storage.write_with_metadata(test_file, metadata, records)
            
            # Read raw file content
            full_path = base_path / test_file
            raw_content = full_path.read_text(encoding='utf-8')
            
            # Assert: File content does not contain the absolute base path
            assert str(base_path) not in raw_content, (
                f"JSONL file should not contain absolute base path.\n"
                f"Base path: {base_path}\n"
                f"File content: {raw_content}"
            )
    
    @settings(max_examples=100)
    @given(path_parts=valid_relative_path_parts())
    def test_property_26_resolve_returns_path_under_base(
        self,
        path_parts: list[str],
    ):
        """
        Feature: ner-backoffice-api, Property 26: Relative path portability
        
        For any relative path parts, the resolve method should return
        a path that is under the base_path (no path traversal).
        
        Validates: Requirements 7.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            base_path = Path(tmpdir)
            fs = FileSystemAdapter(base_path)
            
            # Resolve path
            resolved = fs.resolve(*path_parts)
            
            # Assert: Resolved path is under base_path
            try:
                resolved.relative_to(base_path)
            except ValueError:
                pytest.fail(
                    f"Resolved path should be under base_path.\n"
                    f"Base path: {base_path}\n"
                    f"Resolved: {resolved}"
                )
    
    @settings(max_examples=100)
    @given(path_parts=valid_relative_path_parts())
    def test_property_26_relative_to_base_produces_relative_path(
        self,
        path_parts: list[str],
    ):
        """
        Feature: ner-backoffice-api, Property 26: Relative path portability
        
        For any path under base_path, relative_to_base should return
        a relative path (not absolute).
        
        Validates: Requirements 7.1
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            base_path = Path(tmpdir)
            fs = FileSystemAdapter(base_path)
            
            # Create absolute path under base
            absolute_path = fs.resolve(*path_parts)
            
            # Get relative path
            relative_path = fs.relative_to_base(absolute_path)
            
            # Assert: Result is not absolute
            assert not relative_path.is_absolute(), (
                f"relative_to_base should return relative path.\n"
                f"Input: {absolute_path}\n"
                f"Result: {relative_path}"
            )
            
            # Assert: Joining base with relative gives back original
            reconstructed = base_path / relative_path
            assert reconstructed == absolute_path, (
                f"base_path / relative should equal original.\n"
                f"Original: {absolute_path}\n"
                f"Reconstructed: {reconstructed}"
            )
