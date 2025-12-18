# ADR-003: Type Safety for Mutability (Draft vs Version)

**Status**: ✅ Implemented
**Date**: 2025-01-17
**Context**: Annotation mutability design

---

## Context

Annotations have different mutability based on lifecycle:
- **Current draft** = MUTABLE (can modify, save)
- **Historical versions** = IMMUTABLE (read-only)

How do we enforce this? Runtime checks or compile-time safety?

---

## Decision

Use **different types** for mutable vs immutable annotations:

```go
// MUTABLE (current draft only)
type AnnotationDraft struct { ... }
func (a *AnnotationDraft) AddEntity(...) error
func (a *AnnotationDraft) Save() error

// IMMUTABLE (historical versions)
type AnnotationVersion struct { ... }
// NO AddEntity(), Save() - compile error if you try ✅
```

---

## Rationale

### Why Different Types (NOT Runtime Checks)

**Option A: Runtime checks** (rejected):
```go
// ❌ Single type with runtime check
type Annotation struct {
    isImmutable bool
}

func (a *Annotation) AddEntity(...) error {
    if a.isImmutable {
        return errors.New("cannot modify immutable annotation")
    }
    // ...
}
```

**Problems**:
- ❌ Fail at **runtime** (not compile time)
- ❌ User discovers error during execution
- ❌ Tests need to cover immutable case
- ❌ NOT self-documenting (isImmutable is internal flag)

**Option B: Different types** (chosen):
```go
// ✅ Compile-time safety
type AnnotationDraft struct { ... }
func (a *AnnotationDraft) AddEntity(...) error // ✅ Exists

type AnnotationVersion struct { ... }
// NO AddEntity() - compile error ✅
```

**Benefits**:
- ✅ Fail at **compile time** (not runtime)
- ✅ Self-documenting (type tells you mutability)
- ✅ User knows immediately (IDE autocomplete shows methods)
- ✅ No runtime checks needed (compiler enforces)

---

### Principle: "Fail Fast at Compile Time"

**Manifesto**: "Fail inmediato en load vs Runtime debugging hell"

**Applied**:
```go
// Compile-time error (FAST)
v1 := sentence.GetAnnotationVersion("manual", "v1")
v1.AddEntity(0, 4, "PER") // ❌ Compile error: method doesn't exist

// vs

// Runtime error (SLOW)
annotation := sentence.GetAnnotation("manual", "v1")
annotation.AddEntity(0, 4, "PER") // ✅ Compiles, ❌ Fails at runtime
```

**Compile-time = Better UX** (discover errors immediately in IDE).

---

### API Transparency: Type Tells Intent

**Draft** (type name = mutable):
```go
draft := sentence.GetCurrentAnnotation("manual")
// Type: *AnnotationDraft
// ✅ IDE shows: AddEntity(), Save(), Finalize()
// ✅ User knows: "This is mutable"
```

**Version** (type name = immutable):
```go
v1 := sentence.GetAnnotationVersion("manual", "v1")
// Type: *AnnotationVersion
// ✅ IDE shows: GetEntities(), Compare(), ToJSON()
// ✅ User knows: "This is read-only"
```

**Self-documenting**: Type communicates intent (no need to read docs).

---

## Implementation

### Type Hierarchy

```go
// ========================================
// Interface (read-only operations)
// ========================================
type Annotation interface {
    GetSentenceIndex() int
    GetEntities() []Entity
    Compare(other Annotation) (*Diff, error)
    ToJSON() string
}

// ========================================
// MUTABLE (Draft)
// ========================================
type AnnotationDraft struct {
    sentenceIndex int
    text          string
    entities      []Entity
    projectID     uuid.UUID
    source        string
    client        *AnnotationClient
}

// Implements Annotation interface
func (a *AnnotationDraft) GetSentenceIndex() int
func (a *AnnotationDraft) GetEntities() []Entity
func (a *AnnotationDraft) Compare(other Annotation) (*Diff, error)
func (a *AnnotationDraft) ToJSON() string

// MUTABLE-only methods
func (a *AnnotationDraft) AddEntity(start, end int, label string) error
func (a *AnnotationDraft) RemoveEntity(index int) error
func (a *AnnotationDraft) Clear()
func (a *AnnotationDraft) Save() error
func (a *AnnotationDraft) Finalize() (*AnnotationVersion, error)

// ========================================
// IMMUTABLE (Version)
// ========================================
type AnnotationVersion struct {
    version       version.Version
    sentenceIndex int
    text          string
    entities      []Entity // Immutable slice (no exported setter)
    timestamp     time.Time
}

// Implements Annotation interface
func (a *AnnotationVersion) GetSentenceIndex() int
func (a *AnnotationVersion) GetEntities() []Entity
func (a *AnnotationVersion) Compare(other Annotation) (*Diff, error)
func (a *AnnotationVersion) ToJSON() string

// IMMUTABLE-only methods
func (a *AnnotationVersion) GetVersion() version.Version
func (a *AnnotationVersion) GetTimestamp() time.Time

// NO AddEntity(), Save() - compile error ✅
```

---

### User Journey (Type-Safe)

```go
// Get draft (mutable)
draft := sentence.GetCurrentAnnotation("manual")
// Type: *AnnotationDraft
draft.AddEntity(0, 4, "PER") // ✅ Allowed
draft.Save()                  // ✅ Allowed

// Finalize (mutable → immutable)
v1 := draft.Finalize()
// Type: *AnnotationVersion
v1.AddEntity(0, 4, "PER") // ❌ Compile error
v1.GetEntities()          // ✅ Allowed (read-only)

// Get historical version (immutable)
v1Historical := sentence.GetAnnotationVersion("manual", "v1")
// Type: *AnnotationVersion
v1Historical.AddEntity(...) // ❌ Compile error
v1Historical.Compare(draft) // ✅ Allowed

// Compare (works with both types - Annotation interface)
func CompareAnnotations(a1, a2 Annotation) {
    // Both Draft and Version implement Annotation
    diff := a1.Compare(a2)
}
```

---

## Comparison with Other Approaches

### Approach 1: Single Type + Flag (Rejected)

```go
type Annotation struct {
    version     version.Version
    isImmutable bool
}

func (a *Annotation) AddEntity(...) error {
    if a.isImmutable {
        return errors.New("immutable")
    }
    // ...
}
```

**Problems**:
- Runtime error (not compile time)
- NOT self-documenting (flag is internal)
- Need tests for immutable case

---

### Approach 2: Pointer vs Value (Rejected)

```go
// Mutable: pointer
func GetDraft() *Annotation

// Immutable: value
func GetVersion() Annotation
```

**Problems**:
- NOT obvious (pointer vs value semantics unclear)
- User can still modify fields (if exported)
- Go allows taking pointer of value (defeats purpose)

---

### Approach 3: Different Types (Chosen)

```go
type AnnotationDraft struct { ... }  // Mutable
type AnnotationVersion struct { ... } // Immutable
```

**Benefits**:
- ✅ Compile-time safety
- ✅ Self-documenting (type = intent)
- ✅ IDE autocomplete shows correct methods

---

## Consequences

### Positive

✅ **Compile-time safety**: Errors caught by compiler (fail fast)
✅ **Self-documenting**: Type communicates mutability
✅ **IDE support**: Autocomplete shows only valid methods
✅ **No runtime checks**: Compiler enforces (performance + clarity)
✅ **User experience**: Discover errors immediately (not at runtime)

### Negative

⚠️ **More types**: AnnotationDraft + AnnotationVersion (but justified)
⚠️ **Code duplication**: Some methods duplicated (but minimal - read-only ops)

### Trade-offs

**Type Safety > Code Duplication**:
- Pragmatic choice (user safety > minimal duplication)
- Aligned with "Fail inmediato en load vs Runtime debugging hell"

---

## Pattern Application

This pattern applies to any entity with lifecycle-based mutability:

**Current**: Annotations (draft vs versions)
**Future** (if needed):
- Projects (draft → active → archived)
- Datasets (mutable → frozen)

**When to apply**:
- Entity has clear mutable/immutable states
- States have different allowed operations
- Type safety improves user experience

**When NOT to apply**:
- Entity is always mutable (no lifecycle)
- Mutability is temporary/transactional (use locks)

---

## References

- **Type Safety** (Go best practices, effective Go)
- **Fail Fast** (Manifesto Visiona)
- **Related ADRs**:
  - ADR-002: Active Record Pattern
  - ADR-004: Sentence Iterator Pattern
