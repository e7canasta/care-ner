# Architecture - NER Client (Python)

**Pattern**: Bridge + Active Record + Rich Object Navigation + Step-down Rule

---

## Visual Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        USER CODE                             │
│  with NERClient(...) as client:                             │
│      project = client.get_project(project_id)               │
│      dataset = project.get_dataset()                        │
│      for sentence in dataset.sentences():                   │
│          draft = sentence.create_annotation("manual")       │
│          draft.add_entity(0, 4, "PER").save()              │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│         LEVEL 3: DOMAIN (Business Language)                  │
│                                                              │
│  Project (Aggregate Root)    Dataset (Corpus)               │
│  ├─ get_dataset()            ├─ sentences()                 │
│  └─ dataset (property)       └─ Iterator[Sentence]          │
│                                                              │
│  Sentence                    AnnotationDraft                 │
│  ├─ get_annotation()         ├─ add_entity()               │
│  └─ create_annotation()      └─ save()  ← Active Record    │
│                                                              │
│  Says: "save", "get", "create" (business operations)        │
│  Doesn't know: HTTP, JSON, sockets, files                   │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│  LEVEL 2: NERCLIENT (Business Adapter - Unify + Parse + Handle) │
│                                                              │
│  ┌─────────────────────────────────────────────────┐       │
│  │ 1. UNIFY (wrapper)                              │       │
│  │    Call http_client methods with correct params  │       │
│  └─────────────────────────────────────────────────┘       │
│                        ↓                                     │
│  ┌─────────────────────────────────────────────────┐       │
│  │ 2. PARSE (hydrate)                              │       │
│  │    • JSON → Domain (Project, Dataset, Sentence) │       │
│  │    • Domain objects → JSON payloads             │       │
│  └─────────────────────────────────────────────────┘       │
│                        ↓                                     │
│  ┌─────────────────────────────────────────────────┐       │
│  │ 3. HANDLE (exceptions)                          │       │
│  │    Catch APIError from http_client, re-raise    │       │
│  └─────────────────────────────────────────────────┘       │
│                                                              │
│  Methods:                                                    │
│  ├─ get_project() → Project                                 │
│  ├─ get_dataset() → Dataset                                 │
│  ├─ sentences() → Iterator[Sentence]                        │
│  ├─ get_annotation() → dict | None                         │
│  └─ save_annotation() → None                               │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│    LEVEL 1: HTTPCLIENT (API Client - Knows OpenAPI Spec)   │
│                                                              │
│  Each method = 1 OpenAPI endpoint:                          │
│  ├─ get_project(id) → GET /projects/{id}                   │
│  ├─ get_dataset(id) → GET /datasets/{id}                   │
│  ├─ get_sentences_chunk(id, offset, limit)                 │
│  │  → GET /datasets/{id}/chunk?offset=...                  │
│  ├─ get_annotation(proj, source, index)                    │
│  │  → GET /projects/{proj}/annotations?...                 │
│  └─ save_annotation(proj, payload)                         │
│     → POST /projects/{proj}/annotations                     │
│                                                              │
│  Knows: Endpoints, URLs, HTTP methods, payloads (OpenAPI)   │
│  Doesn't know: Project, Dataset, Sentence (domain)          │
│                                                              │
│  INTERNAL - Not exported to users                           │
└─────────────────────────────────────────────────────────────┘
                              ↓
                         HTTP/REST API
```

---

## Key Principles

### 1. **Rich Object Navigation** (ADR-004)

**Objects navigate to related objects** - no primitive IDs everywhere:

```python
# ✅ Rich objects (fluent, OOP)
project = client.get_project("proj-123")  # Fetches from backend
dataset = project.get_dataset()  # Or project.dataset (lazy property)
for sentence in dataset.sentences():
    draft = sentence.create_annotation("manual")
    draft.add_entity(0, 4, "PER").save()

# ❌ Primitive obsession (IDs everywhere)
for sentence in client.sentences(project_id, dataset_id):
    draft = client.create_annotation(sentence, "manual", project_id)
    client.save_annotation(draft, project_id)
```

**Benefits:**
- Fluent API (method chaining)
- Reflects domain relationships (Project → Dataset → Sentence)
- Context embedded (no redundant parameters)
- Type-safe navigation

---

### 2. **Bridge/Adapter Pattern** (ADR-002)

**NERClient is the ADAPTER** between domain and API client:

```python
# Domain speaks BUSINESS:
draft.save()  # "save annotation"

# ↓ NERClient (Adapter) ↓

client.save_annotation(project, source, index, entities)
  1. Unify: Prepare payload
  2. Parse: Entity objects → JSON
  3. Handle: Catch exceptions

# ↓ HTTPClient (API Client) ↓

http.save_annotation(project_id, payload)  # POST /projects/{id}/annotations
```

**Benefits:**
- HTTPClient = API contract (OpenAPI spec)
- NERClient = Business adapter (unify + parse + handle)
- Clear separation: API client vs Business adapter
- Easy to test (mock at any level)

---

### 3. **Step-down Rule** (ADR-003)

Each level speaks at ONE abstraction level, descends to next:

```
Level 3 (Domain): Business language
  ↓ calls
Level 2 (Bridge): Translates business → HTTP
  ↓ calls
Level 1 (Transport): HTTP/JSON only
```

**NO zigzag** (Level 3 → Level 1 → Level 3):

```python
# ❌ BAD (violates Step-down Rule):
class Sentence:
    def save(self):
        response = requests.post(...)  # Domain → HTTP directly

# ✅ GOOD (respects Step-down Rule):
class Sentence:
    def save(self):
        self._client.save_annotation(...)  # Domain → Bridge
```

---

### 4. **Active Record** (ADR-005)

Domain objects persist themselves via embedded client:

```python
# Objects know HOW to save (Active Record)
draft.save()

# But delegate WHAT/WHERE to client (Bridge)
# Client translates "save" → HTTP POST
```

**Benefits:**
- Fluent, self-documenting API
- Objects encapsulate their persistence
- Client handles translation

---

## File Responsibilities

### `http_client.py` (Level 1 - API Client)

**Speaks:** OpenAPI spec (endpoints, payloads, methods)
**Knows:** URLs, HTTP methods, request/response formats
**Returns:** Raw JSON (dict/list)

**Each method = 1 OpenAPI endpoint:**
- `get_project(project_id)` → GET `/projects/{id}`
- `get_dataset(dataset_id)` → GET `/datasets/{id}`
- `get_sentences_chunk(dataset_id, offset, limit)` → GET `/datasets/{id}/chunk`
- `get_annotation(project_id, source, index)` → GET `/projects/{id}/annotations?...`
- `save_annotation(project_id, payload)` → POST `/projects/{id}/annotations`
- `upload_dataset_raw(dataset_id, content, content_type)` → POST `/datasets/{id}/upload` ⭐ NEW
- `upload_dataset_json(dataset_id, payload)` → POST `/datasets/{id}/upload` ⭐ NEW

**Does NOT know:**
- Domain objects (Project, Dataset, Sentence, AnnotationDraft, Entity)
- Business rules
- How to parse JSON to domain objects

**This is the CONTRACT with the backend API.**
If API spec changes (new endpoint, different payload), change HERE ONLY.

**NOTE:** INTERNAL - not exported in `__init__.py`

---

### `client.py` (Level 2 - Business Adapter)

**Speaks:** Business language (get_project, get_dataset, sentences, etc.)
**Knows:** How to convert between API and Domain
**Adapts:** HTTPClient (API) ↔ Domain objects

**Responsibilities (3 key tasks):**

1. **UNIFY** (wrapper):
   - Call http_client methods with correct parameters
   - Coordinate multiple API calls if needed

2. **PARSE** (hydrate/serialize):
   - JSON → Domain objects (Project, Dataset, Sentence, AnnotationDraft)
   - Domain objects → JSON payloads

3. **HANDLE** (exceptions):
   - Catch APIError from http_client
   - Re-raise or transform for domain

**Methods:**
```python
get_project(project_id) → Project
  # Unify: call http_client.get_project()
  # Parse: JSON → Project object (with dataset_ref)
  # Handle: catch APIError

get_dataset(project_id, dataset_id) → Dataset
  # Unify: call http_client.get_dataset()
  # Parse: JSON → Dataset object
  # Handle: catch APIError

sentences(project_id, dataset_id, offset, limit) → Iterator[Sentence]
  # Unify: call http_client.get_sentences_chunk() in chunks
  # Parse: JSON list → Sentence objects
  # Handle: catch APIError

get_annotation(project_id, source, index) → dict | None
  # Unify: call http_client.get_annotation()
  # Parse: return JSON (domain hydrates)
  # Handle: catch APIError

save_annotation(project_id, source, index, entities) → None
  # Unify: prepare payload, call http_client.save_annotation()
  # Parse: Entity objects → JSON
  # Handle: catch APIError

upload_dataset_file(dataset_id, project_id, file_path) → dict ⭐ NEW
  # Unify: open file, call http_client methods
  # Parse: detect format (.txt → text/plain, .json → application/json)
  # Handle: FileNotFoundError, UnicodeDecodeError, APIError

upload_dataset_sentences(dataset_id, project_id, sentences) → dict ⭐ NEW
  # Unify: call http_client.upload_dataset_json()
  # Parse: list → JSON payload {"sentences": [...]}
  # Handle: catch APIError
```

---

### `project.py` (Level 3 - Domain: Aggregate Root)

**Speaks:** Business operations (get_dataset)
**Knows:** Project context, dataset reference
**Delegates:** To client (business operations)

**Does NOT know:**
- HTTP, JSON
- URLs, endpoints
- Transport mechanism

**Methods:**
```python
get_dataset() → Dataset  # Business operation (uses dataset_ref, no param needed)
dataset (property) → Dataset  # Lazy loading property
```

**Key Feature:** Project knows its dataset_ref (from backend), so `get_dataset()` needs NO parameters.

---

### `dataset.py` (Level 3 - Domain: Corpus)

**Speaks:** Business operations (sentences, upload)
**Knows:** Dataset context, iteration
**Delegates:** To client (business operations)

**Does NOT know:**
- HTTP, JSON
- URLs, endpoints
- Transport mechanism

**Methods:**
```python
sentences(offset=0, limit=None) → Iterator[Sentence]  # Business operation
upload_from_file(file_path) → dict  # Business operation ⭐ NEW
upload_sentences(sentences) → dict  # Business operation ⭐ NEW
```

**Key Features:** 
- Lazy iterator that yields Sentence objects. Handles pagination automatically.
- Upload from file with auto-format detection (.txt, .json)
- Upload from list (backwards compatible)

---

### `sentence.py` (Level 3 - Domain: Immutable Entity)

**Speaks:** Business operations (get, create)
**Knows:** Project context, sentence index
**Delegates:** To client (business operations)

**Does NOT know:**
- HTTP, JSON
- URLs, endpoints
- Transport mechanism

**Methods:**
```python
get_annotation(source) → AnnotationDraft | None  # Business
create_annotation(source) → AnnotationDraft  # Business
```

---

### `annotation_draft.py` (Level 3 - Domain)

**Speaks:** Business operations (add, save)
**Knows:** Entities, business rules
**Delegates:** To client (business operations)

**Active Record:**
```python
draft.add_entity(0, 4, "PER")  # Mutate
draft.save()  # Persist via client (business operation)
```

---

## Flow Examples

### Example 1: Rich Object Navigation (Complete User Journey)

```python
# USER CODE:
with NERClient("http://localhost:8080") as client:
    # 1. Get project (fetches from backend)
    project = client.get_project("proj-123")
    
    # 2. Get project's dataset (uses dataset_ref from backend)
    dataset = project.get_dataset()  # Or: project.dataset
    
    # 3. Iterate sentences (lazy, chunked)
    for sentence in dataset.sentences():
        # 4. Create annotation draft
        draft = sentence.create_annotation("manual")
        
        # 5. Build + save (fluent)
        draft.add_entity(0, 4, "PER") \
             .add_entity(14, 19, "ORG") \
             .save()

# FLOW:
# client.get_project() → http.get_project() → Project object
# project.get_dataset() → client.get_dataset() → http.get_dataset() → Dataset object
# dataset.sentences() → client.sentences() → http.get_sentences_chunk() → Sentence objects
# draft.save() → client.save_annotation() → http.save_annotation() → POST /annotations
```

---

### Example 1b: Upload Dataset + Annotate ⭐ NEW

```python
# USER CODE:
with NERClient("http://localhost:8080") as client:
    # 1-2. Create project + dataset
    project = client.create_project(name="medical-ner", entity_classes=[...])
    dataset = client.create_dataset(name="corpus-2024")
    
    # 3. Upload from file (1 line!) ⭐ NEW
    result = dataset.upload_from_file("data/corpus.txt")
    print(f"Uploaded {result['lines_added']} sentences")
    
    # Alternative: Upload from list (backwards compatible)
    # sentences = ["Sentence 1.", "Sentence 2."]
    # result = dataset.upload_sentences(sentences)
    
    # 4. Link + annotate
    project.link_dataset(dataset.id)
    for sentence in project.dataset.sentences():
        draft = sentence.create_annotation("manual")
        draft.add_entity(0, 4, "PER").save()

# FLOW:
# dataset.upload_from_file() → client.upload_dataset_file() 
#   → detects .txt format → http.upload_dataset_raw() 
#   → POST /datasets/{id}/upload (Content-Type: text/plain)
```

---

### Example 2: Save Annotation (Detailed Flow)

```python
# USER (Level 3):
draft.save()

# ↓ DOMAIN (Level 3 → Level 2):
# annotation_draft.py
def save(self):
    self._client.save_annotation(  # Business operation
        project_id=self._sentence._project_id,
        source=self._source,
        sentence_index=self._sentence.index,
        entities=self._entities
    )

# ↓ ADAPTER (Level 2 → Level 1):
# client.py
def save_annotation(self, project_id, source, sentence_index, entities):
    # 2. PARSE: Domain → JSON
    payload = {
        "source": source,
        "sentence_index": sentence_index,
        "entities": [e.model_dump() for e in entities]
    }
    
    try:
        # 1. UNIFY: Call http_client method
        self._http.save_annotation(
            project_id=project_id,
            payload=payload
        )
    except APIError:
        # 3. HANDLE: Re-raise
        raise

# ↓ API CLIENT (Level 1):
# http_client.py
def save_annotation(self, project_id, payload):
    # Knows: POST /projects/{id}/annotations
    response = self._session.post(
        f"{self._base_url}/projects/{project_id}/annotations",
        json=payload
    )
    response.raise_for_status()
```

**Flow:** Domain → Adapter (unify+parse+handle) → API Client (OpenAPI endpoint)

---

### Example 3: Get Annotation (Round Trip)

```python
# USER (Level 3):
draft = sentence.get_annotation("manual")

# ↓ DOMAIN (Level 3 → Level 2):
# sentence.py
def get_annotation(self, source):
    data = self._client.get_annotation(  # Business operation
        self._project_id, source, self.index
    )
    if not data:
        return None
    
    # Reconstruct domain object from data
    draft = AnnotationDraft(self, source, self._client)
    for e in data['entities']:
        draft.add_entity(e['start'], e['end'], e['label'])
    return draft

# ↓ ADAPTER (Level 2 → Level 1):
# client.py
def get_annotation(self, project_id, source, sentence_index):
    try:
        return self._http.get_annotation(  # Business → HTTP
            project_id=project_id,
            source=source,
            sentence_index=sentence_index
        )
    except APIError:
        raise

# ↓ API CLIENT (Level 1):
# http_client.py
def get_annotation(self, project_id, source, sentence_index):
    response = self._session.get(  # HTTP GET
        f"{self._base_url}/projects/{project_id}/annotations",
        params={"source": source, "sentence_index": sentence_index}
    )
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return response.json()  # JSON
```

**Flow:** Domain → Adapter → API Client → JSON → Adapter → Domain (round trip)

---

## Benefits of This Architecture

### 1. **Fluent API** (Rich Object Navigation)

Navigate through domain objects naturally:

```python
# ✅ Fluent, OOP, type-safe
project = client.get_project("proj-123")
dataset = project.get_dataset()  # Knows dataset_ref (no param!)
for sentence in dataset.sentences():
    draft = sentence.create_annotation("manual")
    draft.add_entity(0, 4, "PER").save()

# ❌ Primitive obsession (IDs everywhere, error-prone)
for sentence in client.sentences(project_id, dataset_id):
    draft = client.create_annotation(sentence, "manual", project_id)
    client.save_annotation(draft, project_id, source, index)
```

**Benefits:**
- Reflects domain relationships (1:1, 1:N)
- Context embedded (no redundant parameters)
- Type-safe (IDE autocomplete)
- Self-documenting code

---

### 2. **Portability** (Bridge Pattern)

Domain objects can use ANY backend:

```python
# HTTP backend (current)
client = NERClient("http://localhost:8080")

# Future: File backend
client = NERFileClient("/path/to/storage")

# Future: MCP backend
client = NERMCPClient(mcp_connection)

# Domain code UNCHANGED - same API:
project = client.get_project("proj-123")
dataset = project.get_dataset()
draft = sentence.create_annotation("manual")
draft.add_entity(0, 4, "PER").save()
```

---

### 3. **Testability** (Clean Layers)

Mock at ANY level:

```python
# Mock HTTP (test bridge + domain)
http = MockHTTPClient()
client = NERClient(http_client=http)

# Mock business operations (test domain only)
client = MockNERClient()
sentence = Sentence(index=0, text="...", client=client)
```

---

### 4. **Maintainability** (Step-down Rule)

Each file speaks ONE abstraction level:

- Change HTTP endpoints → only `http_client.py`
- Change business logic → only `client.py` (translation)
- Change domain navigation → only `project.py`, `dataset.py`, `sentence.py`
- Change domain rules → only domain objects

**NO cascading changes across levels**

---

### 5. **Readability** (Clear Responsibilities)

```python
# READ: Each level clear, descending
draft.save()  # "What" - business
  ↓
client.save_annotation(...)  # "How" - translation
  ↓
http.post(...)  # "Transport" - HTTP
```

---

## Anti-patterns (What We Avoid)

### ❌ Domain knows HTTP

```python
# BAD: Domain object talks HTTP directly
class AnnotationDraft:
    def save(self):
        response = requests.post(  # Domain → HTTP (zigzag)
            f"{self._base_url}/annotations",
            json={...}
        )
```

### ❌ Client without bridge translation

```python
# BAD: Client just wraps HTTP (no translation)
class NERClient:
    def save_annotation(self, url, json):
        return requests.post(url, json=json)  # Just HTTP wrapper
```

### ❌ Mixed abstraction levels

```python
# BAD: Business + HTTP in same method
def save_annotation(self, draft):
    # Validate business rules (Level 3)
    if not draft.entities:
        raise ValueError("No entities")
    
    # HTTP call (Level 1) - ZIGZAG!
    response = requests.post(...)
```

---

## Summary

**Architecture:**
- **Level 1 (HTTPClient):** API Client - knows OpenAPI spec (INTERNAL)
- **Level 2 (NERClient):** Business Adapter - unify + parse + handle
- **Level 3 (Domain):** Business logic - speaks business language
  - Project (Aggregate Root) → Dataset (Corpus) → Sentence → AnnotationDraft

**Key Responsibilities:**

| Layer | Knows | Responsibilities |
|-------|-------|-----------------|
| **HTTPClient** | OpenAPI spec, endpoints, payloads | Each method = 1 endpoint, return JSON |
| **NERClient** | How to adapt API ↔ Domain | Unify (call), Parse (hydrate), Handle (exceptions) |
| **Project** | Dataset reference (1:1) | Navigate to dataset (get_dataset) |
| **Dataset** | Sentence iteration | Lazy iterate sentences (sentences) |
| **Sentence** | Annotation operations | Create/get annotations (factory methods) |
| **AnnotationDraft** | Entity building, persistence | Add entities (builder), save (Active Record) |

**Key Benefits:**
- ✅ HTTPClient = API contract (change API → change here)
- ✅ NERClient = Business adapter (unify + parse + handle)
- ✅ Domain portable (HTTP, MCP, file, socket - change adapter only)
- ✅ Rich Object Navigation (fluent, type-safe, reflects domain)
- ✅ Step-down Rule (no zigzag)
- ✅ Active Record (fluent API)
- ✅ Testable at every level
- ✅ Clear responsibilities

**For users:** Fluent API, rich objects, self-documenting code.

---

## What's New (v1.1.0)

### Multi-format Upload Support ⭐

**User API (Before vs After):**

```python
# ❌ Before (5 lines, verbose)
with open("corpus.txt", "r", encoding="utf-8") as f:
    lines = f.readlines()
    sentences = [line.strip() for line in lines if line.strip()]
dataset.upload_sentences(sentences)

# ✅ After (1 line, clean)
dataset.upload_from_file("corpus.txt")  # Auto-detects format!
```

**Supported Formats:**
- `.txt` → text/plain (1 sentence per line)
- `.json` → application/json ({"sentences": [...]})

**Backend Multi-format:**
```http
# Option 1: text/plain
POST /datasets/{id}/upload
Content-Type: text/plain

Sentence 1.
Sentence 2.

# Option 2: application/json
POST /datasets/{id}/upload
Content-Type: application/json

{"sentences": ["Sentence 1.", "Sentence 2."]}
```

**Benefits:**
- 80% less code (5 lines → 1 line)
- Auto-format detection
- File validation at load (fail fast)
- Backwards compatible
- Respects all patterns (Step-down, Bridge, Active Record, Fail Fast)

**See:** 
- `docs/adrs/python-client/006-file-upload-pattern.md`
- `docs/FILE_UPLOAD_DESIGN_EXPLANATION.md`
- `WHATS_NEW.md`

---

## Related ADRs

See `docs/adrs/python-client/` for detailed architectural decisions:

- **[ADR-001](../../../docs/adrs/python-client/001-http-client-separation.md)** - HTTP Client Separation
- **[ADR-002](../../../docs/adrs/python-client/002-bridge-adapter-pattern.md)** - Bridge/Adapter Pattern
- **[ADR-003](../../../docs/adrs/python-client/003-step-down-rule.md)** - Step-down Rule
- **[ADR-004](../../../docs/adrs/python-client/004-rich-object-navigation.md)** - Rich Object Navigation
- **[ADR-005](../../../docs/adrs/python-client/005-active-record-pattern.md)** - Active Record Pattern
- **[ADR-006](../../../docs/adrs/python-client/006-file-upload-pattern.md)** - File Upload Pattern ⭐ NEW

---

**Last Updated:** 2025-12-17 (v1.1.0)
**Status:** Production-ready (Python 3.10+)
**Implementation:** Complete with rich object navigation + multi-format upload ⭐
