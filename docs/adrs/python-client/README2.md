# Architecture Decision Records (ADRs) - Client Package
### ADR-002: Active Record Pattern

**Decision**: Annotations persist themselves (`annotation.Save()`).

**Why**:
- Fluent API (self-documenting)
- Context embedded (no redundancy)
- User journey clear

**Impact**: AnnotationDraft has `.Save()`, `.Finalize()`, `.AddEntity()`

---

### ADR-003: Type Safety for Mutability

**Decision**: Different types for mutable vs immutable annotations.

**Why**:
- Compile-time safety (fail fast)
- Self-documenting (type = intent)
- IDE autocomplete shows correct methods

**Impact**:
- `AnnotationDraft` (mutable) - has `.Save()`, `.AddEntity()`
- `AnnotationVersion` (immutable) - NO `.Save()`, compile error if try

---

### ADR-004: Sentence Iterator Pattern

**Decision**: Use Iterator Pattern for sentence navigation.

**Why**:
- Idiomatic Go (bufio.Scanner, sql.Rows)
- Fluent (next → current → work)
- Context embedded (Sentence knows projectID)

**Impact**:
- `SentenceIterator` with `.Next()`, `.Current()`
- `Sentence` as rich object (not just string)

---

## Core Patterns Summary

**Application Layer** (ADR-001):
```go
// Ports (thin)
httpHandler.CreateProject(w, r)
  → nerClient.CreateProject(req)

// Application (orchestrate)
nerClient.CreateProject()
  → projectClient + datasetClient + annotationClient

// Domain (pure)
project.Activate()
```

**Active Record** (ADR-002):
```go
draft := sentence.GetCurrentAnnotation("manual")
draft.AddEntity(0, 4, "PER")
draft.Save() // Object persists itself
```

**Type Safety** (ADR-003):
```go
draft := sentence.GetCurrentAnnotation("manual")
draft.AddEntity(...) // ✅ Mutable

v1 := sentence.GetAnnotationVersion("manual", "v1")
v1.AddEntity(...) // ❌ Compile error - immutable
```

**Iterator** (ADR-004):
```go
iter := dataset.Sentences(projectID)
for iter.Next() {
    sentence := iter.Current()
    // Work with sentence
}
```

---

## Design Principles Applied

**Manifesto Visiona**:
- ✅ "Simple para leer, NO simple para escribir una vez" (Fluent APIs)
- ✅ "Fail inmediato en load vs Runtime debugging hell" (Type Safety)
- ✅ "Complejidad por diseño" (Active Record, Iterator)

**ANNEX-002 (Bounded Contexts)**:
- ✅ SRP arquitectónico (cada client 1 responsabilidad)
- ✅ Testeable en aislación

**ANNEX-006 (Unix Philosophy)**:
- ✅ Do One Thing Well (cada client enfocado)
- ✅ Composable (NERClient = facade)

**ANNEX-007 (Abstraction Level)**:
- ✅ Responsabilidades claras (user journey cristalino)
- ✅ API opinionada (self-documenting)

---

## Future ADRs (Proposed)

**Potential decisions** (if needed):

### ADR-005: Builder Pattern for Projects (TBD)
```go
project := client.NewProjectBuilder().
    WithName("medical-ner").
    AddEntityClass("PER", "Person", "#FF5733").
    Build()
```

### ADR-006: FileLoader Strategy (TBD)
```go
dataset.LoadSentences(loader.FromFile("corpus.txt"))
dataset.LoadSentences(loader.FromReader(reader))
```

### ADR-007: Fluent Validation (TBD)
```go
draft.AddEntity(...).
    Validate().
    Save()
```

**Note**: NOT implementing now (YAGNI). Documented for future (Forecast Arquitectónico).

---

## References

- **Project ADRs**: `../../docs/adr/` (global decisions)
- **Directivas Visiona**: `../../docs/workflow/directivas/`
- **Client Package**: `pkg/client/` (implementation)

---

**Last Updated**: 2025-01-17
**Status**: Foundation complete, ready for implementation
