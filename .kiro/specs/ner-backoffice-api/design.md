# Design Document - NER Backoffice API

## Overview

El NER Backoffice API es un sistema de gestión de anotaciones NER que implementa el patrón "Bibliotecario" - se enfoca en almacenamiento, versionado y recuperación de datos, no en generación de ML. Utiliza un enfoque file-native donde el sistema de archivos es la fuente de verdad única, eliminando la necesidad de bases de datos y proporcionando portabilidad completa.

**Filosofía de Diseño:**
- **File-native**: Sistema de archivos como fuente de verdad
- **Git-friendly**: Estructura compatible con control de versiones
- **Self-contained**: Metadatos inline, sin dependencias externas
- **Bibliotecario**: Almacena y organiza, no genera contenido ML

## Architecture

### Architectural Pattern: Hexagonal Architecture + DDD + Bounded Contexts

```
┌─────────────────────────────────────────────────────────────┐
│                    HTTP API Layer                           │
│  FastAPI + Pydantic (Validation & Serialization)          │
└─────────────────────┬───────────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────┐
│                 Application Layer                           │
│     Use Cases + Command/Query Handlers                     │
└─────────────────────┬───────────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────┐
│                BOUNDED CONTEXTS                             │
│                                                             │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────┐ │
│  │   CORE DOMAIN   │  │  SUPPORTING     │  │   GENERIC   │ │
│  │                 │  │   SUBDOMAINS    │  │ SUBDOMAINS  │ │
│  │ • Project Mgmt  │  │ • Versioning    │  │ • Storage   │ │
│  │ • Annotation    │  │ • Export        │  │ • Parsing   │ │
│  │ • Entity Mgmt   │  │ • Import        │  │ • HTTP      │ │
│  └─────────────────┘  └─────────────────┘  └─────────────┘ │
└─────────────────────────────────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────┐
│               Infrastructure Layer                          │
│  FileSystemRepository + JSONLStorage + PathResolver        │
└─────────────────────────────────────────────────────────────┘
```

### Bounded Contexts Strategy

#### Core Domain (High Business Value + High Complexity)
**Project Management Context:**
- Aggregate: Project (entity classes, state transitions)
- Business Rules: State machine validation, entity class uniqueness
- Value: Core business differentiation

**Annotation Context:**
- Aggregate: AnnotationVersion (draft/finalized lifecycle)
- Business Rules: Line indexing, entity validation, sparse storage
- Value: Core annotation workflow

**Entity Management Context:**
- Aggregate: EntityClass (codes, labels, states)
- Business Rules: Uniqueness, state transitions, validation
- Value: Schema definition and evolution

#### Supporting Subdomains (High Business Value + Low Complexity)
**Versioning Context:**
- Services: Version creation, symlink management, manifest generation
- Business Rules: Immutability, latest pointer updates
- Value: Enables collaboration and history

**Export Context:**
- Services: SpaCy format generation, metadata inclusion
- Business Rules: Format compliance, sparse preservation
- Value: ML pipeline integration

**Import Context:**
- Services: ML result ingestion, bulk processing
- Business Rules: Format validation, metadata extraction
- Value: External tool integration

#### Generic Subdomains (Low Business Value + Low Complexity)
**Storage Context:**
- Services: File I/O, atomic writes, path resolution
- Technical: JSONL parsing, JSON serialization
- Value: Infrastructure capability

**HTTP Context:**
- Services: Request/response handling, validation, pagination
- Technical: FastAPI integration, error handling
- Value: API interface

### Technology Stack

**Core Framework:**
- **FastAPI**: Async HTTP framework con validación automática
- **Pydantic**: Serialización/deserialización y validación de datos
- **Python 3.11+**: Type hints y async/await nativo

**Storage:**
- **Filesystem**: Fuente de verdad única
- **JSON/JSONL**: Formatos de serialización
- **Symlinks**: Punteros "latest" (Unix/Linux)

**Development:**
- **pytest**: Testing framework
- **hypothesis**: Property-based testing
- **black**: Code formatting
- **mypy**: Type checking

## Components and Interfaces

### 1. Core Domain Contexts

#### Project Management Context
```python
# Aggregate Root
@dataclass
class Project:
    id: ProjectId
    name: str
    state: ProjectState  # draft | active | archived
    entity_classes: List[EntityClass]
    dataset_ref: Optional[str]
    created_at: datetime
    updated_at: datetime
    
    def add_entity_class(self, entity_class: EntityClass) -> None:
        """Add entity class with state validation"""
        if self.state == ProjectState.ARCHIVED:
            raise InvalidStateTransition("Cannot modify archived project")
        
    def activate(self) -> None:
        """Transition from draft to active"""
        if not self.entity_classes:
            raise BusinessRuleViolation("Cannot activate project without entity classes")
        self.state = ProjectState.ACTIVE
        
    def archive(self) -> None:
        """Transition to archived state"""
        self.state = ProjectState.ARCHIVED

# Repository Interface (Port)
class ProjectRepository(ABC):
    @abstractmethod
    def save(self, project: Project) -> None: ...
    
    @abstractmethod
    def find_by_id(self, project_id: ProjectId) -> Optional[Project]: ...
    
    @abstractmethod
    def list_all(self) -> List[Project]: ...
```

#### Annotation Context
```python
# Aggregate Root
@dataclass
class AnnotationVersion:
    source: str  # manual, spacy-base, consensus
    version: str  # v1, v2, draft
    state: AnnotationState  # draft | finalized
    metadata: VersionMetadata
    annotations: Dict[int, Annotation]  # line_number -> annotation
    
    def add_annotation(self, line: int, annotation: Annotation) -> None:
        """Add annotation for specific line with validation"""
        if self.state == AnnotationState.FINALIZED:
            raise InvalidStateTransition("Cannot modify finalized version")
        self.annotations[line] = annotation
        
    def finalize(self) -> AnnotationVersion:
        """Convert draft to immutable version"""
        if self.state == AnnotationState.FINALIZED:
            raise BusinessRuleViolation("Version already finalized")
        
        new_version = self._create_finalized_copy()
        return new_version

# Repository Interface (Port)
class AnnotationRepository(ABC):
    @abstractmethod
    def save_draft(self, version: AnnotationVersion) -> None: ...
    
    @abstractmethod
    def finalize_version(self, source: str, version: str) -> AnnotationVersion: ...
    
    @abstractmethod
    def find_by_source_version(self, source: str, version: str) -> Optional[AnnotationVersion]: ...
```

#### Entity Management Context
```python
# Value Object
@dataclass(frozen=True)
class EntityClass:
    code: str
    label: str
    color: str
    state: EntityState = EntityState.ACTIVE
    
    def __post_init__(self):
        if not self.code or len(self.code) < 2:
            raise ValidationError("Entity code must be at least 2 characters")
        if not self.label:
            raise ValidationError("Entity label cannot be empty")

# Domain Service
class EntityClassService:
    def validate_uniqueness(self, entity_classes: List[EntityClass]) -> None:
        """Ensure no duplicate codes in entity class list"""
        codes = [ec.code for ec in entity_classes]
        if len(codes) != len(set(codes)):
            raise BusinessRuleViolation("Entity class codes must be unique")
```

### 2. Supporting Subdomain Contexts

#### Versioning Context
```python
# Domain Service
class VersioningService:
    def create_new_version(self, source: str, base_version: Optional[str] = None) -> str:
        """Generate next version number for source"""
        
    def update_latest_pointer(self, source: str, version: str) -> None:
        """Update symlink to point to latest version"""
        
    def regenerate_manifest(self, project_id: ProjectId) -> Manifest:
        """Rebuild manifest from JSONL headers (source of truth)"""

# Value Object
@dataclass(frozen=True)
class Manifest:
    sources: Dict[str, SourceMetadata]
    default_version: str
    
    @classmethod
    def from_filesystem(cls, project_path: Path) -> 'Manifest':
        """Regenerate manifest from JSONL headers"""
```

#### Export Context
```python
# Domain Service
class ExportService:
    def export_to_spacy(self, project: Project, version: str) -> SpacyFormat:
        """Export annotations to SpaCy training format"""
        
    def export_sparse(self, annotations: Dict[int, Annotation]) -> SpacyFormat:
        """Export only annotated sentences preserving line indices"""

# Value Object
@dataclass(frozen=True)
class SpacyFormat:
    examples: List[SpacyExample]
    meta: Dict[str, Any]
    
    def to_json(self) -> str:
        """Serialize to SpaCy-compatible JSON"""
        
    @classmethod
    def from_json(cls, json_str: str) -> 'SpacyFormat':
        """Parse from SpaCy JSON (round-trip support)"""
```

#### Import Context
```python
# Domain Service
class ImportService:
    def import_ml_annotations(self, project_id: ProjectId, source: str, 
                            jsonl_content: str, metadata: Dict) -> AnnotationVersion:
        """Import ML-generated annotations as new source"""
        
    def validate_import_format(self, jsonl_content: str) -> bool:
        """Validate JSONL format before import"""

# Application Service
class ImportUseCase:
    def execute(self, command: ImportMLAnnotationsCommand) -> AnnotationVersion:
        """Orchestrate ML annotation import process"""
```

### 3. Generic Subdomain Contexts

#### Storage Context
```python
# Infrastructure Service
class JSONLStorage:
    def write_with_metadata(self, path: Path, metadata: dict, annotations: List[dict]) -> None:
        """Write JSONL with metadata header atomically"""
        
    def read_with_metadata(self, path: Path) -> Tuple[dict, List[dict]]:
        """Read JSONL and extract metadata header"""
        
    def append_annotation(self, path: Path, annotation: dict) -> None:
        """Append single annotation to JSONL"""

class FileSystemAdapter:
    """Implements repository interfaces using filesystem storage"""
    
    def __init__(self, base_path: Path, jsonl_storage: JSONLStorage):
        self.base_path = base_path
        self.jsonl_storage = jsonl_storage
```

#### Dataset Context (Supporting)
```python
# Entity
@dataclass
class Dataset:
    id: DatasetId
    name: str
    state: DatasetState  # mutable | frozen
    sentences: List[str]
    created_at: datetime
    
    def append_sentences(self, sentences: List[str]) -> None:
        """Append sentences (append-only)"""
        if self.state == DatasetState.FROZEN:
            raise InvalidStateTransition("Cannot modify frozen dataset")
        self.sentences.extend(sentences)
        
    def freeze(self) -> None:
        """Make dataset immutable"""
        self.state = DatasetState.FROZEN
        
    def get_sentence(self, line: int) -> str:
        """Get sentence by 1-indexed line number"""
        if line < 1 or line > len(self.sentences):
            raise IndexError(f"Line {line} out of bounds")
        return self.sentences[line - 1]

# Repository Interface
class DatasetRepository(ABC):
    @abstractmethod
    def save(self, dataset: Dataset) -> None: ...
    
    @abstractmethod
    def find_by_id(self, dataset_id: DatasetId) -> Optional[Dataset]: ...
```

### 2. Application Layer

#### Use Cases
```python
class CreateProjectUseCase:
    def execute(self, command: CreateProjectCommand) -> Project:
        """Create new project with validation"""

class AddAnnotationUseCase:
    def execute(self, command: AddAnnotationCommand) -> None:
        """Add annotation to draft version"""

class FinalizeVersionUseCase:
    def execute(self, command: FinalizeVersionCommand) -> AnnotationVersion:
        """Convert draft to immutable version"""

class ExportSpacyUseCase:
    def execute(self, query: ExportSpacyQuery) -> SpacyFormat:
        """Export annotations to SpaCy format"""
```

### 3. Infrastructure Layer

#### FileSystemRepository
```python
class FileSystemProjectRepository:
    def __init__(self, base_path: Path):
        self.base_path = base_path
    
    def save(self, project: Project) -> None:
        """Save project.json with atomic write"""
    
    def find_by_id(self, project_id: ProjectId) -> Optional[Project]:
        """Load project from filesystem"""
    
    def list_all(self) -> List[Project]:
        """List all projects"""
```

#### JSONLStorage
```python
class JSONLAnnotationStorage:
    def write_with_metadata(self, path: Path, metadata: dict, annotations: List[dict]) -> None:
        """Write JSONL with metadata header"""
    
    def read_with_metadata(self, path: Path) -> Tuple[dict, List[dict]]:
        """Read JSONL and extract metadata header"""
    
    def append_annotation(self, path: Path, annotation: dict) -> None:
        """Append single annotation to JSONL"""
```

## Data Models

### File Structure
```
projects/
├── {project-id}/
│   ├── project.json              # Project metadata
│   ├── sentences.txt             # Dataset (UTF-8, 1 per line)
│   └── annotations/
│       ├── manifest.json         # Version registry (regenerable)
│       ├── manual/
│       │   ├── draft.jsonl       # Work in progress
│       │   ├── v1.jsonl          # Finalized version
│       │   └── latest.jsonl      # Symlink → v1.jsonl
│       └── spacy-base/
│           ├── run1.jsonl
│           └── latest.jsonl      # Symlink → run1.jsonl
```

### JSON Schemas

#### project.json
```json
{
  "id": "proj-uuid",
  "name": "medical-ner",
  "state": "active",
  "entity_classes": [
    {
      "code": "PER",
      "label": "Person", 
      "color": "#FF5733",
      "state": "active"
    }
  ],
  "dataset_ref": "sentences.txt",
  "created_at": "2025-01-17T10:00:00Z",
  "updated_at": "2025-01-17T11:00:00Z"
}
```

#### JSONL Format (with metadata header)
```jsonl
{"_meta": {"source": "manual", "version": "v1", "created_at": "2025-01-17T10:00:00Z", "entity_classes": [...]}}
{"line": 1, "text": "John works at Apple", "entities": [[0, 4, "PER"], [14, 19, "ORG"]]}
{"line": 3, "text": "Meeting tomorrow", "entities": []}
```

### State Machines

#### Project States
```
draft → active → archived
  ↑________________|
  (reopen allowed)
```

#### Annotation States  
```
draft → finalized (immutable)
```

#### Dataset States
```
mutable → frozen
```

## API Endpoints

### Client Compatibility Endpoints

Estos endpoints están diseñados para compatibilidad con el cliente Python existente (`care.ner.client`).

#### Dataset Chunk Endpoint
```
GET /datasets/{dataset_id}/chunk?offset=0&limit=100

Response: [
  {"index": 1, "text": "First sentence."},
  {"index": 2, "text": "Second sentence."},
  ...
]
```

#### Dataset Upload Endpoint
```
POST /datasets/{dataset_id}/upload
Content-Type: text/plain

First sentence.
Second sentence.
Third sentence.

Response: {"lines_added": 3, "lines_count": 3}
```

```
POST /datasets/{dataset_id}/upload
Content-Type: application/json

{"sentences": ["First sentence.", "Second sentence."]}

Response: {"lines_added": 2, "lines_count": 2}
```

#### Annotation Query Endpoint
```
GET /projects/{project_id}/annotations?source=manual&sentence_index=1

Response: {
  "source": "manual",
  "sentence_index": 1,
  "entities": [{"start": 0, "end": 4, "label": "PER"}]
}
```

#### Annotation Save Endpoint
```
POST /projects/{project_id}/annotations
Content-Type: application/json

{
  "source": "manual",
  "sentence_index": 1,
  "entities": [{"start": 0, "end": 4, "label": "PER"}]
}

Response: {
  "source": "manual",
  "sentence_index": 1,
  "entities": [{"start": 0, "end": 4, "label": "PER"}]
}
```

### Route Prefixes

Todos los endpoints están disponibles en dos rutas:
- **Versionada**: `/api/v1/...` (recomendada para nuevas integraciones)
- **Sin prefijo**: `/...` (compatibilidad con cliente Python existente)

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Core Domain Properties

**Property 1: Project creation generates valid file structure**
*For any* valid project creation request, the system should generate a complete directory structure with project.json, annotations/ directory, and proper metadata
**Validates: Requirements 1.1**

**Property 2: Entity class uniqueness validation**
*For any* set of entity classes within a project, all entity codes should be unique and no duplicates should be allowed
**Validates: Requirements 1.2**

**Property 3: State-based entity class operations**
*For any* project in draft state, adding, editing, and deleting entity classes should succeed, while archived projects should reject all modifications
**Validates: Requirements 1.3, 1.5**

**Property 4: State transition restrictions**
*For any* project transitioning to active state, only add operations on entity classes should be permitted, edit and delete should be rejected
**Validates: Requirements 1.4**

**Property 5: Dataset append-only behavior**
*For any* dataset in mutable state, adding sentences should append to the end without modifying existing lines, preserving line numbers
**Validates: Requirements 2.2**

**Property 6: Dataset state permissions**
*For any* dataset, operations should be allowed based on state: mutable allows additions, frozen rejects all modifications
**Validates: Requirements 2.3, 2.4**

**Property 7: Line indexing consistency**
*For any* valid line index (1-based), the system should return the correct sentence and maintain consistent indexing across operations
**Validates: Requirements 2.5**

### Annotation Properties

**Property 8: JSONL format with metadata header**
*For any* annotation draft created, the file should have valid JSONL format with a complete _meta header as the first line
**Validates: Requirements 3.1**

**Property 9: Entity offset validation**
*For any* entity added to an annotation, the character offsets should be within the bounds of the sentence text and end should be greater than start
**Validates: Requirements 3.2**

**Property 10: Draft persistence consistency**
*For any* annotation saved in draft mode, the JSONL file should reflect the current state of all annotations for that source
**Validates: Requirements 3.3**

**Property 11: Finalization creates immutable version**
*For any* draft finalization, a new immutable version should be created and the draft file should be removed
**Validates: Requirements 3.4**

**Property 12: Entity label validation against project schema**
*For any* annotation queried, all entity labels should exist in the project's entity classes and be in active state
**Validates: Requirements 3.5**

### Versioning and Import Properties

**Property 13: ML import creates proper source structure**
*For any* ML annotation import, a new source directory should be created with proper metadata and version files
**Validates: Requirements 4.1**

**Property 14: Model metadata preservation**
*For any* ML import with model parameters, all configuration should be stored in the JSONL metadata header
**Validates: Requirements 4.2**

**Property 15: Import format validation**
*For any* JSONL file imported, each line should validate against the annotation schema before creating the version
**Validates: Requirements 4.3**

**Property 16: Source listing completeness**
*For any* request for available sources, all existing source directories with their versions and metadata should be included
**Validates: Requirements 4.4**

**Property 17: Symlink resolution consistency**
*For any* access to "latest" version, the symlink should resolve to the most recent version and return correct content
**Validates: Requirements 4.5, 5.4**

**Property 18: Version metadata completeness**
*For any* finalized version, the metadata should include timestamp, source info, and complete statistics
**Validates: Requirements 5.1**

**Property 19: Latest pointer maintenance**
*For any* new version created, the "latest" symlink should be updated to point to the newest version
**Validates: Requirements 5.2**

**Property 20: Manifest regeneration from headers**
*For any* manifest query, the metadata should be regenerated from JSONL headers as the authoritative source
**Validates: Requirements 5.3**

### Export and Serialization Properties

**Property 21: SpaCy format compatibility**
*For any* export request, the generated JSON should be valid SpaCy training format that can be loaded by spaCy
**Validates: Requirements 6.1**

**Property 22: Sparse export index preservation**
*For any* sparse annotation export, only annotated sentences should be included but original line indices should be preserved
**Validates: Requirements 6.2**

**Property 23: Version-specific export filtering**
*For any* export with specified version, only annotations from that exact version should appear in the output
**Validates: Requirements 6.3**

**Property 24: Export metadata inclusion**
*For any* export with metadata flag, entity classes and project configuration should be included in the output
**Validates: Requirements 6.4**

**Property 25: Serialization round-trip consistency**
*For any* data serialized to JSON/JSONL format, deserializing should produce equivalent data structures
**Validates: Requirements 6.5, 8.3**

### Infrastructure Properties

**Property 26: Relative path portability**
*For any* file created by the system, all internal references should use relative paths without external dependencies
**Validates: Requirements 7.1**

**Property 27: Backup portability**
*For any* project directory, copying it to another location should result in a fully functional project without configuration
**Validates: Requirements 7.2, 7.3**

**Property 28: Self-contained metadata**
*For any* JSONL file, the metadata header should contain all necessary information for standalone operation
**Validates: Requirements 7.4**

**Property 29: Index regeneration consistency**
*For any* manifest regeneration, the result should match the information stored in JSONL headers exactly
**Validates: Requirements 7.5**

### Parsing and HTTP Properties

**Property 30: JSONL line validation**
*For any* JSONL file parsed, each line should validate against the defined schema and invalid lines should be rejected
**Validates: Requirements 8.1**

**Property 31: Pretty printer formatting**
*For any* data serialized to JSONL, the output should be human-readable with proper formatting
**Validates: Requirements 8.2**

**Property 32: Metadata header structure validation**
*For any* JSONL header parsed, it should contain a valid _meta object with required fields
**Validates: Requirements 8.4**

**Property 33: Parse error reporting**
*For any* parsing error encountered, the system should report the specific line number and error type
**Validates: Requirements 8.5**

**Property 34: HTTP response format consistency**
*For any* API endpoint accessed, responses should be valid JSON with appropriate HTTP status codes
**Validates: Requirements 9.1**

**Property 35: Error response completeness**
*For any* error condition, the HTTP response should include descriptive message and correct status code
**Validates: Requirements 9.2**

**Property 36: Input validation before processing**
*For any* request with invalid parameters, the system should reject it before any business logic processing
**Validates: Requirements 9.3**

**Property 37: Concurrent operation consistency**
*For any* concurrent file operations, data integrity should be maintained through atomic writes
**Validates: Requirements 9.4**

**Property 38: Pagination parameter handling**
*For any* large collection query, offset and limit parameters should be respected and return correct subsets
**Validates: Requirements 9.5**

### Client Compatibility Properties

**Property 39: Chunk endpoint format consistency**
*For any* request to /datasets/{id}/chunk, the response should be a list of objects with "index" and "text" fields matching the client's expected format
**Validates: Requirements 10.1, 10.2**

**Property 40: Chunk pagination bounds**
*For any* chunk request with offset exceeding dataset size, the response should be an empty list without error
**Validates: Requirements 10.3**

**Property 41: Multi-format upload text/plain parsing**
*For any* upload request with Content-Type text/plain, the system should parse one sentence per line (UTF-8)
**Validates: Requirements 11.1**

**Property 42: Multi-format upload JSON parsing**
*For any* upload request with Content-Type application/json, the system should extract sentences from the "sentences" field
**Validates: Requirements 11.2**

**Property 43: Upload response format**
*For any* successful upload, the response should include lines_added and lines_count fields
**Validates: Requirements 11.3**

**Property 44: Annotation query by sentence index**
*For any* GET request to /projects/{id}/annotations with source and sentence_index params, the system should return the specific annotation or 404 if not found
**Validates: Requirements 12.1, 12.2**

**Property 45: Client annotation save format**
*For any* POST request to /projects/{id}/annotations with client format body, the system should correctly parse and save the annotation to draft
**Validates: Requirements 12.3, 12.4**

**Property 46: Route prefix compatibility**
*For any* endpoint, the system should respond identically whether accessed via /api/v1/* prefix or without prefix
**Validates: Requirements 13.1, 13.2**

## Error Handling

### Error Hierarchy
```python
class NERAPIError(Exception):
    """Base exception for all NER API errors"""
    pass

class ValidationError(NERAPIError):
    """Input validation failures"""
    pass

class BusinessRuleViolation(NERAPIError):
    """Domain business rule violations"""
    pass

class InvalidStateTransition(BusinessRuleViolation):
    """Invalid state machine transitions"""
    pass

class ResourceNotFound(NERAPIError):
    """Requested resource does not exist"""
    pass

class ConcurrencyError(NERAPIError):
    """Concurrent access conflicts"""
    pass

class StorageError(NERAPIError):
    """File system operation failures"""
    pass
```

### Error Handling Strategy

**Validation Errors:**
- Fail fast at API boundary using Pydantic validation
- Return 400 Bad Request with detailed field-level errors
- Prevent invalid data from entering domain layer

**Business Rule Violations:**
- Caught at domain service level
- Return 422 Unprocessable Entity with business context
- Include suggested corrective actions

**Concurrency Handling:**
- Use file locking for atomic operations
- Implement optimistic locking with version checks
- Return 409 Conflict for concurrent modification attempts

**Storage Failures:**
- Wrap filesystem exceptions in domain exceptions
- Implement retry logic for transient failures
- Return 500 Internal Server Error for persistent issues

## Testing Strategy

### Dual Testing Approach

The system requires both unit testing and property-based testing for comprehensive coverage:

**Unit Tests:**
- Test specific examples and edge cases
- Verify integration points between bounded contexts
- Test error conditions and exception handling
- Mock external dependencies (filesystem, HTTP)

**Property-Based Tests:**
- Verify universal properties across all inputs using Hypothesis
- Test correctness properties defined in design document
- Generate random valid inputs to test system behavior
- Each property test should run minimum 100 iterations
- Tag each test with corresponding design property: `# Property N: description`

**Testing Framework Configuration:**
- **pytest**: Primary testing framework
- **hypothesis**: Property-based testing library
- **pytest-asyncio**: Async test support
- **pytest-mock**: Mocking utilities

**Property Test Requirements:**
- Each correctness property must be implemented as a single property-based test
- Tests must be tagged with format: `# Feature: ner-backoffice-api, Property N: description`
- Minimum 100 iterations per property test
- Smart generators that constrain input space appropriately

**Coverage Requirements:**
- Unit tests focus on specific scenarios and integration
- Property tests verify universal correctness properties
- Combined approach ensures both concrete bugs and general correctness

### Context Evolution Strategy

**Bounded Context Boundaries:**
- Core contexts (Project, Annotation, Entity) are stable - high investment
- Supporting contexts (Versioning, Export, Import) can evolve - medium investment  
- Generic contexts (Storage, HTTP) are replaceable - low investment

**Evolution Patterns:**
- **Core Domain**: Careful evolution, extensive testing, backward compatibility
- **Supporting**: Moderate changes allowed, API versioning for breaking changes
- **Generic**: Can be replaced entirely, interface-based design

**Anti-Corruption Layers:**
- Between Core and Supporting contexts to prevent leakage
- Translation services for external format integration
- Adapter pattern for infrastructure concerns

**Future Evolution Paths:**
- **r2.0**: Add ML suggestion context (supporting subdomain)
- **r3.0**: Add evaluation metrics context (supporting subdomain)
- **r4.0**: Add collaborative annotation context (core domain expansion)

This bounded context strategy ensures the system can evolve while maintaining stability in core business logic.le protecting core business logic and maintaining clear separation of concerns.