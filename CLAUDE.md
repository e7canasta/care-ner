# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

---

## Project Overview

**NER Client** - Fluent Python API for NER (Named Entity Recognition) annotation operations.

**Type:** Python library (client SDK)
**Python:** >= 3.10
**Backend:** REST API (Go-based, separate repo)
**Architecture:** Bridge + Active Record + Rich Object Navigation

---

## Development Commands

### Install & Setup

```bash
# Install package in editable mode
pip install -e .

# Install with dev dependencies
pip install -e ".[dev]"

# Install with mock server dependencies
pip install -e ".[mock]"
```

### Testing

```bash
# Run all tests
pytest

# Run tests with coverage
pytest --cov=care --cov-report=html

# Run specific test file
pytest tests/test_client.py

# Run specific test
pytest tests/test_client.py::test_get_project
```

### Mock Server

```bash
# Start mock backend (for testing/examples)
python mock_server.py

# Runs on http://localhost:8080
# Provides endpoints: /api/v1/projects, /datasets, /annotations
```

### Running Examples

```bash
# Set environment variables (create .env file)
# NER_API_BASE_URL=http://localhost:8080
# NER_PROJECT_ID=proj-123

# Complete workflow (create project + upload + annotate)
python examples/create_project_workflow.py

# Manual annotation (existing project)
python examples/manual_annotation_workflow.py
```

---

## Architecture (Big Picture)

**Layered Architecture (Step-down Rule):**

```
Level 3: Domain Objects (business language)
  ├── Project (Aggregate Root) → get_dataset()
  ├── Dataset (Corpus) → sentences(), upload_from_file()
  ├── Sentence → create_annotation(), get_annotation()
  └── AnnotationDraft (Builder + Active Record) → add_entity(), save()

Level 2: NERClient (Bridge - Unify + Parse + Handle)
  ├── Translates business operations → HTTP
  ├── Parses JSON → Domain objects
  └── Handles exceptions (APIError)

Level 1: HTTPClient (API Client - INTERNAL)
  ├── Each method = 1 OpenAPI endpoint
  ├── Knows: URLs, HTTP methods, payloads
  └── Returns: Raw JSON (dict/list)
```

**Key Pattern:** Domain objects speak business language (`save()`, `get()`, `create()`), NERClient translates to HTTP, HTTPClient executes API calls.

**Critical Principles:**
1. **Rich Object Navigation** - Navigate through objects: `project.get_dataset().sentences()`
2. **Active Record** - Objects persist themselves: `draft.save()`
3. **Bridge Pattern** - Domain portable (HTTP, MCP, file, socket)
4. **Lazy Iterator** - Memory-efficient chunked fetching (100 sentences/chunk)
5. **Step-down Rule** - NO zigzag (Level 3 → Level 2 → Level 1)

---

## File Structure

```
care/ner/client/           # Main package (Level 2 + Level 3)
├── __init__.py            # Public exports
├── client.py              # NERClient (Bridge - Unify + Parse + Handle)
├── http_client.py         # HTTPClient (API Client - INTERNAL, not exported)
├── project.py             # Project (Aggregate Root)
├── dataset.py             # Dataset (Corpus + iteration)
├── sentence.py            # Sentence (factory methods)
├── annotation_draft.py    # AnnotationDraft (Builder + Active Record)
├── models.py              # Entity (Pydantic validation)
├── exceptions.py          # NERClientError, APIError, etc.
├── CLAUDE.md              # Agent-native guide (detailed)
└── ARCHITECTURE.md        # Architecture diagrams + flows

docs/
├── adrs/python-client/    # Architectural Decision Records
│   ├── 001-http-client-separation.md
│   ├── 002-bridge-adapter-pattern.md
│   ├── 003-step-down-rule.md
│   ├── 004-rich-object-navigation.md
│   ├── 005-active-record-pattern.md
│   └── 006-file-upload-pattern.md
├── API ENDPOINTS.md       # Backend API spec
├── DOMAIN.md              # Domain model (entities, value objects)
└── CONTEXTS.md            # Bounded contexts

examples/
├── create_project_workflow.py     # Complete lifecycle (create → upload → annotate)
├── manual_annotation_workflow.py  # Annotation with existing project
├── data/medical_corpus.txt        # Sample sentences (1 per line)
└── README.md                      # Usage patterns + troubleshooting

DIRECTIVAS/                # Visiona meta-design patterns (Ernesto's framework)
```

---

## Code Modification Guidelines

### Adding New API Endpoint Support

**1. Add method to `http_client.py` (Level 1):**
```python
def get_entity_classes(self, project_id: str) -> dict:
    """GET /projects/{id}/entity-classes"""
    response = self._session.get(f"{self._base_url}/projects/{project_id}/entity-classes")
    response.raise_for_status()
    return response.json()
```

**2. Add business method to `client.py` (Level 2):**
```python
def get_entity_classes(self, project_id: str) -> list[EntityClass]:
    """Get entity classes (business operation)."""
    try:
        data = self._http.get_entity_classes(project_id)  # Unify
    except APIError:
        raise  # Handle

    # Parse: JSON → Domain objects
    return [EntityClass(**ec) for ec in data['entity_classes']]
```

**3. Add domain method to `project.py` (Level 3):**
```python
def entity_classes(self) -> list[EntityClass]:
    """Get entity classes for this project."""
    return self._client.get_entity_classes(self.id)
```

**Rule:** Each level speaks ONE abstraction level. NO zigzag (Domain → HTTP directly).

---

### Adding Entity Validation

**Modify `models.py`:**
```python
@field_validator('label')
@classmethod
def label_must_be_uppercase(cls, v: str) -> str:
    if not v.isupper():
        raise ValueError(f"label must be uppercase: {v}")
    return v
```

**Fail Fast:** Validation at construction time (not runtime).

---

### Adding Domain Method to AnnotationDraft

**Modify `annotation_draft.py`:**
```python
def remove_entity(self, index: int) -> 'AnnotationDraft':
    """Remove entity at index (builder pattern)."""
    self._entities.pop(index)
    return self  # Method chaining
```

**Export in `__init__.py`** if public API.

---

### Changing Chunk Size Default

**Modify `client.py:44`:**
```python
def __init__(self, base_url: str, chunk_size: int = 200):  # Changed from 100
```

---

## Anti-Patterns (DON'T)

**❌ NO business logic in NERClient:**
```python
# BAD - validation in client
def save_annotation(self, ...):
    if end <= start:  # Business rule in adapter
        raise ValueError(...)

# GOOD - validation in Entity (Pydantic)
Entity(start=start, end=end, label=label)  # Validates at construction
```

**❌ NO break Active Record:**
```python
# BAD
client.save_annotation(draft)  # Explicit save via client

# GOOD
draft.save()  # Object saves itself
```

**❌ NO eager loading:**
```python
# BAD - loads all in memory
sentences = client.fetch_all_sentences(...)

# GOOD - lazy iterator (chunked)
for sentence in dataset.sentences():
    ...
```

**❌ NO domain objects calling HTTP directly:**
```python
# BAD - violates Step-down Rule
class Sentence:
    def save(self):
        response = requests.post(...)  # Domain → HTTP (zigzag)

# GOOD - respects Step-down Rule
class Sentence:
    def save(self):
        self._client.save_annotation(...)  # Domain → Bridge
```

---

## Design Principles (Visiona Manifesto Applied)

**From Global Context (`~/.claude/CLAUDE.md`):**
- ✅ **Complejidad por diseño** - Lazy iterator handles 100K+ sentences (memory efficient)
- ✅ **Fail Fast** - Pydantic validates at construction (not runtime)
- ✅ **Cohesión > Ubicación** - Modules by responsibility (client ≠ http_client ≠ domain)
- ✅ **Desacoplamiento con propósito** - Bridge pattern enables transport portability
- ✅ **Active Record** - "Simple para leer, NO simple para escribir una vez"
- ✅ **The Big Picture first** - ARCHITECTURE.md before implementation details

**Patterns Applied:**
- **Bridge/Adapter** - NERClient translates business ↔ HTTP
- **Active Record** - Domain objects persist themselves
- **Builder** - AnnotationDraft (fluent method chaining)
- **Lazy Iterator** - Generator pattern (yield)
- **Context Manager** - Pythonic resource cleanup (`with NERClient(...) as client:`)

---

## Testing Strategy

**Mock client in tests:**
```python
from unittest.mock import Mock

mock_client = Mock()
sentence = Sentence(0, "text", "proj-id", mock_client)
draft = sentence.create_annotation("manual")
draft.add_entity(0, 4, "PER").save()

mock_client.save_annotation.assert_called_once()
```

**Test validation:**
```python
from pydantic import ValidationError

# Entity validation at construction
with pytest.raises(ValidationError):
    Entity(start=5, end=5, label="PER")  # end <= start
```

---

## User Journey (Typical Usage)

### Journey 1: Annotate Existing Project

```python
with NERClient("http://localhost:8080") as client:
    # 1. Get project (fetches dataset_ref from backend)
    project = client.get_project("proj-123")

    # 2. Navigate to dataset (uses dataset_ref, no param needed)
    dataset = project.get_dataset()

    # 3. Lazy iterate sentences (chunked, memory-efficient)
    for sentence in dataset.sentences():
        # 4. Create annotation draft
        draft = sentence.create_annotation("manual")

        # 5. Build + save (fluent API)
        draft.add_entity(0, 4, "PER") \
             .add_entity(14, 19, "ORG") \
             .save()
```

### Journey 2: Create Project + Upload Dataset

```python
with NERClient("http://localhost:8080") as client:
    # 1. Create project with entity classes
    project = client.create_project(
        name="medical-ner",
        entity_classes=[
            {"code": "PER", "label": "Person", "color": "#FF5733"}
        ]
    )

    # 2. Create dataset
    dataset = client.create_dataset(name="corpus-2024")

    # 3. Upload from file (auto-detects format: .txt, .json)
    result = dataset.upload_from_file("data/corpus.txt")
    print(f"Uploaded {result['lines_added']} sentences")

    # 4. Link dataset to project
    project.link_dataset(dataset.id)

    # 5. Annotate (rich navigation)
    for sentence in project.dataset.sentences():
        draft = sentence.create_annotation("manual")
        draft.add_entity(0, 4, "PER").save()
```

---

## Common Tasks

**Read existing annotations:**
```python
for sentence in dataset.sentences():
    draft = sentence.get_annotation("manual")
    if draft:
        for entity in draft.entities:
            print(f"{entity.label}: {sentence.text[entity.start:entity.end]}")
```

**Update annotation:**
```python
draft = sentence.get_annotation("manual")
draft.add_entity(20, 25, "DATE")  # Add new entity
draft.save()  # Update backend
```

**Export to SpaCy format:**
```python
spacy_data = project.export_spacy()
with open("training_data.json", "w") as f:
    json.dump(spacy_data, f, indent=2)
```

---

## Dependencies

**Runtime:**
- `pydantic>=2.12.5` - Validation (uses `.model_dump()`, not `.dict()`)
- `requests>=2.32.5` - HTTP client
- `python-dotenv>=1.0.0` - Environment variables

**Dev:**
- `pytest>=7.4.0` - Testing
- `pytest-cov>=4.1.0` - Coverage

**Mock:**
- `flask>=3.1.2` - Mock server

---

## Backend API Expectations

**Base URL:** `http://localhost:8080`

**Key Endpoints:**
```
GET    /api/v1/projects/{id}              # Get project
POST   /api/v1/projects                   # Create project
GET    /api/v1/datasets/{id}              # Get dataset
POST   /api/v1/datasets                   # Create dataset
POST   /api/v1/datasets/{id}/upload       # Upload sentences (text/plain or application/json)
GET    /api/v1/datasets/{id}/chunk        # Get sentences chunk (offset, limit)
GET    /api/v1/projects/{id}/annotations  # Get annotation
POST   /api/v1/projects/{id}/annotations  # Save annotation
```

**See:** `docs/API ENDPOINTS.md` for complete spec.

---

## Documentation Hierarchy

**For quick start:**
1. This file (CLAUDE.md) - High-level overview
2. `examples/README.md` - Usage patterns
3. `examples/create_project_workflow.py` - Complete example

**For architecture deep-dive:**
1. `care/ner/client/ARCHITECTURE.md` - Diagrams + flows
2. `care/ner/client/CLAUDE.md` - Agent-native guide (detailed)
3. `docs/adrs/python-client/` - Architectural decisions

**For domain modeling:**
1. `docs/DOMAIN.md` - Domain entities + value objects

---

## Version Notes

**Current:** v1.1.0
**Status:** Production-ready

**Pydantic v2:**
- Uses `.model_dump()` (not `.dict()`)
- `@field_validator` (not `@validator`)

**Python >= 3.10:**
- Type hints: `list[Entity]` (not `List[Entity]`)
- Union types: `str | Path` (not `Union[str, Path]`)

**v1.1.0 Features:**
- Multi-format upload (`.txt` → text/plain, `.json` → application/json)
- `dataset.upload_from_file()` - Auto-detect format
- File validation at load time (fail fast)

---

## Related Projects

**Backend:** Go-based REST API (separate repo)
**Frontend:** (TBD)
**DIRECTIVAS:** Visiona meta-design patterns (Ernesto's framework)

---

**Last Updated:** 2025-12-18
**Maintainer:** Ernesto @ Visiona (pair programming with Gaby de Visiona)
