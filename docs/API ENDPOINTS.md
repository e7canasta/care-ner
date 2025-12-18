API Endpoints (Proposed)
## API Endpoints (Proposed)

### Projects

#### Create Project
```http
POST /api/v1/projects
Content-Type: application/json

{
  "name": "medical-ner-demo",
  "description": "Medical NER annotation project",
  "entity_classes": [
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
    }
  ]
}

Response 201 Created:
{
  "id": "proj-550e8400-e29b-41d4-a716-446655440000",
  "name": "medical-ner-demo",
  "description": "Medical NER annotation project",
  "state": "draft",
  "entity_classes": [...],
  "dataset_ref": null,
  "created": "2024-12-17T10:30:00Z"
}
```

#### Get Project
```http
GET /api/v1/projects/{id}

Response 200 OK:
{
  "id": "proj-550e8400-e29b-41d4-a716-446655440000",
  "name": "medical-ner-demo",
  "state": "active",
  "entity_classes": [...],
  "dataset_ref": "ds-660e8400-e29b-41d4-a716-446655440111",
  "created": "2024-12-17T10:30:00Z"
}
```

#### List Projects
```http
GET /api/v1/projects

Response 200 OK:
{
  "projects": [
    {
      "id": "proj-550e8400-e29b-41d4-a716-446655440000",
      "name": "medical-ner-demo",
      "state": "active",
      "created": "2024-12-17T10:30:00Z"
    }
  ],
  "total": 1
}
```

#### Update Project (Link Dataset, Change State)
```http
PATCH /api/v1/projects/{id}
Content-Type: application/json

{
  "dataset_ref": "ds-660e8400-e29b-41d4-a716-446655440111",
  "state": "active"
}

Response 200 OK:
{
  "id": "proj-550e8400-e29b-41d4-a716-446655440000",
  "dataset_ref": "ds-660e8400-e29b-41d4-a716-446655440111",
  "state": "active"
}
```

#### Delete Project (Archive)
```http
DELETE /api/v1/projects/{id}

Response 204 No Content
```

---

### Datasets

#### Create Dataset
```http
POST /api/v1/datasets
Content-Type: application/json

{
  "name": "medical-corpus-2024",
  "description": "Medical records corpus for NER training"
}

Response 201 Created:
{
  "id": "ds-660e8400-e29b-41d4-a716-446655440111",
  "name": "medical-corpus-2024",
  "description": "Medical records corpus for NER training",
  "state": "mutable",
  "lines_count": 0,
  "created": "2024-12-17T10:31:00Z"
}
```

#### Upload Sentences (Bulk - Multi-format)

**Option 1: Raw Text (text/plain) - RECOMMENDED**

```http
POST /api/v1/datasets/{id}/upload
Content-Type: text/plain

Patient John Smith was prescribed aspirin for chronic pain.
Diabetes mellitus type 2 diagnosis confirmed on December 15.
Dr. Sarah Johnson recommended metformin 500mg twice daily.

Response 200 OK:
{
  "dataset_id": "ds-660e8400-e29b-41d4-a716-446655440111",
  "lines_added": 3,
  "lines_count": 3
}
```

**Benefits:**
- ✅ Simpler (no JSON encoding)
- ✅ Portable (Unix text streams: `cat corpus.txt | curl ...`)
- ✅ Less overhead
- ✅ Direct from file

---

**Option 2: JSON Array (application/json)**

```http
POST /api/v1/datasets/{id}/upload
Content-Type: application/json

{
  "sentences": [
    "Patient John Smith was prescribed aspirin for chronic pain.",
    "Diabetes mellitus type 2 diagnosis confirmed on December 15.",
    "Dr. Sarah Johnson recommended metformin 500mg twice daily."
  ]
}

Response 200 OK:
{
  "dataset_id": "ds-660e8400-e29b-41d4-a716-446655440111",
  "lines_added": 3,
  "lines_count": 3
}
```

**Benefits:**
- ✅ Structured (future: metadata per sentence)
- ✅ Standard REST API format
- ✅ Easy to parse

---

**Backend Implementation:**

Backend auto-detects format via `Content-Type` header:
- `text/plain` → Split by newline (`\n`)
- `application/json` → Parse JSON array

Backend stores in `datasets/{id}/sentences.txt` (1 line = 1 sentence, UTF-8).

---

**Python Client Examples:**

```python
from care.ner.client import NERClient

with NERClient("http://localhost:8080") as client:
    dataset = client.create_dataset(name="corpus")
    
    # Option 1: From file (auto-detect format)
    dataset.upload_from_file("corpus.txt")   # → text/plain
    dataset.upload_from_file("corpus.json")  # → application/json
    
    # Option 2: From list (backwards compatible)
    sentences = ["Sent 1.", "Sent 2."]
    dataset.upload_sentences(sentences)  # → application/json
```

**curl Examples:**

```bash
# Upload text file
curl -X POST \
  -H "Content-Type: text/plain" \
  --data-binary @corpus.txt \
  http://localhost:8080/api/v1/datasets/{id}/upload

# Upload JSON
curl -X POST \
  -H "Content-Type: application/json" \
  -d '{"sentences": ["Sent 1", "Sent 2"]}' \
  http://localhost:8080/api/v1/datasets/{id}/upload
```

#### Get Dataset
```http
GET /api/v1/datasets/{id}

Response 200 OK:
{
  "id": "ds-660e8400-e29b-41d4-a716-446655440111",
  "name": "medical-corpus-2024",
  "state": "mutable",
  "lines_count": 3,
  "created": "2024-12-17T10:31:00Z"
}
```

#### Get Sentences Chunk (Paginated)
```http
GET /api/v1/datasets/{id}/chunk?offset=0&limit=100

Response 200 OK:
{
  "dataset_id": "ds-660e8400-e29b-41d4-a716-446655440111",
  "offset": 0,
  "limit": 100,
  "sentences": [
    {"index": 0, "text": "Patient John Smith was prescribed aspirin for chronic pain."},
    {"index": 1, "text": "Diabetes mellitus type 2 diagnosis confirmed on December 15."},
    {"index": 2, "text": "Dr. Sarah Johnson recommended metformin 500mg twice daily."}
  ],
  "has_more": false,
  "total": 3
}
```

#### Append Sentences (Incremental)
```http
POST /api/v1/datasets/{id}/sentences
Content-Type: application/json

{
  "sentences": [
    "Additional sentence here."
  ]
}

Response 200 OK:
{
  "lines_added": 1,
  "lines_count": 4
}
```

#### Freeze Dataset (Immutable)
```http
PATCH /api/v1/datasets/{id}
Content-Type: application/json

{
  "state": "frozen"
}

Response 200 OK:
{
  "id": "ds-660e8400-e29b-41d4-a716-446655440111",
  "state": "frozen"
}
```

#### List Datasets
```http
GET /api/v1/datasets

Response 200 OK:
{
  "datasets": [
    {
      "id": "ds-660e8400-e29b-41d4-a716-446655440111",
      "name": "medical-corpus-2024",
      "state": "frozen",
      "lines_count": 4
    }
  ],
  "total": 1
}
```

### Annotations (Manual)
```
GET    /api/v1/projects/{id}/annotations/manual/draft  # Get draft
POST   /api/v1/projects/{id}/annotations/manual/draft  # Save annotation (by line)
PATCH  /api/v1/projects/{id}/annotations/manual/draft  # Update annotation
POST   /api/v1/projects/{id}/annotations/manual/finalize  # draft → v1
GET    /api/v1/projects/{id}/annotations/manual/versions  # List versions
GET    /api/v1/projects/{id}/annotations/manual/v1        # Get specific version
```

### Annotations (ML Import)
```
POST   /api/v1/projects/{id}/annotations/import  # Import bulk (source, JSONL file)
```

### Export
```
GET    /api/v1/projects/{id}/export/spacy  # SpaCy JSON format
```

---

## Data Models (Agent-Native Summary)

### Project
```json
{
  "id": "uuid",
  "name": "medical-ner",
  "state": "draft|active|archived",
  "entity_classes": [
    {"code": "PER", "label": "Person", "color": "#FF5733", "state": "active|deprecated"}
  ],
  "dataset_ref": "../datasets/medical-corpus",
  "created": "ISO8601"
}
```

### Dataset
```json
{
  "id": "uuid",
  "name": "medical-corpus",
  "state": "mutable|frozen",
  "lines_count": 1000,
  "created": "ISO8601"
}
```

### Annotation (JSONL line)
```json
{
  "text": "John works at Apple",
  "entities": [[0, 4, "PER"], [14, 19, "ORG"]]
}
```

### Manifest
```json
{
  "sources": {
    "manual": {
      "versions": {"v1": {"path": "...", "state": "finalized", "created": "..."}},
      "latest": "v1",
      "draft": {"path": "...", "state": "draft"}
    }
  }
}
```

---

## Workflows

### Complete Project Creation + Annotation Workflow (NEW)
```
1. POST /api/v1/projects
   → Create project with entity classes
   → Returns: project_id, state=draft

2. POST /api/v1/datasets
   → Create dataset
   → Returns: dataset_id, lines_count=0

3. POST /api/v1/datasets/{id}/upload
   → Upload sentences from .txt file (1 line = 1 sentence)
   → Backend stores in datasets/{id}/sentences.txt
   → Returns: lines_added, lines_count

4. PATCH /api/v1/projects/{id}
   → Link dataset to project (dataset_ref)
   → Update state: draft → active
   → Returns: project with dataset_ref

5. GET /api/v1/datasets/{id}/chunk?offset=0&limit=100
   → Fetch sentences in chunks (lazy iteration)
   → Returns: sentences array with index + text

6. POST /api/v1/projects/{id}/annotations/manual/draft
   → Save annotation for each sentence
   → Payload: {source, sentence_index, entities: [[start, end, label]]}
   → Backend appends to annotations/manual/draft.jsonl

7. POST /api/v1/projects/{id}/annotations/manual/finalize
   → Finalize draft → v1 (immutable)
   → Backend moves draft.jsonl → v1.jsonl
   → Returns: version info

8. GET /api/v1/projects/{id}/export/spacy
   → Download SpaCy JSON format (training data)
   → Returns: {examples: [...], labels: [...]}
```

**Python Client Example:**
```python
from care.ner.client import NERClient

with NERClient("http://localhost:8080") as client:
    # 1. Create project
    project = client.create_project(
        name="medical-ner",
        entity_classes=[
            {"code": "PER", "label": "Person", "color": "#FF5733"},
            {"code": "MED", "label": "Medication", "color": "#33A1FF"}
        ]
    )
    
    # 2. Create dataset
    dataset = client.create_dataset(name="corpus-2024")
    
    # 3. Upload sentences
    with open("data/corpus.txt") as f:
        sentences = [line.strip() for line in f if line.strip()]
    dataset.upload_sentences(sentences)
    
    # 4. Link dataset to project
    project.link_dataset(dataset.id)
    
    # 5-6. Annotate (rich navigation + lazy iteration)
    for sentence in project.dataset.sentences():
        draft = sentence.create_annotation("manual")
        draft.add_entity(0, 4, "PER").save()
    
    # 7. Finalize
    project.finalize_annotations(source="manual")
    
    # 8. Export
    spacy_data = project.export_spacy()
```

See `examples/create_project_workflow.py` for complete working example.

### Import ML Suggestions Workflow
```
1. External: Run spaCy inference (generates results.jsonl)
2. POST /annotations/import (source=spacy, file=results.jsonl)
3. System: Stores as ml-suggest/spacy-v1.jsonl
4. User: Review suggestions in frontend
```

---

## Constraints (Business Rules)

1. **Entity Classes**: Append-only when Project = active (NO edit/delete)
2. **Sentences**: Append-only (NO edit/delete once added)
3. **Annotations**: Draft mutable, finalized immutable
4. **Versions**: Immutable once finalized (like Git tags)
5. **State Transitions**: Enforced (draft → active only if valid)

---

## Success Criteria (Foundation MVP)

✅ Create project with entity classes
✅ Append sentences to dataset
✅ Annotate sentences manually (draft workflow)
✅ Finalize version (draft → v1 immutable)
✅ Export to SpaCy JSON format
✅ Backup project (zip) + restore works
✅ Portable (relative paths, no symlinks)
