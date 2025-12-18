# CLAUDE.md - NER Client Package

Agent-native guide for `care.ner.client` package.

---

## Quick Navigation (What to Read)

**Understanding the design:**
- This file (Big Picture, decisions, user journey)
- `ARCHITECTURE.md` (detailed diagrams, flow examples)
- `docs/adrs/python-client/` (architectural decisions)

**Modifying specific behavior:**
- `http_client.py` - API Client (OpenAPI endpoints, INTERNAL)
- `client.py` - Business adapter (unify + parse + handle)
- `project.py` - Project navigation (Aggregate Root, 1:1 to Dataset)
- `dataset.py` - Dataset navigation + iteration (lazy sentences)
- `sentence.py` - Sentence factory methods (get/create annotation)
- `annotation_draft.py` - Builder + Active Record (add_entity, save)
- `models.py` - Entity validation (Pydantic)
- `exceptions.py` - Custom exceptions

**Adding features:**
- New API endpoint → `http_client.py` (add method = 1 endpoint)
- New business operation → `client.py` (unify + parse + handle)
- New navigation method → `project.py` or `dataset.py`
- New domain operation → `sentence.py` or `annotation_draft.py`
- New entity validation → `models.py` (add @field_validator)
- New exception type → `exceptions.py` + export in `__init__.py`

---

## Big Picture (Architecture)

**Pattern**: Rich Object Navigation + Active Record + Lazy Iterator + Bridge

```
User Code
    ↓
Domain Objects (speak business language)
  ├── Project: get_dataset()  ← Aggregate Root
  ├── Dataset: sentences()  ← Corpus
  ├── Sentence: get_annotation(), create_annotation()
  └── AnnotationDraft: save()  ← Active Record
    ↓
NERClient (BRIDGE - translates business ↔ transport)
  ├── get_project() → Project
  ├── get_dataset() → Dataset
  ├── sentences() → Iterator[Sentence]
  ├── get_annotation() → dict | None
  └── save_annotation() → None
    ↓
HTTPClient (transport - speaks HTTP/JSON only)
  ├── get_project(id) → JSON
  ├── get_dataset(id) → JSON
  ├── get_sentences_chunk(id, offset, limit) → JSON
  ├── get_annotation(proj, source, index) → JSON
  └── save_annotation(proj, payload) → None

HIDDEN: Domain objects don't know about HTTP, JSON, sockets, files
```

**Layered Architecture (Step-down Rule):**

```
Level 1: HTTPClient (transport - knows HTTP/JSON, OpenAPI spec)
  └── get_project(), get_dataset(), get_sentences_chunk(), etc.
  
Level 2: NERClient (bridge - translates business ↔ HTTP)
  └── get_project(), get_dataset(), sentences(), get_annotation(), save_annotation()
  
Level 3: Domain (business - speaks save, find, create, navigate)
  └── Project, Dataset, Sentence, AnnotationDraft, Entity
```

**Key Decisions:**

1. **Rich Object Navigation** (ADR-004)
   - Project → Dataset → Sentence (fluent navigation)
   - Objects know how to navigate to related objects
   - NO primitive IDs everywhere
   - WHY: Reflects domain, fluent API, less errors

2. **Bridge Pattern** (ADR-002)
   - NERClient translates business ↔ transport
   - Domain objects speak: save, get, create (business)
   - NERClient translates: business → HTTP operations (Unify + Parse + Handle)
   - HTTPClient speaks: GET, POST, JSON (transport)
   - WHY: Domain objects portable (HTTP, MCP, socket, file)

3. **Active Record** (ADR-005)
   - `draft.save()` - object persists itself
   - Client injected via constructor
   - Speaks business language to client
   - WHY: Fluent API, self-documenting

4. **HTTP Client Separation** (ADR-001)
   - HTTPClient (Level 1) = API contract (OpenAPI spec)
   - NERClient (Level 2) = Business adapter
   - WHY: Step-down Rule, testability, maintainability

5. **Step-down Rule** (ADR-003)
   - Each level speaks ONE abstraction level
   - No zigzag (Level 3 → 1 → 3)
   - WHY: Readable, testable, maintainable

6. **Context Manager** (session cleanup)
   - `with NERClient(...) as client:`
   - Session auto-closed on exit
   - WHY: Resource cleanup, pythonic

7. **Lazy Iterator** (chunked fetching)
   - Fetches 100 sentences at a time (configurable)
   - Generator pattern (yield)
   - WHY: Memory efficient (100K sentences)

8. **Type Safety** (Pydantic validation)
   - Entity: `start >= 0`, `end > start`, `frozen=True`
   - Runtime validation at boundaries
   - WHY: Fail fast, clear errors

9. **Immutability** (where it matters)
   - Entity: frozen (Pydantic)
   - Sentence: no mutation methods
   - Project, Dataset: immutable (read from backend)
   - AnnotationDraft: mutable (builder pattern)
   - WHY: Clear lifecycle (draft → save → immutable)

---

## User Journey (Fluent API)

### Journey 1: Annotate Existing Project

```python
# Context manager (auto-cleanup)
with NERClient(base_url) as client:
    # 1. Get project (fetches from backend: dataset_ref, entity_classes, etc.)
    project = client.get_project(project_id)
    # → GET /projects/{id}
    # → Returns Project with dataset_ref
    
    # 2. Get THE dataset of this project (no param needed - uses dataset_ref!)
    dataset = project.get_dataset()  # Or: project.dataset (lazy property)
    # → GET /datasets/{dataset_ref}
    # → Returns Dataset with lines_count
    
    # 3. Lazy iterator (chunked, memory-efficient)
    for sentence in dataset.sentences():
        # → GET /datasets/{id}/chunk?offset=0&limit=100
        # → GET /datasets/{id}/chunk?offset=100&limit=100
        # ... (continues until all sentences fetched)
        
        # 4. Factory methods (get or create)
        draft = sentence.get_annotation("manual")
        if not draft:
            draft = sentence.create_annotation("manual")

        # 5. Builder pattern (fluent, method chaining)
        draft.add_entity(0, 4, "PER") \
             .add_entity(14, 19, "ORG") \
             .save()  # Active Record
        # → POST /projects/{id}/annotations
```

**Flow:**
1. Client creates session (context manager)
2. Client fetches Project (with dataset_ref)
3. Project navigates to Dataset (1:1 relationship)
4. Dataset yields Sentences (lazy, chunked)
5. Sentence creates AnnotationDraft (factory)
6. Draft builds entities (fluent)
7. Draft saves itself (Active Record)
8. Session closed (context manager exit)

---

### Journey 2: Create Project + Upload Dataset ⭐ NEW

```python
with NERClient(base_url) as client:
    # 1. Create project with entity classes
    project = client.create_project(
        name="medical-ner",
        entity_classes=[
            {"code": "PER", "label": "Person", "color": "#FF5733"}
        ]
    )
    # → POST /projects
    
    # 2. Create dataset
    dataset = client.create_dataset(name="corpus-2024")
    # → POST /datasets
    
    # 3. Upload sentences from file (1 line!) ⭐ NEW
    result = dataset.upload_from_file("data/corpus.txt")
    # → POST /datasets/{id}/upload (Content-Type: text/plain)
    # → Auto-detects format: .txt → text/plain, .json → application/json
    print(f"Uploaded {result['lines_added']} sentences")
    
    # Alternative: Upload from list (backwards compatible)
    # sentences = ["Sent 1.", "Sent 2."]
    # dataset.upload_sentences(sentences)
    # → POST /datasets/{id}/upload (Content-Type: application/json)
    
    # 4. Link dataset to project
    project.link_dataset(dataset.id)
    # → PATCH /projects/{id}
    
    # 5. Annotate (rich navigation)
    for sentence in project.dataset.sentences():
        draft = sentence.create_annotation("manual")
        draft.add_entity(0, 4, "PER").save()
```

**Flow:**
1. Create project → POST /projects
2. Create dataset → POST /datasets
3. Upload from file → POST /datasets/{id}/upload (auto-detect format)
4. Link dataset → PATCH /projects/{id}
5. Annotate → same as Journey 1

---

## File Responsibilities

### http_client.py (API Client - INTERNAL)

**Role:** API contract - each method = 1 OpenAPI endpoint

**DO:**
- Know OpenAPI spec (endpoints, payloads, methods)
- One method per endpoint
- Return raw JSON (dict/list)
- HTTP session management
- Raise APIError on failures

**DON'T:**
- Parse JSON to domain objects (that's NERClient's job)
- Know about domain concepts (Sentence, AnnotationDraft)
- Contain business logic
- Expose to end users (internal only)

**Key methods (OpenAPI endpoints):**
- `get_sentences(dataset_id, offset, limit)` → GET `/datasets/{id}/sentences`
- `get_annotation(project_id, source, index)` → GET `/projects/{id}/annotations?...`
- `save_annotation(project_id, payload)` → POST `/projects/{id}/annotations`

**Note:** INTERNAL - not exported in `__init__.py`. This is the CONTRACT with backend API.

---

### client.py (Business Adapter)

**Role:** Adapts HTTPClient (API) ↔ Domain objects

**3 Key Responsibilities:**

1. **UNIFY** (wrapper):
   - Call http_client methods with correct parameters
   - Coordinate API calls

2. **PARSE** (hydrate/serialize):
   - JSON → Domain objects (Sentence, AnnotationDraft)
   - Domain objects → JSON payloads (Entity → dict)

3. **HANDLE** (exceptions):
   - Catch APIError from http_client
   - Re-raise or transform for domain

**DO:**
- Delegate to http_client for API calls
- Convert between API and Domain
- Manage context manager lifecycle
- Inject self into domain objects (Active Record)

**DON'T:**
- Know HTTP details (URLs, status codes)
- Make HTTP calls directly (use http_client)
- Contain business rules (that's domain's job)

**Key methods:**
- `get_project(project_id)` → Project (unify + parse + handle)
- `get_dataset(project_id, dataset_id)` → Dataset (unify + parse + handle)
- `sentences(project_id, dataset_id, offset, limit)` → Iterator[Sentence] (unify + parse + handle)
- `get_annotation(project_id, source, index)` → dict | None (unify + parse + handle)
- `save_annotation(project_id, source, index, entities)` → None (unify + parse + handle)

**Flow example:**
```python
# User: project = client.get_project("proj-123")  [Level 3: business]
#   ↓
# client.get_project("proj-123")  [Level 2: adapter - unify + parse + handle]
#   ↓
# http.get_project("proj-123")  [Level 1: API client - GET /projects/{id}]

# User: draft.save()  [Level 3: business]
#   ↓
# client.save_annotation(...)  [Level 2: adapter - unify + parse + handle]
#   ↓
# http.save_annotation(project_id, payload)  [Level 1: API client - POST /annotations]
```

---

### project.py (Navigation Object)
**DO:**
- Navigate to related objects (Dataset)
- Carry project context (id, name)
- Speak business language to client

**DON'T:**
- Mutate project (immutable for now)
- Know about HTTP, JSON, transport
- Call HTTP directly

**Key methods:**
- `get_dataset(dataset_id)` - navigate to dataset within project

**Context embedded:**
- `id` - project UUID
- `name` - project name (optional)
- `_client` - for business operations

---

### dataset.py (Navigation + Iteration Object)
**DO:**
- Navigate to sentences (iteration)
- Carry dataset context (id, project_id, name)
- Speak business language to client
- Support pagination (offset, limit)

**DON'T:**
- Mutate dataset (immutable for now)
- Know about HTTP, JSON, transport
- Call HTTP directly

**Key methods:**
- `sentences(offset, limit)` - lazy iterator over sentences

**Context embedded:**
- `id` - dataset UUID
- `project_id` - parent project UUID
- `name` - dataset name (optional)
- `_client` - for business operations

---

### sentence.py (Immutable Domain Object)
**DO:**
- Factory methods for AnnotationDraft
- Speak business language to client
- Provide context (project_id, client)

**DON'T:**
- Mutate sentence (immutable)
- Know about HTTP, JSON, transport
- Call HTTP directly

**Key methods:**
- `get_annotation(source)` - asks client: "get annotation" (business)
- `create_annotation(source)` - factory for new draft

**Context embedded:**
- `_project_id` - business context
- `_client` - for business operations (NOT HTTP operations)

---

### annotation_draft.py (Builder + Active Record)
**DO:**
- Build entities (fluent API)
- Persist itself (Active Record)
- Speak business language to client
- Validate via Entity (Pydantic)

**DON'T:**
- Know about HTTP, JSON, transport
- Call HTTP directly (use client business methods)
- Expose internal client (encapsulation)

**Key methods:**
- `add_entity()` - builder (annotation_draft.py:51-73)
- `save()` - Active Record (annotation_draft.py:75-95)
- `entities` property - read-only access (annotation_draft.py:46-49)

**Pattern:**
- Mutable before save
- Can save multiple times (draft workflow)
- Client embedded (knows how to persist)

---

### models.py (Validation Boundary)
**DO:**
- Validate entity spans (Pydantic)
- Enforce immutability (frozen=True)
- Fail fast (raise ValueError)

**DON'T:**
- Business logic (just data)
- Persistence (that's Active Record's job)

**Validation:**
- `start >= 0` (Field constraint)
- `end > start` (field_validator)
- `frozen=True` (immutable)

---

### exceptions.py (Error Hierarchy)
```
NERClientError (base)
├── AnnotationNotFoundError (404)
├── InvalidEntityError (validation)
└── APIError (HTTP errors)
```

**When to raise:**
- `APIError` - HTTP failures (client.py)
- `AnnotationNotFoundError` - 404 specific
- `InvalidEntityError` - entity validation (not used yet, reserved)

---

## Common Modifications

### Add new validation to Entity
**File:** `models.py:36-42`
```python
@field_validator('label')
@classmethod
def label_must_be_uppercase(cls, v: str) -> str:
    if not v.isupper():
        raise ValueError(f"label must be uppercase: {v}")
    return v
```

### Add method to AnnotationDraft
**File:** `annotation_draft.py`
```python
def remove_entity(self, index: int) -> 'AnnotationDraft':
    """Remove entity at index."""
    self._entities.pop(index)
    return self  # Method chaining
```

### Add new upload format support ⭐ NEW
**File:** `http_client.py`
```python
def upload_dataset_csv(self, dataset_id: str, content: str) -> dict:
    """Upload CSV format."""
    response = self._session.post(
        f"{self._base_url}/datasets/{dataset_id}/upload",
        data=content.encode('utf-8'),
        headers={"Content-Type": "text/csv"}
    )
    response.raise_for_status()
    return response.json()
```

**File:** `client.py` - Add CSV detection
```python
elif file_path.suffix == '.csv':
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    return self._http.upload_dataset_csv(dataset_id, content)
```

### Change chunk size default
**File:** `client.py:42`
```python
def __init__(self, base_url: str, chunk_size: int = 200):  # Changed from 100
```

---

## Design Principles Applied

**From Visiona Manifesto:**
- ✅ Active Record - "Simple para leer, NO simple para escribir una vez"
- ✅ Lazy Iterator - Complejidad por diseño (memory efficient)
- ✅ Type Safety - "Fail inmediato en load vs Runtime debugging hell"
- ✅ Context Manager - Pythonic, fail-safe resource cleanup

**From Python Corpus:**
- ✅ Context manager (`__enter__`/`__exit__`) - requests.Session, file handling
- ✅ Iterator protocol (`yield`) - Django QuerySet, SQLAlchemy
- ✅ Pydantic validation - FastAPI, modern Python APIs
- ✅ Builder pattern - Click, many CLI tools

---

## Anti-Patterns (DON'T)

**❌ NO business logic in client:**
```python
# ❌ BAD
def save_annotation(self, ...):
    if end <= start:  # Validation in client
        raise ValueError(...)

# ✅ GOOD - validation in Entity (Pydantic)
Entity(start=start, end=end, label=label)  # Validates
```

**❌ NO break Active Record:**
```python
# ❌ BAD
client.save_annotation(draft)  # Explicit save via client

# ✅ GOOD - Active Record
draft.save()  # Object saves itself
```

**❌ NO eager loading:**
```python
# ❌ BAD
sentences = client.fetch_all_sentences(...)  # Load all in memory

# ✅ GOOD - lazy iterator
for sentence in client.sentences(...):  # Chunked
```

**❌ NO ignore session cleanup:**
```python
# ❌ BAD
client = NERClient(...)
for sentence in client.sentences(...):
    ...
# Session never closed

# ✅ GOOD - context manager
with NERClient(...) as client:
    for sentence in client.sentences(...):
        ...
# Session auto-closed
```

---

## Testing Strategy

**Mock client in tests:**
```python
from unittest.mock import Mock

# Mock client
mock_client = Mock()
mock_client._save_annotation = Mock()

# Create draft with mock
sentence = Sentence(0, "text", "proj-id", mock_client)
draft = sentence.create_annotation("manual")
draft.add_entity(0, 4, "PER").save()

# Assert
mock_client._save_annotation.assert_called_once()
```

**Test validation:**
```python
from pydantic import ValidationError

# Test Entity validation
with pytest.raises(ValidationError):
    Entity(start=5, end=5, label="PER")  # end <= start
```

---

## Dependencies

**Runtime:**
- `pydantic>=2.0` - validation (uses `.model_dump()`, not `.dict()`)
- `requests` - HTTP client

**Dev:**
- `python-dotenv` - env vars (optional, for main.py)

---

## Version Notes

**Pydantic v2:**
- Uses `.model_dump()` (not `.dict()`)
- `@field_validator` (not `@validator`)

**Python >= 3.10:**
- Type hints: `list[Entity]` (not `List[Entity]`)
- Union types: `str | Path` (not `Union[str, Path]`)
- `TypedDict` for dict type hints

**v1.1.0 (2025-12-17):** ⭐ NEW
- Multi-format upload support (text/plain, application/json)
- `dataset.upload_from_file()` - Auto-detect format
- `dataset.upload_sentences()` - Backwards compatible
- File validation at load time (fail fast)

---

## Quick Checklist (New Features)

Before adding a feature:
- [ ] Which file? (client, sentence, draft, models?)
- [ ] Does it mutate? (if yes, AnnotationDraft; if no, read-only)
- [ ] Does it need HTTP? (if yes, client; if no, domain logic)
- [ ] Does it validate? (if yes, Pydantic in models)
- [ ] Export in `__init__.py`? (if public API)
- [ ] Add docstring with example
- [ ] Update this CLAUDE.md if architecture changes

---

## Related Documentation

**ADRs** (Architectural Decision Records):
- `docs/adrs/python-client/README.md` - ADR index
- `docs/adrs/python-client/001-http-client-separation.md`
- `docs/adrs/python-client/002-bridge-adapter-pattern.md`
- `docs/adrs/python-client/003-step-down-rule.md`
- `docs/adrs/python-client/004-rich-object-navigation.md`
- `docs/adrs/python-client/005-active-record-pattern.md`

**Architecture:**
- `ARCHITECTURE.md` - Complete architecture guide with diagrams

**Package:**
- `__init__.py` - Public exports (NERClient, Project, Dataset, etc.)

---

## What's New (v1.1.0)

### Multi-format Upload ⭐

**Before (verbose):**
```python
with open("corpus.txt", "r", encoding="utf-8") as f:
    sentences = [line.strip() for line in f if line.strip()]
dataset.upload_sentences(sentences)
```

**After (clean):**
```python
# Auto-detects format (.txt → text/plain, .json → application/json)
dataset.upload_from_file("corpus.txt")  # 1 line!
```

**Supports:**
- `.txt` files → text/plain (1 sentence per line)
- `.json` files → application/json ({"sentences": [...]})
- Backwards compatible: `upload_sentences([...])` still works

**Benefits:**
- 80% less code (5 lines → 1 line)
- Auto-format detection
- File validation at load (fail fast)
- Respects all architecture patterns

**See:** 
- `docs/adrs/python-client/006-file-upload-pattern.md`
- `docs/FILE_UPLOAD_DESIGN_EXPLANATION.md`
- `WHATS_NEW.md`

---

**Last Updated:** 2025-12-17 (v1.1.0 - multi-format upload)
**Status:** Production-ready, rich object navigation + multi-format upload
