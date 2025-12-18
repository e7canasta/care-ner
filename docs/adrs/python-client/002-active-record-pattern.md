# ADR-002: Active Record Pattern for Annotations

**Status**: ✅ Implemented
**Date**: 2025-01-17
**Context**: Annotation API design

---

## Context

How should users save annotations? Who is responsible for persistence?

**Options**:
1. **Client-based** (client.SaveAnnotation(annotation))
2. **Active Record** (annotation.Save())
3. **Repository-based** (repo.Save(annotation))

---

## Decision

Use **Active Record Pattern**: Annotation knows how to persist itself.

```go
// ✅ Active Record (chosen)
draft := sentence.GetCurrentAnnotation("manual")
draft.AddEntity(0, 4, "PER")
draft.Save() // Object persists itself

// ❌ Client-based (rejected)
client.SaveAnnotation(SaveAnnotationRequest{
    ProjectID: projectID,
    Source: "manual",
    SentenceIndex: 0,
    Entities: []EntityDTO{...},
}) // Too verbose, not fluent
```

---

## Rationale

### Why Active Record (NOT Client-based)

**Client-based** (rejected):
```go
// ❌ Verbose, not fluent
req := SaveAnnotationRequest{
    ProjectID: projectID,
    Source: "manual",
    SentenceIndex: 0,
    Text: "John works at Apple",
    Entities: []EntityDTO{
        {Start: 0, End: 4, Label: "PER"},
    },
}
client.SaveAnnotation(req)
```

**Problems**:
- Verbose (DTOs with many fields)
- NOT fluent (can't chain operations)
- User journey NOT clear (what's the flow?)
- Redundant (annotation already has projectID, source, index)

**Active Record** (chosen):
```go
// ✅ Self-documenting, fluent
draft := sentence.GetCurrentAnnotation("manual")
draft.AddEntity(0, 4, "PER")
draft.AddEntity(14, 19, "ORG")
draft.Save() // Clear intent
```

**Benefits**:
- ✅ Fluent (operations chain naturally)
- ✅ Self-documenting (object knows its lifecycle)
- ✅ Less redundant (annotation has context)
- ✅ User journey clear (get → modify → save)

---

### Annotation Knows its Context

**Key insight**: Annotation doesn't exist without Sentence.

```go
type AnnotationDraft struct {
    sentenceIndex int       // ✅ Context embedded
    text          string
    projectID     uuid.UUID // ✅ Context embedded
    source        string    // ✅ Context embedded
    client        *AnnotationClient // ✅ Knows how to persist
}

func (a *AnnotationDraft) Save() error {
    // Has all context needed to persist
    return a.client.save(a.projectID, a.source, a.sentenceIndex, a)
}
```

**No redundancy**: User doesn't repeat projectID/source/index in every call.

---

## User Journey (Self-Documenting)

```go
// Clear, fluent workflow
iter := dataset.Sentences(projectID)
for iter.Next() {
    sentence := iter.Current()

    // Get or create draft (mutable)
    draft := sentence.GetCurrentAnnotation("manual")
    if draft == nil {
        draft = sentence.CreateAnnotation("manual")
    }

    // Modify (fluent)
    draft.AddEntity(0, 4, "PER")
    draft.AddEntity(14, 19, "ORG")

    // Save (Active Record)
    draft.Save() // ✅ Clear intent

    // Finalize (draft → v1)
    draft.Finalize()
}
```

**Self-documenting**: Each step is clear, no guessing.

---

## Comparison with Other Patterns

### Active Record vs Repository

**Repository Pattern** (NOT chosen):
```go
// ❌ External repository
repo := NewAnnotationRepository()
annotation := NewAnnotation(...)
repo.Save(annotation) // Separate persistence logic
```

**Active Record** (chosen):
```go
// ✅ Object owns persistence
annotation := sentence.CreateAnnotation("manual")
annotation.Save() // Object knows how to persist
```

**Why Active Record**:
- Simpler API (no separate repository in client code)
- Fluent (object lifecycle clear)
- Context embedded (no redundancy)

**Note**: Internally, AnnotationDraft uses AnnotationClient (which uses Repository). But **user doesn't see repository** (implementation detail).

---

### Active Record vs Data Mapper

**Data Mapper** (NOT chosen):
```go
// ❌ Separate mapper
mapper := NewAnnotationMapper()
annotation := NewAnnotation(...)
mapper.Insert(annotation)
```

**Active Record** (chosen):
```go
// ✅ Object owns mapping
annotation.Save()
```

**Why Active Record**:
- Simpler (no separate mapper)
- User journey clearer (object lifecycle)
- Less indirection

---

## Implementation

**AnnotationDraft** (Active Record):
```go
type AnnotationDraft struct {
    sentenceIndex int
    text          string
    entities      []Entity
    projectID     uuid.UUID
    source        string
    client        *AnnotationClient // Persistence logic
}

// Active Record methods
func (a *AnnotationDraft) Save() error {
    return a.client.saveDraft(a.projectID, a.source, a.sentenceIndex, a)
}

func (a *AnnotationDraft) Finalize() (*AnnotationVersion, error) {
    return a.client.finalizeDraft(a.projectID, a.source)
}

// Domain methods
func (a *AnnotationDraft) AddEntity(start, end int, label string) error
func (a *AnnotationDraft) RemoveEntity(index int) error
```

**SentenceIterator** (Factory for Active Records):
```go
func (s *Sentence) CreateAnnotation(source string) *AnnotationDraft {
    return &AnnotationDraft{
        sentenceIndex: s.Index,
        text:          s.Text,
        projectID:     s.projectID,
        source:        source,
        client:        s.client, // Injected
    }
}
```

---

## Consequences

### Positive

✅ **Fluent API**: Operations chain naturally (modify → save → finalize)
✅ **Self-documenting**: User journey clear (object lifecycle)
✅ **Less redundant**: Context embedded (no repeating projectID)
✅ **Type safe**: Mutable objects have Save(), immutable don't (see ADR-003)

### Negative

⚠️ **Tight coupling**: Annotation couples to AnnotationClient (but hidden from user)
⚠️ **Testing**: Need to mock client in annotation tests (but only internal tests)

### Trade-offs

**Active Record = Convenience > Purity**:
- Pragmatic choice (user experience > theoretical purity)
- Aligned with "Simple para leer, NO simple para escribir una vez"

---

## References

- **Active Record Pattern** (Martin Fowler, Patterns of Enterprise Application Architecture)
- **Manifesto**: "Simple para leer, NO simple para escribir una vez"
- **ANNEX-007**: Abstraction Level (user journey clarity)
- **Related ADRs**:
  - ADR-003: Type Safety for Mutability
  - ADR-004: Sentence Iterator Pattern
