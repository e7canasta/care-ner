## Domain Model 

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