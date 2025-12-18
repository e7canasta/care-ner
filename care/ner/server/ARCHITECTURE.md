# Architecture Overview - NER Annotator API

**Version**: 1.0 (Foundation Phase)
**Date**: 2025-01-17
**Status**: Design Complete, Implementation Pending

---

## System Identity

**NER Annotator API** = Bibliotecario (Librarian Pattern)

- **We ARE**: Storage, versioning, retrieval, metadata management
- **We ARE NOT**: ML inference generation, bulk processing, active workers

**Analogies**:
- Library (stores books, catalogs, lends) vs. Publisher (creates books)
- MLflow Artifacts Registry vs. MLflow Training Engine
- DVC Metadata vs. DVC Pipeline Execution

---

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

## Tech Stack (Foundation Phase)

**Backend**:


**Storage**:
- Filesystem (JSONL + JSON)
- NO database (file-based source of truth)
- NO GORM/SQLite (future, not foundation)

**Formats**:
- JSONL (annotations, self-contained)
- JSON (metadata: project, manifest, dataset)
- Plain text (sentences.txt, UTF-8)

**Paths**:
- Relative paths (base_path configurable via env `NER_BASE_PATH`)
- NO filesystem symlinks (JSON pointers)

---

## Evolution Paths (PROPOSALS, Not Implemented)

### r2.0: ML Suggestions
- Import bulk ML inference results (`ml-suggest/spacy-v1.jsonl`)
- Accept/reject workflow (NOT generation, import only)

### r2.0: Shared Datasets
- Global dataset library (multiple projects reference same corpus)
- Tags, categories, filtering (FiftyOne-style)

### r3.0: Evaluation & Metrics
- Precision, recall, F1 (import metrics, NOT calculate)
- Filtering by false positives, confidence ranges

---

## Architectural Patterns Applied

**From Visiona Directivas**:

1. **Rey No Ahogado** (ANNEX-001):
   - r1.0 foundation does NOT close r2.0 ML suggestions
   - Multi-source annotations = scale horizontal (manual, spacy, consensus)
   - Versioning structure supports evolution

2. **Bounded Contexts** (ANNEX-002):
   - 1 responsibility per BC (SRP architectural)
   - Project = aggregate root (owns everything)

3. **No Filesystem Symlinks** (Physical Invariants logic):
   - Portability > Unix elegance
   - Backup/restore workflow critical

4. **Bibliotecario Pattern** (Emergent):
   - Storage, NOT generation
   - Librarian, NOT publisher

5. **State Machines**:
   - Explicit states per entity
   - Constraints clear (what's allowed in each state)

---

## Open Questions (For Next Session)

1. Dataset freeze: When Project → active, freeze Dataset?
2. Draft annotations: 1 draft per source or allow multiple?
3. ML import: API endpoint or CLI command?
4. BASE_PATH: Configurable via env or fixed?
5. Entity class code: Auto (UUID) or user-defined (PER, ORG)?

---


NER Annotator API needs persistent storage for:
- Projects (metadata, entity classes)
- Datasets (sentences corpus)
- Annotations (versioned, multi-source)

**Decision**: Storage backend for foundation MVP.

---

## Decision

**Filesystem (JSONL + JSON) is source of truth**, NOT database.

**Formats**:
- JSONL: Annotations (self-contained with metadata header)
- JSON: Metadata (project, manifest, dataset)
- Plain text: Sentences (UTF-8, 1 per line)


## Rationale

### ✅ **Git-Friendly**
- Projects versionable with Git
- Diff-able (JSONL line-by-line)
- Branching for experiments

### ✅ **Portable**
- Zip project → Share → Unzip (works immediately)
- NO database setup required
- Cross-platform (Linux, macOS, Windows)

### ✅ **Human-Readable**
- Developers can inspect files directly
- Debug without special tools
- Transparency (no black-box DB)

### ✅ **Zero Config**
- NO database connection strings
- NO migrations on first run
- Works out-of-the-box

### ✅ **Backup Simple**
- Backup = `zip projects/`
- Restore = `unzip`
- NO database dumps




Entity classes (PER, ORG, LOC) define annotation schema.

**Question**: Can users edit/delete entity classes after annotations exist?

---

## Decision

**Entity classes are append-only once Project state = active**.

**Rules**:
- **draft state**: Can add/edit/delete (pre-annotation)
- **active state**: Can ONLY add (NO edit/delete)
- **archived state**: Frozen (read-only)

**Unique code required**: Each entity class has stable code (PER, ORG, LOC).

**Future**: Soft delete (deprecated flag), NOT hard delete.

---

## Rationale

### ✅ **Historical Consistency**
- Old annotations remain valid (schema stable)
- Export v1 + v2 comparable (same entity classes)

### ✅ **ML Evaluation Over Time**
- Compare model precision across versions
- Entity class "PERSON" means same thing in v1, v2, v3

### ✅ **Unique Code Stability**
- Code = ID (PER never changes meaning)
- Label can evolve ("Person" → "People") if needed (future)

---

## Alternatives Considered

### A. Full Edit/Delete
**Pros**: Flexibility (fix mistakes)
**Cons**: Breaks old annotations (v1 uses deleted class)
**Rejected**: Historical consistency critical

### B. Immutable from Creation
**Pros**: Strictest consistency
**Cons**: No flexibility (can't even add class mid-work)
**Rejected**: Too restrictive (users discover new classes while annotating)

### C. Versioned Entity Classes
**Pros**: Schema migrations (v1 classes ≠ v2 classes)
**Cons**: Complexity, migration logic
**Deferred**: r2.0 if needed (append-only sufficient MVP)

---

## Consequences

### Positive
- ✅ Historical consistency (v1 annotations valid forever)
- ✅ ML eval comparable (same schema over time)
- ✅ Unique code stable (PER = PER always)
- ✅ Append allowed (discover new classes mid-work)

### Negative
- ❌ No quick fixes (typo in label requires new project or deprecation)
- ❌ No delete (unused classes stay, workaround: soft delete future)




Strong entities (Project, Annotation, Dataset, Entity Class) have lifecycle constraints:
- What's allowed in each phase?
- When can changes be made?

**Question**: Implicit or explicit state management?

---

## Decision

**Explicit state machines** for each strong entity.

**State Machines**:
1. **Project**: draft → active → archived
2. **Annotation Version**: draft → finalized
3. **Dataset**: mutable → frozen
4. **Entity Class**: active → deprecated

---

## Rationale

### ✅ **Constraints Enforced**
- Clear rules: What's allowed in each state
- Business logic explicit (not hidden in code)

### ✅ **Prevents Invalid Operations**
- Edit entity class when archived → Error (state prevents)
- Delete finalized annotation → Error (state prevents)

### ✅ **State Transitions Validated**
- draft → active: Requires valid entity classes
- active → archived: Requires finalized annotations

---

## State Machines

### 1. Project
```
draft → active → archived
  ↑________________|
  (reopen edge case)
```

**States**:
- **draft**: Pre-annotation (entity classes editable)
- **active**: Annotation in progress (entity classes append-only)
- **archived**: Finished (read-only)

**Transitions**:
- `draft → active`: Start annotation (freeze existing entity classes)
- `active → archived`: Finish project (freeze all)
- `archived → draft`: Reopen (edge case, e.g., corrections)

**Constraints**:
```
draft:
  - Can add/edit/delete entity classes ✅
  - Can edit project metadata ✅

active:
  - Can ONLY add entity classes ✅ (NO edit/delete)
  - Can create/edit annotations ✅

archived:
  - Read-only ❌ (NO changes)
  - Can export ✅
```

---

### 2. Annotation Version
```
draft → finalized
```

**States**:
- **draft**: Work in progress (1 draft per source)
- **finalized**: Immutable (like Git tag)

**Transitions**:
- `draft → finalized`: Finalize version (draft.jsonl → v1.jsonl)

**Constraints**:
```
draft:
  - Can append/update records ✅
  - Can delete records ✅

finalized:
  - Immutable ❌ (NO changes)
  - Can read/export ✅
```

---

### 3. Dataset
```
mutable → frozen
```

**States**:
- **mutable**: Append-only (can add sentences)
- **frozen**: Immutable (annotations reference stable)

**Transitions**:
- `mutable → frozen`: Freeze dataset (when Project → active?)

**Constraints**:
```
mutable:
  - Can append sentences ✅ (NO edit/delete)

frozen:
  - Read-only ❌ (NO changes)
```

**Open Question**: Does Dataset freeze when Project → active?

---

### 4. Entity Class
```
active → deprecated
```

**States**:
- **active**: Usable for new annotations
- **deprecated**: Soft delete (existing annotations valid, NO new usage)

**Transitions**:
- `active → deprecated`: Soft delete (future r2.0)

**Constraints**:
```
active:
  - Can use in annotations ✅

deprecated:
  - Existing annotations valid ✅
  - Cannot use in NEW annotations ❌
```

---

## Alternatives Considered

### A. Implicit State (No State Field)
**Pros**: Simplicity (no state management)
**Cons**: Constraints unclear (logic scattered in code)
**Rejected**: Explicit states clearer

### B. Single Global State
**Pros**: Simpler (one state for all entities)
**Cons**: Doesn't match business logic (different lifecycles)
**Rejected**: Per-entity states more accurate

### C. Complex State Machine (Many States)
**Pros**: Fine-grained control
**Cons**: Over-complexity (too many states)
**Rejected**: KISS (minimal states foundation)

---

## Consequences

### Positive
- ✅ Constraints explicit (clear rules)
- ✅ Invalid operations prevented (state guards)
- ✅ State transitions validated (business logic)

### Negative
- ❌ State management code required
- ❌ More complex than stateless (acceptable trade-off)

---

## Implementation

**Project State Machine** (Go):
```go
type ProjectState string

const (
    StateDraft    ProjectState = "draft"
    StateActive   ProjectState = "active"
    StateArchived ProjectState = "archived"
)

func (p *Project) Activate() error {
    if p.State != StateDraft {
        return errors.New("can only activate from draft state")
    }
    if len(p.EntityClasses) == 0 {
        return errors.New("cannot activate without entity classes")
    }
    p.State = StateActive
    return nil
}

func (p *Project) AddEntityClass(ec EntityClass) error {
    if p.State == StateArchived {
        return errors.New("cannot modify archived project")
    }
    // draft: can add/edit/delete
    // active: can only add (append-only)
    p.EntityClasses = append(p.EntityClasses, ec)
    return nil
}
```

**Annotation Version State** (Go):
```go
type AnnotationState string

const (
    StateDraft     AnnotationState = "draft"
    StateFinalized AnnotationState = "finalized"
)

func (a *AnnotationVersion) Finalize() error {
    if a.State == StateFinalized {
        return errors.New("already finalized")
    }
    // Move draft.jsonl → v{N}.jsonl
    // Mark as finalized (immutable)
    a.State = StateFinalized
    return nil
}
```

---

## Examples

### Valid State Transition
```go
project := &Project{State: StateDraft}
project.AddEntityClass(EntityClass{Code: "PER"})  // ✅ OK (draft)
project.Activate()                                // ✅ draft → active
project.AddEntityClass(EntityClass{Code: "ORG"})  // ✅ OK (active, append-only)
```

### Invalid State Transition
```go
project := &Project{State: StateArchived}
project.AddEntityClass(EntityClass{Code: "LOC"})  // ❌ Error: archived read-only
```

---

## References

**Patterns**:
- **State Machine**: Explicit states + transitions
- **Guard Conditions**: Validate transitions (business logic)



NER Annotator API scope:
- Manual annotation workflow (CRUD)
- ML suggestions (import results)
- Evaluation metrics (display)

**Question**: Do we generate ML inferences or import them?

---

## Decision

**We are bibliotecario (librarian)**, NOT motor (engine).

**We DO**:
- ✅ Store annotations (manual, ML-imported)
- ✅ Version annotations (v1, v2, v3)
- ✅ Retrieve annotations (by version, source)
- ✅ Metadata management (manifest, project)

**We DO NOT**:
- ❌ Generate ML inferences (external, import results)
- ❌ Train models (external)
- ❌ Calculate evaluation metrics (external, import results)

---

## Rationale

### ✅ **Clear Bounded Responsibility**
- **Bibliotecario**: Storage, cataloging, retrieval
- **NOT**: Generation, processing, computation

**Analogy**:
- **Library**: Stores books, lends books, catalogs books
- **NOT**: Writes books, prints books

### ✅ **Separation of Concerns**
- ML inference = external (spaCy, Transformers, custom models)
- Evaluation = external (precision/recall calculation)
- We import results, display them

### ✅ **Simplicity** (KISS)
- No ML dependencies (TensorFlow, PyTorch, spaCy runtime)
- No GPU management
- No worker orchestration foundation

---

## Alternatives Considered

### A. Full ML Engine (Integrated)
```
[API] → [ML Workers] → [Training] → [Inference]
```

**Pros**: All-in-one solution
**Cons**:
- Complexity (ML dependencies, GPU, workers)
- Scope creep (annotation + ML = 2 products)
- Coupling (annotation logic tied to ML runtime)

**Rejected**: Bibliotecario pattern cleaner

### B. Hybrid (Light ML)
```
[API] → [spaCy Simple Inference] (no training)
```

**Pros**: Basic suggestions without full ML
**Cons**: Still ML dependencies, GPU needed for good models
**Rejected**: Import workflow simpler

### C. No ML Support
**Pros**: Pure manual annotation
**Cons**: No ML suggestions (manual only)
**Rejected**: Import workflow enables ML (without complexity)

---

## Consequences

### Positive
- ✅ Clear responsibility (storage, NOT generation)
- ✅ No ML dependencies (simple deployment)
- ✅ No GPU required (foundation)
- ✅ Separation: Annotation API + External ML

### Negative
- ❌ External ML setup required (users run spaCy separately)
- ❌ Import workflow manual (not automatic)