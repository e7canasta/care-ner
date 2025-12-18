# NER Client Examples

Examples demonstrating the Python client for the NER Annotation API.

---

## Examples Overview

### 1. **create_project_workflow.py** - Complete Lifecycle (NEW)

Full project creation and annotation workflow from scratch:

```bash
python examples/create_project_workflow.py
```

**User Journey:**
1. ✅ Create project with entity classes (`PER`, `MED`, `COND`, `DATE`)
2. ✅ Create dataset
3. ✅ Upload sentences from `.txt` file (1 line = 1 sentence)
4. ✅ Link dataset to project
5. ✅ Annotate sentences (fluent API with rich object navigation)
6. ✅ Finalize annotations (draft → v1 immutable)
7. ✅ Export to SpaCy JSON format

**Demonstrates:**
- POST operations (create project, dataset, upload)
- Rich object navigation (`project.get_dataset()`)
- Lazy iteration (`dataset.sentences()`)
- Active Record pattern (`draft.save()`)
- Complete annotation lifecycle

**Sample Data:**
- Uses `data/medical_corpus.txt` (10 medical sentences)
- Entity classes: Person, Medication, Condition, Date
- Output: `exports/{project-name}-spacy.json`

---

### 2. **Basic Annotation** (from main.py)

Annotation workflow with existing project/dataset:

```bash
python main.py
```

**User Journey:**
1. Get existing project (by ID)
2. Get project's dataset (rich navigation)
3. Iterate sentences (lazy, chunked)
4. Get or create annotation draft
5. Add entities (fluent API)
6. Save annotation (Active Record)

**Configuration:**
- Set `NER_API_BASE_URL` and `NER_PROJECT_ID` in `.env`
- Requires existing project + dataset

---

## Setup

### 1. Environment Variables

Create `.env` file in project root:

```bash
# API Configuration
NER_API_BASE_URL=http://localhost:8080

# For basic annotation example (main.py)
NER_PROJECT_ID=your-project-id-here

# For project creation example (optional - has defaults)
SENTENCES_FILE=examples/data/medical_corpus.txt
```

### 2. Sample Data

Sample corpus provided in `examples/data/medical_corpus.txt`:
- 10 medical sentences
- UTF-8 encoded
- 1 sentence per line

**Create your own:**

```bash
cat > examples/data/my_corpus.txt << EOF
First sentence here.
Second sentence here.
Third sentence here.
EOF
```

**Format requirements:**
- UTF-8 encoding
- 1 sentence per line
- Empty lines ignored
- No line numbers (just text)

---

## Usage Patterns

### Pattern 1: Create Project + Upload Dataset (from scratch)

```python
from care.ner.client import NERClient

with NERClient("http://localhost:8080") as client:
    # Create project
    project = client.create_project(
        name="medical-ner",
        entity_classes=[
            {"code": "PER", "label": "Person", "color": "#FF5733"},
            {"code": "MED", "label": "Medication", "color": "#33A1FF"}
        ]
    )
    
    # Create dataset
    dataset = client.create_dataset(name="corpus-2024")
    
    # Upload sentences from file
    with open("data/corpus.txt", "r") as f:
        sentences = [line.strip() for line in f if line.strip()]
    dataset.upload_sentences(sentences)
    
    # Link dataset to project
    project.link_dataset(dataset.id)
    
    # Now annotate (rich navigation)
    for sentence in project.dataset.sentences():
        draft = sentence.create_annotation("manual")
        draft.add_entity(0, 4, "PER").save()
```

### Pattern 2: Annotate Existing Project (fluent API)

```python
from care.ner.client import NERClient

with NERClient("http://localhost:8080") as client:
    # Rich object navigation (no IDs everywhere!)
    project = client.get_project("proj-123")
    dataset = project.get_dataset()  # Uses dataset_ref (no param!)
    
    # Lazy iteration (memory efficient)
    for sentence in dataset.sentences():
        # Get or create
        draft = sentence.get_annotation("manual")
        if not draft:
            draft = sentence.create_annotation("manual")
        
        # Fluent API (method chaining)
        draft.add_entity(0, 4, "PER") \
             .add_entity(14, 19, "ORG") \
             .save()  # Active Record
```

### Pattern 3: Finalize and Export

```python
from care.ner.client import NERClient

with NERClient("http://localhost:8080") as client:
    project = client.get_project("proj-123")
    
    # Finalize annotations (draft → v1 immutable)
    project.finalize_annotations(source="manual")
    
    # Export to SpaCy format
    spacy_data = project.export_spacy()
    
    # Save to file
    import json
    with open("training_data.json", "w") as f:
        json.dump(spacy_data, f, indent=2)
```

---

## File Structure

```
examples/
├── README.md                      # This file
├── create_project_workflow.py    # Complete lifecycle example (NEW)
├── data/
│   ├── medical_corpus.txt         # Sample sentences (medical domain)
│   └── .gitkeep
└── exports/                       # Generated exports (gitignored)
    └── medical-ner-demo-spacy.json
```

---

## API Endpoints Used

The examples demonstrate these backend endpoints:

```
# Project lifecycle
POST   /api/v1/projects              # Create project
GET    /api/v1/projects/{id}         # Get project
PATCH  /api/v1/projects/{id}         # Link dataset, update state

# Dataset lifecycle
POST   /api/v1/datasets              # Create dataset
GET    /api/v1/datasets/{id}         # Get dataset
POST   /api/v1/datasets/{id}/upload  # Upload sentences
GET    /api/v1/datasets/{id}/chunk   # Get sentences chunk

# Annotation lifecycle
GET    /api/v1/projects/{id}/annotations/manual/draft      # Get draft
POST   /api/v1/projects/{id}/annotations/manual/draft      # Save annotation
POST   /api/v1/projects/{id}/annotations/manual/finalize   # Finalize (draft → v1)

# Export
GET    /api/v1/projects/{id}/export/spacy                  # SpaCy JSON format
```

---

## Troubleshooting

### Backend not running
```
❌ API Error: Connection refused
```
**Solution:** Start the backend API server first:
```bash
# Backend (Go)
cd backend && go run main.go
```

### Missing environment variables
```
❌ ValueError: NER_PROJECT_ID must be defined
```
**Solution:** Create `.env` file with required variables (see Setup above).

### File not found
```
❌ FileNotFoundError: Sentences file not found
```
**Solution:** Create sample data file or update `SENTENCES_FILE` in `.env`:
```bash
mkdir -p examples/data
echo "Sample sentence." > examples/data/corpus.txt
```

### Invalid entity span
```
❌ ValidationError: end must be greater than start
```
**Solution:** Check entity boundaries (start, end) match text offsets correctly.

---

## Architecture Notes

**Rich Object Navigation** (ADR-004):
- Navigate through domain objects: `Project → Dataset → Sentence → AnnotationDraft`
- Context embedded (no redundant IDs)
- Type-safe, fluent API

**Active Record Pattern** (ADR-005):
- Objects persist themselves: `draft.save()`
- Self-documenting, fluent
- Client embedded (injected)

**Lazy Iterator** (ADR-003):
- Fetches sentences in chunks (default: 100)
- Memory efficient (handles 100K+ sentences)
- Generator pattern (`yield`)

**Bridge Pattern** (ADR-002):
- Domain speaks business: `save()`, `get()`, `create()`
- Client translates: business → HTTP
- Portable: HTTP, MCP, file, socket (change adapter only)

See `care/ner/client/ARCHITECTURE.md` for detailed design.

---

## Related Documentation

- **[ARCHITECTURE.md](../care/ner/client/ARCHITECTURE.md)** - Design patterns, flow diagrams
- **[CLAUDE.md](../care/ner/client/CLAUDE.md)** - Agent-native guide
- **[ADRs](../docs/adrs/python-client/)** - Architectural decisions
- **[API Endpoints.md](../API Endpoints.md)** - Backend API spec

---

**Last Updated:** 2025-12-17
**Status:** Production-ready (Python 3.10+)
