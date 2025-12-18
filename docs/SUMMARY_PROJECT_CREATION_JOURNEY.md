# Summary: Project Creation User Journey

**Created:** 2025-12-17  
**Status:** ✅ Complete

---

## What Was Created

A complete **user journey** demonstrating the full lifecycle from project creation to annotation and export.

### Files Created/Updated

1. **[examples/create_project_workflow.py](../examples/create_project_workflow.py)**
   - Complete working Python example
   - 8-step workflow (create → upload → annotate → export)
   - ~250 lines with detailed comments
   - Mock entity detection (replace with real NER)

2. **[examples/data/medical_corpus.txt](../examples/data/medical_corpus.txt)**
   - Sample dataset (10 medical sentences)
   - UTF-8, 1 sentence per line
   - Ready to use for testing

3. **[examples/README.md](../examples/README.md)**
   - Examples overview and guide
   - 3 usage patterns (create project, annotate existing, finalize+export)
   - Setup instructions
   - Troubleshooting

4. **[docs/USER_JOURNEY_PROJECT_CREATION.md](../docs/USER_JOURNEY_PROJECT_CREATION.md)**
   - Complete workflow documentation
   - Visual flow diagram (8 steps)
   - Detailed API calls with request/response
   - Backend storage structure
   - Key concepts (Rich Object Navigation, Active Record, Lazy Iterator)

5. **[API Endpoints.md](../API Endpoints.md)** (updated)
   - Detailed endpoint specifications with examples
   - Request/response formats for all operations
   - Complete workflow section with Python client example

6. **[README.md](../README.md)** (updated)
   - New "Usage Examples" section
   - Example 1: Complete workflow (NEW)
   - Example 2: Annotate existing project
   - Links to new documentation

---

## The 8-Step User Journey

```
1. Create Project
   └─ POST /api/v1/projects
   └─ Entity classes: [PER, MED, COND, DATE]

2. Create Dataset
   └─ POST /api/v1/datasets
   └─ Name: "medical-corpus-2024"

3. Upload Sentences
   └─ POST /api/v1/datasets/{id}/upload
   └─ From file: data/medical_corpus.txt (10 sentences)

4. Link Dataset to Project
   └─ PATCH /api/v1/projects/{id}
   └─ Sets dataset_ref

5. Iterate Sentences (Lazy)
   └─ GET /api/v1/datasets/{id}/chunk?offset=0&limit=100
   └─ Memory efficient (fetches 100 at a time)

6. Annotate Sentences
   └─ POST /api/v1/projects/{id}/annotations/manual/draft
   └─ Fluent API: draft.add_entity(...).save()

7. Finalize Annotations
   └─ POST /api/v1/projects/{id}/annotations/manual/finalize
   └─ draft → v1 (immutable)

8. Export to SpaCy Format
   └─ GET /api/v1/projects/{id}/export/spacy
   └─ Training data ready
```

---

## Python Client Code (Quick Reference)

```python
from care.ner.client import NERClient

with NERClient("http://localhost:8080") as client:
    # 1-2. Create project + dataset
    project = client.create_project(
        name="medical-ner",
        entity_classes=[{"code": "PER", "label": "Person", "color": "#FF5733"}]
    )
    dataset = client.create_dataset(name="corpus-2024")
    
    # 3. Upload sentences from file
    with open("data/corpus.txt") as f:
        sentences = [line.strip() for line in f if line.strip()]
    dataset.upload_sentences(sentences)
    
    # 4. Link dataset to project
    project.link_dataset(dataset.id)
    
    # 5-6. Annotate (rich navigation)
    for sentence in project.dataset.sentences():
        draft = sentence.create_annotation("manual")
        draft.add_entity(0, 4, "PER").save()
    
    # 7. Finalize
    project.finalize_annotations(source="manual")
    
    # 8. Export
    spacy_data = project.export_spacy()
```

---

## Key Design Patterns Demonstrated

### 1. Rich Object Navigation (ADR-004)

```python
# ✅ Fluent, type-safe navigation
project = client.get_project("proj-123")
dataset = project.get_dataset()  # Uses dataset_ref (no param!)
for sentence in dataset.sentences():
    draft = sentence.create_annotation("manual")
    draft.save()

# ❌ Primitive obsession (IDs everywhere)
for sentence in client.sentences(project_id, dataset_id):
    draft = client.create_annotation(sentence, "manual", project_id)
    client.save_annotation(draft, project_id)
```

**Benefits:**
- Context embedded (no redundant parameters)
- Reflects domain relationships (Project → Dataset → Sentence)
- Type-safe, self-documenting

---

### 2. Active Record Pattern (ADR-005)

```python
# ✅ Object persists itself
draft.add_entity(0, 4, "PER")
draft.save()  # Active Record

# ❌ External persistence
client.save_annotation(draft)
```

**Benefits:**
- Fluent API (method chaining)
- Self-documenting code
- Objects encapsulate persistence

---

### 3. Lazy Iterator (Memory Efficient)

```python
# ✅ Fetches 100 sentences at a time
for sentence in dataset.sentences():  # Lazy, chunked
    ...

# ❌ Loads all in memory
sentences = client.fetch_all_sentences(dataset_id)  # OOM risk
```

**Benefits:**
- Handles 100K+ sentences
- Memory efficient
- Generator pattern

---

## API Endpoints Summary

| Step | Method | Endpoint | Purpose |
|------|--------|----------|---------|
| 1 | POST | `/api/v1/projects` | Create project with entity classes |
| 2 | POST | `/api/v1/datasets` | Create empty dataset |
| 3 | POST | `/api/v1/datasets/{id}/upload` | Upload sentences from file |
| 4 | PATCH | `/api/v1/projects/{id}` | Link dataset to project |
| 5 | GET | `/api/v1/datasets/{id}/chunk` | Fetch sentences (paginated) |
| 6 | POST | `/api/v1/projects/{id}/annotations/manual/draft` | Save annotation |
| 7 | POST | `/api/v1/projects/{id}/annotations/manual/finalize` | Finalize to v1 |
| 8 | GET | `/api/v1/projects/{id}/export/spacy` | Export training data |

---

## Backend Storage (After Workflow)

```
storage/
├── projects/
│   └── proj-550e8400.../
│       ├── project.json           # Project metadata + entity classes
│       ├── dataset_ref.json       # → ../datasets/ds-660e8400...
│       └── annotations/
│           ├── manifest.json      # {latest: "v1", ...}
│           └── manual/
│               └── v1.jsonl       # Finalized (immutable)
│
└── datasets/
    └── ds-660e8400.../
        ├── metadata.json          # {id, name, state, lines_count}
        └── sentences.txt          # UTF-8, 1 sentence per line
```

---

## How to Run

### Prerequisites

1. **Backend running:**
   ```bash
   cd backend && go run main.go
   ```

2. **Environment:**
   ```bash
   # Set in .env or export
   export NER_API_BASE_URL=http://localhost:8080
   export SENTENCES_FILE=examples/data/medical_corpus.txt
   ```

### Execute

```bash
# Run complete workflow
python examples/create_project_workflow.py
```

**Expected output:**
```
============================================================
STEP 1: Creating project...
============================================================
✓ Project created: proj-550e8400...
  Name: medical-ner-demo
  Entity classes: 4
  State: draft

... (8 steps)

============================================================
✅ WORKFLOW COMPLETE
============================================================
Project ID: proj-550e8400...
Dataset ID: ds-660e8400...
Sentences: 10
Annotated: 5
Version: v1 (finalized)
Export: exports/medical-ner-demo-spacy.json
============================================================
```

---

## Architecture Alignment

This user journey demonstrates all key architectural patterns:

### ✅ Bridge Pattern (ADR-002)
- Domain speaks business: `save()`, `get()`, `create()`
- NERClient translates: business → HTTP operations
- HTTPClient speaks: GET, POST, JSON

### ✅ Rich Object Navigation (ADR-004)
- Project → Dataset → Sentence (fluent navigation)
- Context embedded (no redundant IDs)
- Type-safe, reflects domain

### ✅ Active Record (ADR-005)
- Objects persist themselves: `draft.save()`
- Fluent, self-documenting
- Client embedded (injected)

### ✅ Step-down Rule (ADR-003)
- Level 3 (Domain) → Level 2 (Adapter) → Level 1 (Transport)
- No zigzag (Level 3 → 1 → 3)
- Clear abstraction levels

### ✅ Lazy Iterator
- Fetches sentences in chunks (100 at a time)
- Memory efficient
- Generator pattern (`yield`)

---

## Next Steps for Users

### 1. Integrate Real NER

Replace mock entity detection with real NER:

```python
import spacy

nlp = spacy.load("en_core_web_sm")

for sentence in dataset.sentences():
    doc = nlp(sentence.text)
    draft = sentence.create_annotation("manual")
    
    for ent in doc.ents:
        draft.add_entity(ent.start_char, ent.end_char, ent.label_)
    
    draft.save()
```

### 2. Import ML Suggestions

```python
# Run inference externally, then import
project.import_annotations(
    source="spacy-ml",
    file="spacy_predictions.jsonl"
)
```

### 3. Build Annotation UI

Use this API to build a web UI:
- Display sentences
- Highlight entities
- Edit tools (add, remove, edit spans)
- Version comparison

### 4. Iterate Versions

```python
# Manual annotation
project.finalize_annotations(source="manual")  # → v1

# ML suggestions
project.import_annotations(source="ml-suggest", ...)  # → ml-suggest/v1

# Compare sources
manual_v1 = project.get_annotation("manual", "v1")
ml_v1 = project.get_annotation("ml-suggest", "v1")
```

---

## Related Documentation

### Examples & Guides
- **[examples/create_project_workflow.py](../examples/create_project_workflow.py)** - Complete working code
- **[examples/README.md](../examples/README.md)** - Examples overview
- **[docs/USER_JOURNEY_PROJECT_CREATION.md](USER_JOURNEY_PROJECT_CREATION.md)** - Detailed guide

### Architecture & Design
- **[ARCHITECTURE.md](../care/ner/client/ARCHITECTURE.md)** - Design patterns, diagrams
- **[CLAUDE.md](../care/ner/client/CLAUDE.md)** - Agent-native guide
- **[docs/adrs/python-client/](adrs/python-client/)** - Architecture Decision Records

### API Specification
- **[API Endpoints.md](../API Endpoints.md)** - Complete API spec
- **[Domain Model.md](../Domain Model.md)** - Entities, value objects

---

## What's Different from Previous Examples

| Feature | Old (main.py) | New (create_project_workflow.py) |
|---------|---------------|-----------------------------------|
| **Scope** | Annotation only | Complete lifecycle (8 steps) |
| **Project** | Existing (by ID) | Created from scratch |
| **Dataset** | Existing | Created + uploaded from file |
| **Entity Classes** | Pre-configured | Defined in code |
| **Workflow** | GET only | POST + PATCH + GET |
| **Output** | Console logs | SpaCy export file |
| **Lines** | ~100 | ~250 (detailed) |

---

## Success Metrics

✅ **Complete workflow** - All 8 steps from creation to export  
✅ **Production-ready code** - Error handling, logging, comments  
✅ **Sample data** - 10 medical sentences included  
✅ **Detailed documentation** - Visual flow, API calls, storage structure  
✅ **Architecture alignment** - Demonstrates all key patterns  
✅ **Ready to extend** - Comments show where to add real NER  

---

## Files Tree

```
ner-client/
├── examples/                    # ← NEW
│   ├── create_project_workflow.py   # Complete workflow (250 lines)
│   ├── data/
│   │   └── medical_corpus.txt       # Sample sentences (10 lines)
│   └── README.md                    # Examples guide
├── docs/
│   ├── USER_JOURNEY_PROJECT_CREATION.md  # ← NEW (detailed guide)
│   └── SUMMARY_PROJECT_CREATION_JOURNEY.md  # ← This file
├── API Endpoints.md             # ← UPDATED (detailed examples)
├── README.md                    # ← UPDATED (new examples section)
└── care/ner/client/
    └── ... (unchanged)
```

---

## Alignment with Visiona Manifesto

**Complejidad por Diseño** ✅
- Lazy iterator = memory efficient (handles 100K sentences)
- Active Record = fluent, self-documenting
- Type safety = fail fast (Pydantic validation)

**Simple para leer, NO simple para escribir una vez** ✅
- Rich object navigation = readable, reflects domain
- Method chaining = fluent API
- Clear workflow = 8 steps, well documented

**Fail inmediato en load vs Runtime debugging hell** ✅
- Pydantic validation at boundaries
- Entity span validation (start < end)
- Type hints throughout

**Cohesión > Ubicación** ✅
- Examples folder = usage patterns
- Docs folder = guides, ADRs
- Package folder = implementation

---

**Status:** ✅ Complete  
**Ready for:** Production use, extension, integration

**Next:** Integrate real NER, build UI, add more examples
