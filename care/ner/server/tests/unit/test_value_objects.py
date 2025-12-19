"""
Unit tests for domain value objects.
"""

import pytest
from datetime import datetime

from care.ner.server.domain.value_objects import (
    EntityClass,
    EntityTuple,
    ProjectId,
    DatasetId,
    VersionMetadata,
    ProjectState,
    AnnotationState,
    EntityState,
)
from care.ner.server.domain.exceptions import ValidationError


class TestEntityClass:
    """Tests for EntityClass value object."""
    
    def test_valid_entity_class_creation(self):
        """Test creating a valid entity class."""
        ec = EntityClass(code="PER", label="Person", color="#FF5733")
        assert ec.code == "PER"
        assert ec.label == "Person"
        assert ec.color == "#FF5733"
        assert ec.state == EntityState.ACTIVE
    
    def test_entity_class_with_description(self):
        """Test entity class with optional description."""
        ec = EntityClass(
            code="ORG", 
            label="Organization", 
            color="#33FF57",
            description="Company or institution"
        )
        assert ec.description == "Company or institution"
    
    def test_invalid_code_too_short(self):
        """Test that short codes are rejected."""
        with pytest.raises(ValidationError) as exc_info:
            EntityClass(code="P", label="Person", color="#FF5733")
        assert "at least 2 characters" in str(exc_info.value)
    
    def test_invalid_code_format(self):
        """Test that lowercase codes are rejected."""
        with pytest.raises(ValidationError) as exc_info:
            EntityClass(code="person", label="Person", color="#FF5733")
        assert "uppercase" in str(exc_info.value)
    
    def test_invalid_color_format(self):
        """Test that invalid color formats are rejected."""
        with pytest.raises(ValidationError) as exc_info:
            EntityClass(code="PER", label="Person", color="red")
        assert "hex format" in str(exc_info.value)
    
    def test_empty_label_rejected(self):
        """Test that empty labels are rejected."""
        with pytest.raises(ValidationError) as exc_info:
            EntityClass(code="PER", label="", color="#FF5733")
        assert "label" in str(exc_info.value).lower()
    
    def test_deprecate_creates_new_instance(self):
        """Test that deprecate creates a new deprecated instance."""
        ec = EntityClass(code="PER", label="Person", color="#FF5733")
        deprecated = ec.deprecate()
        
        assert deprecated.state == EntityState.DEPRECATED
        assert ec.state == EntityState.ACTIVE  # Original unchanged
        assert deprecated.code == ec.code
    
    def test_to_dict_serialization(self):
        """Test serialization to dictionary."""
        ec = EntityClass(code="PER", label="Person", color="#FF5733")
        data = ec.to_dict()
        
        assert data["code"] == "PER"
        assert data["label"] == "Person"
        assert data["color"] == "#FF5733"
        assert data["state"] == "active"
    
    def test_from_dict_deserialization(self):
        """Test deserialization from dictionary."""
        data = {"code": "ORG", "label": "Organization", "color": "#33FF57", "state": "active"}
        ec = EntityClass.from_dict(data)
        
        assert ec.code == "ORG"
        assert ec.label == "Organization"


class TestEntityTuple:
    """Tests for EntityTuple value object."""
    
    def test_valid_entity_tuple(self):
        """Test creating a valid entity tuple."""
        et = EntityTuple(start=0, end=4, label="PER")
        assert et.start == 0
        assert et.end == 4
        assert et.label == "PER"
    
    def test_negative_start_rejected(self):
        """Test that negative start is rejected."""
        with pytest.raises(ValidationError) as exc_info:
            EntityTuple(start=-1, end=4, label="PER")
        assert "negative" in str(exc_info.value)
    
    def test_end_must_be_greater_than_start(self):
        """Test that end must be greater than start."""
        with pytest.raises(ValidationError) as exc_info:
            EntityTuple(start=4, end=4, label="PER")
        assert "greater than start" in str(exc_info.value)
    
    def test_validate_against_text_valid(self):
        """Test validation against text with valid offsets."""
        et = EntityTuple(start=0, end=4, label="PER")
        et.validate_against_text("John works at Apple")  # Should not raise
    
    def test_validate_against_text_start_out_of_bounds(self):
        """Test validation fails when start exceeds text length."""
        et = EntityTuple(start=100, end=104, label="PER")
        with pytest.raises(ValidationError) as exc_info:
            et.validate_against_text("John")
        assert "exceeds text length" in str(exc_info.value)
    
    def test_extract_text(self):
        """Test extracting entity text from sentence."""
        et = EntityTuple(start=0, end=4, label="PER")
        text = et.extract_text("John works at Apple")
        assert text == "John"
    
    def test_to_tuple_format(self):
        """Test conversion to SpaCy tuple format."""
        et = EntityTuple(start=0, end=4, label="PER")
        assert et.to_tuple() == (0, 4, "PER")
    
    def test_from_list(self):
        """Test creation from list format."""
        et = EntityTuple.from_list([0, 4, "PER"])
        assert et.start == 0
        assert et.end == 4
        assert et.label == "PER"


class TestProjectId:
    """Tests for ProjectId value object."""
    
    def test_valid_project_id(self):
        """Test creating a valid project ID."""
        pid = ProjectId("proj-abc123")
        assert str(pid) == "proj-abc123"
    
    def test_empty_id_rejected(self):
        """Test that empty IDs are rejected."""
        with pytest.raises(ValidationError):
            ProjectId("")
    
    def test_generate_creates_unique_ids(self):
        """Test that generate creates unique IDs."""
        id1 = ProjectId.generate()
        id2 = ProjectId.generate()
        assert id1.value != id2.value
        assert id1.value.startswith("proj-")


class TestVersionMetadata:
    """Tests for VersionMetadata value object."""
    
    def test_basic_metadata(self):
        """Test creating basic version metadata."""
        meta = VersionMetadata(
            source="manual",
            version="v1",
            created_at=datetime.now(),
            state=AnnotationState.FINALIZED
        )
        assert meta.source == "manual"
        assert meta.version == "v1"
    
    def test_to_dict_serialization(self):
        """Test serialization to dictionary."""
        now = datetime(2025, 1, 17, 10, 0, 0)
        meta = VersionMetadata(
            source="manual",
            version="v1",
            created_at=now,
            state=AnnotationState.FINALIZED,
            created_by="user@example.com"
        )
        data = meta.to_dict()
        
        assert data["source"] == "manual"
        assert data["version"] == "v1"
        assert data["state"] == "finalized"
        assert data["created_by"] == "user@example.com"
    
    def test_from_dict_deserialization(self):
        """Test deserialization from dictionary."""
        data = {
            "source": "spacy-base",
            "version": "run1",
            "created_at": "2025-01-17T10:00:00",
            "state": "finalized",
            "model_name": "en_core_web_sm"
        }
        meta = VersionMetadata.from_dict(data)
        
        assert meta.source == "spacy-base"
        assert meta.model_name == "en_core_web_sm"
