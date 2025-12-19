"""
Property-based tests for backup portability.

Feature: ner-backoffice-api, Property 27: Backup portability
Validates: Requirements 7.2, 7.3

WHEN se respalda un proyecto THEN el NER_API SHALL permitir copiar el directorio completo como backup funcional
WHEN se restaura desde backup THEN el NER_API SHALL funcionar inmediatamente sin configuración adicional
"""

import pytest
import tempfile
import shutil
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
from care.ner.server.infrastructure.repositories.filesystem_annotation_repository import (
    FileSystemAnnotationRepository,
)
from care.ner.server.application.use_cases.create_project import (
    CreateProjectUseCase,
    CreateProjectCommand,
)
from care.ner.server.domain.aggregates.annotation_version import (
    AnnotationVersion,
    Annotation,
)
from care.ner.server.domain.value_objects import AnnotationState, EntityTuple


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
    """Generate a valid CreateProjectCommand with sentences."""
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
    
    # Always include sentences for backup testing
    sentences = draw(st.lists(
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
    ))
    
    return CreateProjectCommand(
        name=name,
        entity_classes=entity_classes,
        description=None,
        sentences=sentences,
    )



@st.composite
def valid_annotation(draw, sentence_text: str, entity_labels: list[str]):
    """Generate a valid annotation for a sentence."""
    if not entity_labels or len(sentence_text) < 2:
        return Annotation(
            line=1,
            text=sentence_text,
            entities=[]
        )
    
    # Generate 0-3 entities
    num_entities = draw(st.integers(min_value=0, max_value=min(3, len(sentence_text) // 2)))
    entities = []
    
    for _ in range(num_entities):
        # Generate valid offsets
        max_start = len(sentence_text) - 1
        start = draw(st.integers(min_value=0, max_value=max_start))
        end = draw(st.integers(min_value=start + 1, max_value=len(sentence_text)))
        label = draw(st.sampled_from(entity_labels))
        entities.append(EntityTuple(start=start, end=end, label=label))
    
    return Annotation(
        line=1,
        text=sentence_text,
        entities=entities
    )


# ============================================================
# Property Tests
# ============================================================

class TestBackupPortabilityProperties:
    """
    Property-based tests for backup portability.
    
    Feature: ner-backoffice-api, Property 27: Backup portability
    Validates: Requirements 7.2, 7.3
    """
    
    @settings(max_examples=100)
    @given(command=valid_project_command())
    def test_property_27_project_backup_is_functional(
        self,
        command: CreateProjectCommand,
    ):
        """
        Feature: ner-backoffice-api, Property 27: Backup portability
        
        For any project directory, copying it to another location should
        result in a fully functional project without configuration.
        
        Validates: Requirements 7.2, 7.3
        """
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
                
                # Copy entire project directory to backup location
                src_project_dir = base_path1 / "projects" / project_id
                base_path2 = Path(tmpdir2)
                dst_projects_dir = base_path2 / "projects"
                dst_projects_dir.mkdir(parents=True, exist_ok=True)
                dst_project_dir = dst_projects_dir / project_id
                shutil.copytree(src_project_dir, dst_project_dir)
                
                # Create new repositories pointing to backup location
                fs2 = FileSystemAdapter(base_path2)
                project_repo2 = FileSystemProjectRepository(fs2)
                dataset_repo2 = FileSystemDatasetRepository(fs2)
                
                # Assert: Project can be loaded from backup
                loaded_project = project_repo2.find_by_id(project_id)
                assert loaded_project is not None, (
                    "Project should be loadable from backup location"
                )
                
                # Assert: Project data matches original
                assert loaded_project.name == project.name
                assert loaded_project.state == project.state
                assert len(loaded_project.entity_classes) == len(project.entity_classes)
                
                for orig_ec, loaded_ec in zip(
                    project.entity_classes, 
                    loaded_project.entity_classes
                ):
                    assert orig_ec.code == loaded_ec.code
                    assert orig_ec.label == loaded_ec.label
                    assert orig_ec.color == loaded_ec.color
                
                # Assert: Dataset can be loaded from backup
                loaded_dataset = dataset_repo2.find_by_id(project_id)
                assert loaded_dataset is not None, (
                    "Dataset should be loadable from backup location"
                )
                
                # Assert: Dataset content matches
                assert loaded_dataset.lines_count == len(command.sentences)
    
    @settings(max_examples=100)
    @given(command=valid_project_command())
    def test_property_27_backup_with_annotations_is_functional(
        self,
        command: CreateProjectCommand,
    ):
        """
        Feature: ner-backoffice-api, Property 27: Backup portability
        
        For any project with annotations, copying the directory should
        preserve all annotations and they should be accessible from backup.
        
        Validates: Requirements 7.2, 7.3
        """
        assume(len(command.sentences) > 0)
        assume(len(command.entity_classes) > 0)
        
        with tempfile.TemporaryDirectory() as tmpdir1:
            with tempfile.TemporaryDirectory() as tmpdir2:
                # Create project in first location
                base_path1 = Path(tmpdir1)
                fs1 = FileSystemAdapter(base_path1)
                jsonl1 = JSONLStorage(base_path=base_path1)
                project_repo1 = FileSystemProjectRepository(fs1)
                dataset_repo1 = FileSystemDatasetRepository(fs1)
                annotation_repo1 = FileSystemAnnotationRepository(fs1, jsonl1)
                use_case1 = CreateProjectUseCase(project_repo1, dataset_repo1)
                
                project = use_case1.execute(command)
                project_id = str(project.id)
                
                # Add annotations to the project
                entity_labels = [ec["code"] for ec in command.entity_classes]
                sentence_text = command.sentences[0].strip()
                
                entities = []
                if len(sentence_text) >= 3:
                    entities = [EntityTuple(start=0, end=min(3, len(sentence_text)), label=entity_labels[0])]
                
                annotation = Annotation(
                    line=1,
                    text=sentence_text,
                    entities=entities
                )
                
                annotation_repo1.save_annotation(project_id, "manual", annotation)
                
                # Verify annotation was saved
                draft = annotation_repo1.find_draft(project_id, "manual")
                assert draft is not None, "Draft should exist after saving annotation"
                
                # Copy entire project directory to backup location
                src_project_dir = base_path1 / "projects" / project_id
                base_path2 = Path(tmpdir2)
                dst_projects_dir = base_path2 / "projects"
                dst_projects_dir.mkdir(parents=True, exist_ok=True)
                dst_project_dir = dst_projects_dir / project_id
                shutil.copytree(src_project_dir, dst_project_dir)
                
                # Create new repositories pointing to backup location
                fs2 = FileSystemAdapter(base_path2)
                jsonl2 = JSONLStorage(base_path=base_path2)
                annotation_repo2 = FileSystemAnnotationRepository(fs2, jsonl2)
                
                # Assert: Annotations can be loaded from backup
                loaded_draft = annotation_repo2.find_draft(project_id, "manual")
                assert loaded_draft is not None, (
                    "Annotations should be loadable from backup location"
                )
                
                # Assert: Annotation content matches
                assert loaded_draft.source == "manual"
                assert loaded_draft.state == AnnotationState.DRAFT
                
                # Assert: Sources are listed correctly
                sources = annotation_repo2.list_sources(project_id)
                assert "manual" in sources, (
                    "Source 'manual' should be listed from backup"
                )
    
    @settings(max_examples=100)
    @given(command=valid_project_command())
    def test_property_27_backup_preserves_finalized_versions(
        self,
        command: CreateProjectCommand,
    ):
        """
        Feature: ner-backoffice-api, Property 27: Backup portability
        
        For any project with finalized annotation versions, copying the
        directory should preserve all versions and symlinks.
        
        Validates: Requirements 7.2, 7.3
        """
        assume(len(command.sentences) > 0)
        assume(len(command.entity_classes) > 0)
        
        with tempfile.TemporaryDirectory() as tmpdir1:
            with tempfile.TemporaryDirectory() as tmpdir2:
                # Create project in first location
                base_path1 = Path(tmpdir1)
                fs1 = FileSystemAdapter(base_path1)
                jsonl1 = JSONLStorage(base_path=base_path1)
                project_repo1 = FileSystemProjectRepository(fs1)
                dataset_repo1 = FileSystemDatasetRepository(fs1)
                annotation_repo1 = FileSystemAnnotationRepository(fs1, jsonl1)
                use_case1 = CreateProjectUseCase(project_repo1, dataset_repo1)
                
                project = use_case1.execute(command)
                project_id = str(project.id)
                
                # Add and finalize annotations
                entity_labels = [ec["code"] for ec in command.entity_classes]
                sentence_text = command.sentences[0].strip()
                
                entities = []
                if len(sentence_text) >= 3:
                    entities = [EntityTuple(start=0, end=min(3, len(sentence_text)), label=entity_labels[0])]
                
                annotation = Annotation(
                    line=1,
                    text=sentence_text,
                    entities=entities
                )
                
                annotation_repo1.save_annotation(project_id, "manual", annotation)
                finalized = annotation_repo1.finalize_version(project_id, "manual")
                
                # Verify finalization
                assert finalized.state == AnnotationState.FINALIZED
                original_version = finalized.version
                
                # Copy entire project directory to backup location
                src_project_dir = base_path1 / "projects" / project_id
                base_path2 = Path(tmpdir2)
                dst_projects_dir = base_path2 / "projects"
                dst_projects_dir.mkdir(parents=True, exist_ok=True)
                dst_project_dir = dst_projects_dir / project_id
                shutil.copytree(src_project_dir, dst_project_dir, symlinks=True)
                
                # Create new repositories pointing to backup location
                fs2 = FileSystemAdapter(base_path2)
                jsonl2 = JSONLStorage(base_path=base_path2)
                annotation_repo2 = FileSystemAnnotationRepository(fs2, jsonl2)
                
                # Assert: Finalized version can be loaded from backup
                loaded_version = annotation_repo2.find_version(
                    project_id, "manual", original_version
                )
                assert loaded_version is not None, (
                    "Finalized version should be loadable from backup"
                )
                assert loaded_version.state == AnnotationState.FINALIZED
                
                # Assert: Latest version resolves correctly
                latest_version = annotation_repo2.get_latest_version(project_id, "manual")
                assert latest_version == original_version, (
                    "Latest version should resolve correctly from backup"
                )
                
                # Assert: Version list is correct
                versions = annotation_repo2.list_versions(project_id, "manual")
                assert original_version in versions, (
                    "Version should appear in version list from backup"
                )

    @settings(max_examples=100)
    @given(command=valid_project_command())
    def test_property_27_backup_works_without_modification(
        self,
        command: CreateProjectCommand,
    ):
        """
        Feature: ner-backoffice-api, Property 27: Backup portability
        
        For any project backup, the restored project should work immediately
        without any configuration changes or path adjustments.
        
        Validates: Requirements 7.2, 7.3
        """
        with tempfile.TemporaryDirectory() as tmpdir1:
            with tempfile.TemporaryDirectory() as tmpdir2:
                # Create project in first location with specific path
                base_path1 = Path(tmpdir1) / "original" / "data"
                base_path1.mkdir(parents=True, exist_ok=True)
                
                fs1 = FileSystemAdapter(base_path1)
                project_repo1 = FileSystemProjectRepository(fs1)
                dataset_repo1 = FileSystemDatasetRepository(fs1)
                use_case1 = CreateProjectUseCase(project_repo1, dataset_repo1)
                
                project = use_case1.execute(command)
                project_id = str(project.id)
                
                # Copy to completely different path structure
                base_path2 = Path(tmpdir2) / "backup" / "restored" / "storage"
                base_path2.mkdir(parents=True, exist_ok=True)
                
                src_project_dir = base_path1 / "projects" / project_id
                dst_projects_dir = base_path2 / "projects"
                dst_projects_dir.mkdir(parents=True, exist_ok=True)
                dst_project_dir = dst_projects_dir / project_id
                shutil.copytree(src_project_dir, dst_project_dir)
                
                # Create repositories with new base path - no configuration needed
                fs2 = FileSystemAdapter(base_path2)
                project_repo2 = FileSystemProjectRepository(fs2)
                dataset_repo2 = FileSystemDatasetRepository(fs2)
                
                # Assert: Project works immediately
                loaded_project = project_repo2.find_by_id(project_id)
                assert loaded_project is not None
                
                # Assert: Can list projects
                all_projects = project_repo2.list_all()
                assert len(all_projects) == 1
                assert all_projects[0].id == project.id
                
                # Assert: Dataset works immediately
                loaded_dataset = dataset_repo2.find_by_id(project_id)
                assert loaded_dataset is not None
                
                # Assert: Can read sentences
                sentences = dataset_repo2.get_sentences(project_id, offset=0, limit=10)
                assert len(sentences) == len(command.sentences)
    
    @settings(max_examples=100)
    @given(command=valid_project_command())
    def test_property_27_multiple_backups_are_independent(
        self,
        command: CreateProjectCommand,
    ):
        """
        Feature: ner-backoffice-api, Property 27: Backup portability
        
        For any project, multiple backups should be independent and
        modifications to one should not affect others.
        
        Validates: Requirements 7.2, 7.3
        """
        with tempfile.TemporaryDirectory() as tmpdir1:
            with tempfile.TemporaryDirectory() as tmpdir2:
                with tempfile.TemporaryDirectory() as tmpdir3:
                    # Create original project
                    base_path1 = Path(tmpdir1)
                    fs1 = FileSystemAdapter(base_path1)
                    project_repo1 = FileSystemProjectRepository(fs1)
                    dataset_repo1 = FileSystemDatasetRepository(fs1)
                    use_case1 = CreateProjectUseCase(project_repo1, dataset_repo1)
                    
                    project = use_case1.execute(command)
                    project_id = str(project.id)
                    original_name = project.name
                    
                    # Create backup 1
                    base_path2 = Path(tmpdir2)
                    src_project_dir = base_path1 / "projects" / project_id
                    dst_projects_dir2 = base_path2 / "projects"
                    dst_projects_dir2.mkdir(parents=True, exist_ok=True)
                    shutil.copytree(src_project_dir, dst_projects_dir2 / project_id)
                    
                    # Create backup 2
                    base_path3 = Path(tmpdir3)
                    dst_projects_dir3 = base_path3 / "projects"
                    dst_projects_dir3.mkdir(parents=True, exist_ok=True)
                    shutil.copytree(src_project_dir, dst_projects_dir3 / project_id)
                    
                    # Modify backup 1
                    fs2 = FileSystemAdapter(base_path2)
                    project_repo2 = FileSystemProjectRepository(fs2)
                    loaded_project2 = project_repo2.find_by_id(project_id)
                    loaded_project2._name = "MODIFIED_BACKUP_1"
                    project_repo2.save(loaded_project2)
                    
                    # Assert: Backup 2 is unaffected
                    fs3 = FileSystemAdapter(base_path3)
                    project_repo3 = FileSystemProjectRepository(fs3)
                    loaded_project3 = project_repo3.find_by_id(project_id)
                    
                    assert loaded_project3.name == original_name, (
                        "Backup 2 should be unaffected by changes to Backup 1"
                    )
                    
                    # Assert: Original is unaffected
                    original_reloaded = project_repo1.find_by_id(project_id)
                    assert original_reloaded.name == original_name, (
                        "Original should be unaffected by changes to backups"
                    )
