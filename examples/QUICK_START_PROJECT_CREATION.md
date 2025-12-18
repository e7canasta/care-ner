# Quick Start: Project Creation Workflow

**⚡ Get started in 5 minutes**

---

## What You'll Do

Create a complete NER annotation project from scratch:
1. ✅ Create project with entity classes
2. ✅ Upload sentences from `.txt` file
3. ✅ Annotate sentences (fluent API)
4. ✅ Export to SpaCy format

---

## Prerequisites

```bash
# 1. Install dependencies
pip install -e .

# 2. Start backend API (another terminal)
cd backend && go run main.go

# 3. Check backend is running
curl http://localhost:8080/health
```

---

## Run the Example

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

============================================================
STEP 2: Creating dataset...
============================================================
✓ Dataset created: ds-660e8400...
  Name: medical-corpus-2024

============================================================
STEP 3: Uploading sentences from file...
============================================================
  Reading: examples/data/medical_corpus.txt
  Sentences found: 10
✓ Sentences uploaded: 10

... (continues with steps 4-8)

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

## What Just Happened?

### Visual Flow

```
YOU                    PYTHON CLIENT                 BACKEND API
│                             │                            │
├─ Run script               │                            │
│  python examples/...      │                            │
│                             │                            │
├──────────────────────────► │                            │
│  1. Create project         │                            │
│                            ├──────────────────────────► │
│                            │  POST /api/v1/projects     │
│                            │  {name, entity_classes}    │
│                            │ ◄────────────────────────┤
│                            │  201 {id, state: draft}    │
│                             │                            │
├──────────────────────────► │                            │
│  2. Create dataset         │                            │
│                            ├──────────────────────────► │
│                            │  POST /api/v1/datasets     │
│                            │  {name}                    │
│                            │ ◄────────────────────────┤
│                            │  201 {id, lines_count: 0}  │
│                             │                            │
├──────────────────────────► │                            │
│  3. Upload sentences       │                            │
│     (from .txt file)       │                            │
│                            ├──────────────────────────► │
│                            │  POST /datasets/{id}/upload│
│                            │  {sentences: [...]}        │
│                            │ ◄────────────────────────┤
│                            │  200 {lines_added: 10}     │
│                             │                            │
├──────────────────────────► │                            │
│  4. Link dataset           │                            │
│                            ├──────────────────────────► │
│                            │  PATCH /projects/{id}      │
│                            │  {dataset_ref}             │
│                            │ ◄────────────────────────┤
│                            │  200 {dataset_ref set}     │
│                             │                            │
├──────────────────────────► │                            │
│  5-6. Annotate sentences   │                            │
│     (loop over 10)         │                            │
│                            ├─ GET /datasets/{id}/chunk ►│
│                            │ ◄ 200 {sentences: [...]} ─┤
│                            │                            │
│                            ├─ POST /annotations/...    ►│
│                            │   {entities: [...]}        │
│                            │ ◄ 201 Created ─────────────┤
│                            │   (repeat 10x)             │
│                             │                            │
├──────────────────────────► │                            │
│  7. Finalize (draft → v1)  │                            │
│                            ├──────────────────────────► │
│                            │  POST /annotations/finalize│
│                            │ ◄────────────────────────┤
│                            │  200 {version: v1}         │
│                             │                            │
├──────────────────────────► │                            │
│  8. Export to SpaCy        │                            │
│                            ├──────────────────────────► │
│                            │  GET /export/spacy         │
│                            │ ◄────────────────────────┤
│                            │  200 {examples: [...]}     │
│ ◄──────────────────────────┤                            │
│  File saved:               │                            │
│  exports/...-spacy.json    │                            │
```

---

## The Code (Simplified)

```python
from care.ner.client import NERClient

with NERClient("http://localhost:8080") as client:
    # Create project + dataset
    project = client.create_project(name="medical-ner", entity_classes=[...])
    dataset = client.create_dataset(name="corpus-2024")
    
    # Upload sentences
    with open("data/corpus.txt") as f:
        sentences = [line.strip() for line in f if line.strip()]
    dataset.upload_sentences(sentences)
    
    # Link dataset to project
    project.link_dataset(dataset.id)
    
    # Annotate (rich navigation)
    for sentence in project.dataset.sentences():
        draft = sentence.create_annotation("manual")
        draft.add_entity(0, 4, "PER").save()
    
    # Finalize + export
    project.finalize_annotations(source="manual")
    spacy_data = project.export_spacy()
```

**See full code:** [create_project_workflow.py](create_project_workflow.py)

---

## Key Features Demonstrated

### 1. Fluent API (Rich Object Navigation)

```python
# Navigate through domain objects (no IDs everywhere!)
project.dataset.sentences()  # Project → Dataset → Sentences
```

**Benefits:**
- Type-safe, IDE autocomplete
- Context embedded
- Reflects domain relationships

---

### 2. Active Record Pattern

```python
# Objects persist themselves
draft.add_entity(0, 4, "PER").save()  # Fluent, self-documenting
```

**Benefits:**
- Method chaining
- Self-documenting code
- Objects encapsulate persistence

---

### 3. Lazy Iterator (Memory Efficient)

```python
# Fetches 100 sentences at a time (not all at once)
for sentence in dataset.sentences():  # Lazy, chunked
    ...
```

**Benefits:**
- Handles 100K+ sentences
- Memory efficient
- Generator pattern

---

## Files Created by Script

```
exports/
└── medical-ner-demo-spacy.json    # SpaCy training data

# On backend (storage):
projects/
└── proj-550e8400.../
    ├── project.json               # Project metadata
    └── annotations/
        └── manual/v1.jsonl        # Finalized annotations

datasets/
└── ds-660e8400.../
    └── sentences.txt              # 10 sentences
```

---

## Next Steps

### 1. Customize Entity Classes

Edit `create_project_workflow.py`:

```python
entity_classes=[
    {"code": "PERSON", "label": "Person", "color": "#FF5733"},
    {"code": "ORG", "label": "Organization", "color": "#33A1FF"},
    {"code": "LOC", "label": "Location", "color": "#33FF57"},
    # Add your own!
]
```

---

### 2. Use Your Own Sentences

Create your own corpus:

```bash
cat > my_corpus.txt << EOF
First sentence here.
Second sentence here.
Third sentence here.
EOF
```

Update `.env`:
```bash
SENTENCES_FILE=my_corpus.txt
```

---

### 3. Integrate Real NER

Replace mock entity detection with spaCy:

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

Or use Transformers:

```python
from transformers import pipeline

ner = pipeline("ner", model="dslim/bert-base-NER")

for sentence in dataset.sentences():
    entities = ner(sentence.text)
    draft = sentence.create_annotation("ml-suggest")
    
    for ent in entities:
        draft.add_entity(ent['start'], ent['end'], ent['entity'])
    
    draft.save()
```

---

## Troubleshooting

### Backend not running

```
❌ APIError: Connection refused
```

**Solution:**
```bash
# Start backend server
cd backend && go run main.go

# Check health
curl http://localhost:8080/health
```

---

### File not found

```
❌ FileNotFoundError: examples/data/medical_corpus.txt
```

**Solution:**
```bash
# Use provided sample
ls examples/data/medical_corpus.txt

# Or create your own
echo "Sample sentence." > my_corpus.txt
export SENTENCES_FILE=my_corpus.txt
```

---

### Invalid entity span

```
❌ ValidationError: end must be greater than start
```

**Solution:** Check entity boundaries match text offsets:

```python
text = "John works at Apple"
#       0123456789...

draft.add_entity(0, 4, "PER")    # ✅ "John"
draft.add_entity(14, 19, "ORG")  # ✅ "Apple"
draft.add_entity(4, 4, "X")      # ❌ end == start (invalid)
```

---

## More Resources

### Documentation
- **[README.md](README.md)** - Examples overview
- **[../docs/USER_JOURNEY_PROJECT_CREATION.md](../docs/USER_JOURNEY_PROJECT_CREATION.md)** - Detailed guide
- **[../ARCHITECTURE.md](../care/ner/client/ARCHITECTURE.md)** - Design patterns

### Code
- **[create_project_workflow.py](create_project_workflow.py)** - Complete example (250 lines)
- **[../main.py](../main.py)** - Basic annotation example

### API
- **[../API Endpoints.md](../API Endpoints.md)** - Complete API spec

---

## Summary

✅ **8 steps** - Complete workflow from creation to export  
✅ **10 sentences** - Sample medical corpus included  
✅ **4 entity classes** - PER, MED, COND, DATE  
✅ **Fluent API** - Rich object navigation, method chaining  
✅ **Production-ready** - Error handling, logging, validation  

**Time to run:** ~5 seconds  
**Lines of code:** ~250 (with comments)  
**Output:** SpaCy JSON training data

---

**Ready?** Run `python examples/create_project_workflow.py` 🚀
