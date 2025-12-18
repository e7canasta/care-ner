# User Journey: Project Creation + Dataset Upload + Annotation

Complete workflow from project creation to annotation and export.

---

## Overview

This user journey demonstrates the **full lifecycle** of a NER annotation project:

1. ✅ **Create project** with entity classes
2. ✅ **Create dataset** 
3. ✅ **Upload sentences** from .txt file
4. ✅ **Link dataset** to project
5. ✅ **Annotate sentences** (fluent API)
6. ✅ **Finalize annotations** (draft → v1)
7. ✅ **Export** to SpaCy format

---

## Visual Flow

```
┌─────────────────────────────────────────────────────────────┐
│ STEP 1: Create Project                                       │
│ POST /api/v1/projects                                        │
│                                                              │
│ Input:                                                       │
│   • Project name: "medical-ner-demo"                        │
│   • Entity classes: [PER, MED, COND, DATE]                 │
│                                                              │
│ Output:                                                      │
│   • project_id: "proj-550e8400..."                          │
│   • state: "draft"                                          │
│   • dataset_ref: null                                       │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│ STEP 2: Create Dataset                                       │
│ POST /api/v1/datasets                                        │
│                                                              │
│ Input:                                                       │
│   • Dataset name: "medical-corpus-2024"                     │
│                                                              │
│ Output:                                                      │
│   • dataset_id: "ds-660e8400..."                            │
│   • state: "mutable"                                        │
│   • lines_count: 0                                          │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│ STEP 3: Upload Sentences from .txt File                     │
│ POST /api/v1/datasets/{id}/upload                           │
│                                                              │
│ Input:                                                       │
│   • File: data/medical_corpus.txt                           │
│   • Format: 1 sentence per line (UTF-8)                     │
│   • Count: 10 sentences                                     │
│                                                              │
│ Backend Storage:                                             │
│   datasets/{id}/sentences.txt                               │
│   ├─ Line 0: "Patient John Smith..."                        │
│   ├─ Line 1: "Diabetes mellitus..."                         │
│   └─ Line 9: "Follow-up appointment..."                     │
│                                                              │
│ Output:                                                      │
│   • lines_added: 10                                         │
│   • lines_count: 10                                         │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│ STEP 4: Link Dataset to Project                             │
│ PATCH /api/v1/projects/{id}                                 │
│                                                              │
│ Input:                                                       │
│   • dataset_ref: "ds-660e8400..."                           │
│   • state: "active"                                         │
│                                                              │
│ Backend Storage:                                             │
│   projects/{id}/project.json                                │
│   └─ dataset_ref: "../datasets/ds-660e8400..."              │
│                                                              │
│ Output:                                                      │
│   • project.dataset_ref updated                             │
│   • state: "active"                                         │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│ STEP 5: Iterate Sentences (Lazy, Chunked)                   │
│ GET /api/v1/datasets/{id}/chunk?offset=0&limit=100          │
│                                                              │
│ Flow (Python Client):                                        │
│   for sentence in project.dataset.sentences():              │
│       # Fetches 100 sentences at a time                     │
│       # Memory efficient (handles 100K+ sentences)          │
│                                                              │
│ API Calls:                                                   │
│   • GET /chunk?offset=0&limit=100   → sentences 0-99        │
│   • GET /chunk?offset=100&limit=100 → sentences 100-199     │
│   • ... (continues until all fetched)                       │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│ STEP 6: Annotate Sentences (Fluent API)                     │
│ POST /api/v1/projects/{id}/annotations/manual/draft         │
│                                                              │
│ Python Client (Rich Object Navigation):                      │
│   sentence = dataset.sentences()[0]                          │
│   draft = sentence.create_annotation("manual")               │
│   draft.add_entity(0, 4, "PER")      # John                 │
│        .add_entity(8, 13, "PER")     # Smith                │
│        .add_entity(28, 35, "MED")    # aspirin              │
│        .save()  # ← Active Record                           │
│                                                              │
│ Backend Storage:                                             │
│   projects/{id}/annotations/manual/draft.jsonl              │
│   ├─ {"_meta": {...}}                                       │
│   ├─ {"text": "John...", "entities": [[0,4,"PER"], ...]}   │
│   ├─ null  # Unannotated sentence                           │
│   └─ ...                                                     │
│                                                              │
│ API Payload:                                                 │
│   {                                                          │
│     "source": "manual",                                     │
│     "sentence_index": 0,                                    │
│     "entities": [                                           │
│       [0, 4, "PER"],                                        │
│       [8, 13, "PER"],                                       │
│       [28, 35, "MED"]                                       │
│     ]                                                        │
│   }                                                          │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│ STEP 7: Finalize Annotations (draft → v1 immutable)         │
│ POST /api/v1/projects/{id}/annotations/manual/finalize      │
│                                                              │
│ Backend Operation:                                           │
│   • Rename: draft.jsonl → v1.jsonl                          │
│   • Update manifest.json (latest = v1)                      │
│   • State: mutable → immutable                              │
│                                                              │
│ Storage After Finalize:                                      │
│   projects/{id}/annotations/                                │
│   ├─ manifest.json  # {latest: "v1", ...}                   │
│   └─ manual/                                                │
│       ├─ v1.jsonl   # ← Finalized (immutable)               │
│       └─ draft.jsonl (deleted)                              │
│                                                              │
│ Output:                                                      │
│   • version: "v1"                                           │
│   • state: "finalized"                                      │
│   • created: "2024-12-17T10:45:00Z"                         │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│ STEP 8: Export to SpaCy Format                              │
│ GET /api/v1/projects/{id}/export/spacy                      │
│                                                              │
│ Output Format (SpaCy v3 JSON):                              │
│   {                                                          │
│     "labels": ["PER", "MED", "COND", "DATE"],               │
│     "examples": [                                           │
│       {                                                      │
│         "text": "Patient John Smith...",                    │
│         "entities": [[8, 18, "PER"], [28, 35, "MED"]]       │
│       }                                                      │
│     ]                                                        │
│   }                                                          │
│                                                              │
│ Use Case:                                                    │
│   • Train spaCy NER model                                   │
│   • Import to Label Studio                                  │
│   • Share training data                                     │
└─────────────────────────────────────────────────────────────┘
```

---

## Python Client Code (Complete Example)

```python
from care.ner.client import NERClient

# Configuration
base_url = "http://localhost:8080"
sentences_file = "examples/data/medical_corpus.txt"

# Context manager (auto-cleanup)
with NERClient(base_url) as client:
    
    # ============================================================
    # STEP 1: Create project with entity classes
    # ============================================================
    project = client.create_project(
        name="medical-ner-demo",
        entity_classes=[
            {
                "code": "PER",
                "label": "Person",
                "color": "#FF5733",
                "description": "Patient names, doctor names"
            },
            {
                "code": "MED",
                "label": "Medication",
                "color": "#33A1FF",
                "description": "Drug names, treatments"
            },
            {
                "code": "COND",
                "label": "Condition",
                "color": "#FF33F5",
                "description": "Diseases, symptoms"
            },
            {
                "code": "DATE",
                "label": "Date",
                "color": "#33FF57",
                "description": "Dates, time references"
            }
        ]
    )
    print(f"✓ Project created: {project.id}")
    
    # ============================================================
    # STEP 2: Create dataset
    # ============================================================
    dataset = client.create_dataset(
        name="medical-corpus-2024",
        description="Medical records for NER training"
    )
    print(f"✓ Dataset created: {dataset.id}")
    
    # ============================================================
    # STEP 3: Upload sentences from .txt file
    # ============================================================
    with open(sentences_file, "r", encoding="utf-8") as f:
        sentences = [line.strip() for line in f if line.strip()]
    
    dataset.upload_sentences(sentences)
    print(f"✓ Uploaded {len(sentences)} sentences")
    
    # ============================================================
    # STEP 4: Link dataset to project
    # ============================================================
    project.link_dataset(dataset.id)
    print(f"✓ Dataset linked to project")
    
    # ============================================================
    # STEP 5-6: Annotate sentences (Rich Object Navigation)
    # ============================================================
    # Get project's dataset (uses dataset_ref - no param needed!)
    project_dataset = project.get_dataset()
    
    # Lazy iteration (memory efficient)
    for sentence in project_dataset.sentences():
        print(f"\nSentence {sentence.index}: {sentence.text}")
        
        # Get or create annotation draft
        draft = sentence.get_annotation("manual")
        if not draft:
            draft = sentence.create_annotation("manual")
        
        # TODO: Replace with real NER (spaCy, transformers, etc.)
        # For demo, detect simple patterns:
        text = sentence.text.lower()
        
        if "aspirin" in text:
            start = text.index("aspirin")
            draft.add_entity(start, start + 7, "MED")
        
        if "diabetes" in text:
            start = text.index("diabetes")
            draft.add_entity(start, start + 8, "COND")
        
        # Fluent API with method chaining:
        # draft.add_entity(0, 4, "PER") \
        #      .add_entity(14, 19, "MED") \
        #      .save()
        
        # Active Record - object saves itself
        draft.save()
    
    # ============================================================
    # STEP 7: Finalize annotations (draft → v1 immutable)
    # ============================================================
    project.finalize_annotations(source="manual")
    print(f"✓ Annotations finalized to v1")
    
    # ============================================================
    # STEP 8: Export to SpaCy format
    # ============================================================
    spacy_data = project.export_spacy()
    
    import json
    output_file = f"exports/{project.name}-spacy.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(spacy_data, f, indent=2, ensure_ascii=False)
    
    print(f"✓ Exported to: {output_file}")
    print(f"  Examples: {len(spacy_data['examples'])}")
    print(f"  Labels: {spacy_data['labels']}")
```

---

## Backend API Calls (Detailed)

### 1. Create Project

```http
POST /api/v1/projects
Content-Type: application/json

{
  "name": "medical-ner-demo",
  "entity_classes": [
    {"code": "PER", "label": "Person", "color": "#FF5733"},
    {"code": "MED", "label": "Medication", "color": "#33A1FF"}
  ]
}

→ 201 Created
{
  "id": "proj-550e8400-e29b-41d4-a716-446655440000",
  "name": "medical-ner-demo",
  "state": "draft",
  "dataset_ref": null
}
```

### 2. Create Dataset

```http
POST /api/v1/datasets
Content-Type: application/json

{
  "name": "medical-corpus-2024"
}

→ 201 Created
{
  "id": "ds-660e8400-e29b-41d4-a716-446655440111",
  "name": "medical-corpus-2024",
  "state": "mutable",
  "lines_count": 0
}
```

### 3. Upload Sentences

```http
POST /api/v1/datasets/ds-660e8400.../upload
Content-Type: application/json

{
  "sentences": [
    "Patient John Smith was prescribed aspirin.",
    "Diabetes diagnosis confirmed."
  ]
}

→ 200 OK
{
  "lines_added": 2,
  "lines_count": 2
}
```

### 4. Link Dataset to Project

```http
PATCH /api/v1/projects/proj-550e8400...
Content-Type: application/json

{
  "dataset_ref": "ds-660e8400-e29b-41d4-a716-446655440111",
  "state": "active"
}

→ 200 OK
{
  "id": "proj-550e8400...",
  "dataset_ref": "ds-660e8400...",
  "state": "active"
}
```

### 5. Get Sentences Chunk (Lazy Iteration)

```http
GET /api/v1/datasets/ds-660e8400.../chunk?offset=0&limit=100

→ 200 OK
{
  "sentences": [
    {"index": 0, "text": "Patient John Smith was prescribed aspirin."},
    {"index": 1, "text": "Diabetes diagnosis confirmed."}
  ],
  "has_more": false,
  "total": 2
}
```

### 6. Save Annotation

```http
POST /api/v1/projects/proj-550e8400.../annotations/manual/draft
Content-Type: application/json

{
  "source": "manual",
  "sentence_index": 0,
  "entities": [
    [8, 18, "PER"],    # John Smith
    [33, 40, "MED"]    # aspirin
  ]
}

→ 201 Created
```

### 7. Finalize Annotations

```http
POST /api/v1/projects/proj-550e8400.../annotations/manual/finalize

→ 200 OK
{
  "version": "v1",
  "state": "finalized",
  "created": "2024-12-17T10:45:00Z"
}
```

### 8. Export SpaCy Format

```http
GET /api/v1/projects/proj-550e8400.../export/spacy

→ 200 OK
{
  "labels": ["PER", "MED", "COND", "DATE"],
  "examples": [
    {
      "text": "Patient John Smith was prescribed aspirin.",
      "entities": [[8, 18, "PER"], [33, 40, "MED"]]
    }
  ]
}
```

---

## File Structure (Backend Storage)

After completing the workflow, backend storage looks like:

```
storage/
├── projects/
│   └── proj-550e8400.../
│       ├── project.json           # Project metadata + entity classes
│       ├── dataset_ref.json       # → ../datasets/ds-660e8400...
│       └── annotations/
│           ├── manifest.json      # {latest: "v1", ...}
│           └── manual/
│               └── v1.jsonl       # Finalized annotations (immutable)
│
└── datasets/
    └── ds-660e8400.../
        ├── metadata.json          # {id, name, state, lines_count}
        └── sentences.txt          # UTF-8, 1 sentence per line
```

---

## Key Concepts

### Rich Object Navigation (ADR-004)

Navigate through domain relationships:

```python
# ✅ Rich objects (fluent, type-safe)
project = client.get_project("proj-123")
dataset = project.get_dataset()  # Uses dataset_ref (no param!)
for sentence in dataset.sentences():
    draft = sentence.create_annotation("manual")
    draft.save()

# ❌ Primitive obsession (IDs everywhere)
for sentence in client.sentences(project_id, dataset_id):
    draft = client.create_annotation(sentence, source, project_id)
    client.save_annotation(draft, project_id)
```

**Benefits:**
- Context embedded (no redundant parameters)
- Type-safe navigation
- Reflects domain relationships
- Self-documenting code

### Active Record Pattern (ADR-005)

Objects persist themselves:

```python
# ✅ Active Record (fluent, self-documenting)
draft.add_entity(0, 4, "PER")
draft.save()  # Object saves itself

# ❌ External persistence (breaks fluent API)
client.save_annotation(draft)  # Client handles saving
```

### Lazy Iterator (Memory Efficient)

Fetches sentences in chunks:

```python
# ✅ Lazy (memory efficient - handles 100K sentences)
for sentence in dataset.sentences():  # Fetches 100 at a time
    ...

# ❌ Eager (loads all in memory)
sentences = client.fetch_all_sentences(dataset_id)  # OOM risk
```

---

## Running the Example

### Prerequisites

1. **Backend API running:**
   ```bash
   # Start backend server (Go)
   cd backend && go run main.go
   ```

2. **Environment variables:**
   ```bash
   # Create .env file
   cp .env.example .env
   
   # Edit .env
   NER_API_BASE_URL=http://localhost:8080
   SENTENCES_FILE=examples/data/medical_corpus.txt
   ```

3. **Sample data:**
   ```bash
   # Use provided sample or create your own
   cat examples/data/medical_corpus.txt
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
✓ Project created: proj-550e8400-e29b-41d4-a716-446655440000
  Name: medical-ner-demo
  Entity classes: 4
  State: draft

============================================================
STEP 2: Creating dataset...
============================================================
✓ Dataset created: ds-660e8400-e29b-41d4-a716-446655440111
  Name: medical-corpus-2024
  State: mutable

... (continues with all 8 steps)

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

## Troubleshooting

### Connection refused
```
❌ APIError: Connection refused
```
**Solution:** Start backend API first (`go run main.go`)

### File not found
```
❌ FileNotFoundError: examples/data/medical_corpus.txt
```
**Solution:** Create sample data or update `SENTENCES_FILE` in `.env`

### Invalid entity span
```
❌ ValidationError: end must be greater than start
```
**Solution:** Check entity boundaries match text offsets correctly

---

## Next Steps

After completing this workflow:

1. **Integrate real NER:**
   - Replace mock entity detection with spaCy, transformers, or rule-based NER
   - See `main.py` for annotation loop structure

2. **Import ML suggestions:**
   - Run inference externally (spaCy, HuggingFace)
   - Import results via POST `/annotations/import`

3. **Build frontend:**
   - Use this API to build annotation UI
   - Display sentences, entity highlights, edit tools

4. **Iterate versions:**
   - Create v2, v3 annotations (multi-source)
   - Compare manual vs ML suggestions

---

## Related Documentation

- **[examples/create_project_workflow.py](../examples/create_project_workflow.py)** - Complete working code
- **[examples/README.md](../examples/README.md)** - Examples overview
- **[API Endpoints.md](../API Endpoints.md)** - Full API specification
- **[ARCHITECTURE.md](../care/ner/client/ARCHITECTURE.md)** - Design patterns
- **[ADR-004](../docs/adrs/python-client/004-rich-object-navigation.md)** - Rich Object Navigation
- **[ADR-005](../docs/adrs/python-client/005-active-record-pattern.md)** - Active Record Pattern

---

**Last Updated:** 2025-12-17
**Status:** Production-ready (Python 3.10+)
