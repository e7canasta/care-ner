

## Bounded Contexts (Foundation Phase)

### Value Stream
```
[User/CLI/Frontend]
    ↓
[API Handlers (HTTP)]
    ↓
┌─────────────────────────────────────────┐
│  BOUNDED CONTEXTS                       │
├─────────────────────────────────────────┤
│  Project (Aggregate Root)               │
│      ↓                                  │
│  Annotation ← Manifest                  │
│      ↓                                  │
│  Dataset                                │
│      ↓                                  │
│  Storage (I/O Layer)                    │
└─────────────────────────────────────────┘
    ↓
[Filesystem (JSONL + JSON)]
```

---

## BC-1: Project (Aggregate Root)

**Pattern**: DDD Aggregate Root

**Responsibilities**:
- Owns entity classes (append-only, unique code)
- Owns annotations (via metadata pointers)
- References dataset (relative path)
- State management (draft → active → archived)
- Entry point (all access via Project)

**Anti-Responsibilities**:
- Does NOT store sentences content (Dataset BC)
- Does NOT store annotations content (Annotation BC)

**State Machine**:
```
draft → active → archived
  ↑________________|
  (reopen edge case)
```

**Structure**:
```
projects/{project-name}/
├── project.json          # Metadata + entity classes + state
├── dataset_ref.json      # Path to dataset (relative)
└── annotations/          # Dir (managed by Annotation BC)
```

**project.json**:
```json
{
  "name": "medical-ner",
  "state": "active",
  "created": "2025-01-15T10:00:00Z",
  "entity_classes": [
    {"code": "PER", "label": "Person", "color": "#FF5733", "state": "active"},
    {"code": "ORG", "label": "Organization", "color": "#33FF57", "state": "active"}
  ],
  "dataset_ref": "../datasets/medical-corpus"
}
```

---

## BC-2: Dataset (Sentences Corpus)

**Responsibilities**:
- Manages sentences (append-only, 1 line = 1 sentence)
- State: mutable → frozen

**Anti-Responsibilities**:
- Does NOT manage annotations (Annotation BC)

**State Machine**:
```
mutable → frozen
```

**Structure**:
```
datasets/{dataset-id}/
├── sentences.txt         # UTF-8, 1 sentence per line
└── metadata.json         # {id, name, state, created, lines_count}
```

**Location**: Global `datasets/` (enables future shared datasets)

**Constraints**:
- Append-only (NO edit/delete lines once added)
- Line numbers stable (annotations reference by line index)

---

## BC-3: Annotation (Versioned Storage)

**Responsibilities**:
- Stores versioned annotations (JSONL self-contained)
- Multi-source (manual, ml-suggest, consensus)
- State per version: draft → finalized

**Anti-Responsibilities**:
- Does NOT define entity classes (Project BC)
- Does NOT store sentences (Dataset BC)

**State Machine**:
```
draft → finalized (immutable)
```

**Structure**:
```
projects/{project-name}/annotations/
├── manifest.json         # Managed by Manifest BC
├── manual/
│   ├── draft.jsonl       # Work in progress (1 draft per source)
│   ├── v1.jsonl          # Finalized (immutable, like Git tag)
│   └── v2.jsonl
└── ml-suggest/
    └── spacy-v1.jsonl    # Imported bulk result
```

**JSONL Format** (self-contained):
```jsonl
{"_meta": {"source": "manual", "version": "v1", "created": "...", "entity_classes": [...]}}
{"text": "John works at Apple", "entities": [[0, 4, "PER"], [14, 19, "ORG"]]}
null
{"text": "...", "entities": [...]}
```

**Workflow (manual annotation)**:
1. Work in `manual/draft.jsonl` (append/patch records)
2. Finalize: `draft → v1.jsonl` (immutable)
3. Delete/archive `draft.jsonl`
4. Continue work in new `draft.jsonl → v2`

---

## BC-4: Manifest (Metadata Registry)

**Responsibilities**:
- Registry of sources/versions (JSON metadata)
- Relative paths (NO filesystem symlinks)
- Latest pointer (JSON field)

**Anti-Responsibilities**:
- Does NOT store annotation content (Annotation BC)

**Structure**:
```json
{
  "sources": {
    "manual": {
      "versions": {
        "v1": {
          "path": "annotations/manual/v1.jsonl",
          "state": "finalized",
          "created": "2025-01-15T10:00:00Z",
          "lines": 100
        }
      },
      "latest": "v1",
      "draft": {
        "path": "annotations/manual/draft.jsonl",
        "state": "draft"
      }
    }
  }
}
```

**NO Filesystem Symlinks**:
- Reason: Portability (backup zip + restore works), Windows compatibility
- Solution: JSON pointers with relative paths
- Pattern: DVC, MLflow (metadata JSON with URIs)

---

## BC-5: Storage (I/O Layer)

**Responsibilities**:
- Read/Write JSONL (atomic writes: temp + rename)
- Path resolution (base_path + relative)
- Backup-friendly (zip/unzip works)

**Anti-Responsibilities**:
- Does NOT validate business logic (Annotation BC)

**Dumb I/O**: Storage is dumb persistence, validation is business logic.

---

## State Machines (Strong Entities)

### 1. Project
```
draft → active → archived
```

**Constraints**:
- `draft`: Can add/edit entity classes
- `active`: Can only ADD entity classes (NO edit/delete)
- `archived`: Entity classes frozen (read-only)

---

### 2. Annotation Version
```
draft → finalized
```

**Constraints**:
- `draft`: Only 1 draft per source
- `finalized`: Immutable (create new version if changes needed)

---

### 3. Dataset
```
mutable → frozen
```

**Open Question**: Does Dataset freeze when Project → active?

---

### 4. Entity Class
```
active → deprecated
```

**Constraints**:
- `active`: Usable for new annotations
- `deprecated`: Soft delete (existing annotations valid, NO new usage)

---


## Domain Model Summary (Agent-Native)

**Entities** (mutable, identity):
- `Project` (aggregate root)
- `AnnotationVersion` (versioned collection)
- `Dataset` (sentences corpus)
- `Annotation` (single record)

**Value Objects** (immutable):
- `EntityClass` (code + label + color)
- `Version` (v1, v2, draft)
- `EntityTuple` (start, end, label)
- `State` (draft, active, archived)

**Repositories** (persistence abstraction - interfaces in domain):
- `project.Repository`
- `annotation.Repository`
- `dataset.Repository`

**Storage Adapters** (implement repositories):
- `storage/filesystem` (foundation)
- `storage/sqliteindex` (r2.0, optional)

**Port Adapters** (depend on domain):
- `ports/httpapi` (Gin, foundation)
- `ports/cli` (Cobra, r2.0)
- `ports/mqtt` (MQTT subscriber, r2.0)
- `ports/notebook` (Jupyter helpers, r2.0)

**Internal Utilities** (shared, NOT domain):
- `internal/manifest` (metadata)
- `internal/statemachine` (state transitions)