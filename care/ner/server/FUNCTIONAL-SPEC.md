# Functional Specification - NER Annotator API

**Version**: 1.0 (Foundation Phase)
**Scope**: Manual annotation, file-based storage, versioning

---

## What This System Does (Foundation MVP)

### 1. Project Management
- Create projects (name, entity classes)
- List projects
- Get project details
- Update project state (draft → active → archived)
- Add entity classes (append-only when active)

### 2. Dataset Management
- Create dataset (name, sentences)
- Append sentences to dataset
- List datasets
- Get dataset details
- Freeze dataset (mutable → frozen)

### 3. Manual Annotation Workflow
- Work on draft annotations (append/patch by record)
- Save annotation for sentence (by line index)
- Update annotation (before finalized)
- Finalize version (draft → v1.jsonl immutable)
- List annotation versions
- Get specific version

### 4. Multi-Source Annotation Support
- Manual source (human annotated)
- ML-suggest source (import bulk results)
- Consensus source (merge manual + ML)

### 5. Versioning
- Multiple versions per source (v1, v2, v3)
- Draft version (work in progress, 1 per source)
- Latest pointer (JSON metadata, NO symlink)

### 6. Export
- Export to SpaCy JSON format
- Sparse storage preserved (nulls for unannotated)

---

## What This System Does NOT Do (Out of Scope Foundation)

❌ ML inference generation (import results only)
❌ Bulk processing (we're bibliotecario, not worker)
❌ Evaluation metrics calculation (import metrics only)
❌ Database backend (file-based source of truth)
❌ Shared datasets across projects (r2.0)
❌ Tags, filtering, FiftyOne-style features (r2.0)

---

## API Endpoints (Proposed)

### Projects
```
POST   /api/v1/projects              # Create project
GET    /api/v1/projects              # List projects
GET    /api/v1/projects/{id}         # Get project
PATCH  /api/v1/projects/{id}         # Update state, add entity class
DELETE /api/v1/projects/{id}         # Soft delete (archive)
```

### Datasets
```
POST   /api/v1/datasets              # Create dataset
GET    /api/v1/datasets              # List datasets
GET    /api/v1/datasets/{id}         # Get dataset
POST   /api/v1/datasets/{id}/sentences  # Append sentences
PATCH  /api/v1/datasets/{id}         # Freeze dataset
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

### Create Project + Annotate Workflow
```
1. POST /projects (name, entity_classes)
2. POST /datasets (name, sentences)
3. Link dataset to project (project.json dataset_ref)
4. POST /annotations/manual/draft (save annotations by line)
5. POST /annotations/manual/finalize (draft → v1)
6. GET /export/spacy (download SpaCy JSON)
```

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

---

**Next**: Implement Go packages (bounded contexts).
