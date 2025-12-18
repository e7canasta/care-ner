# ADR-004: Sentence Iterator Pattern

**Status**: ✅ Implemented
**Date**: 2025-01-17
**Context**: Dataset sentence navigation API

---

## Context

Users need to iterate through sentences for annotation. What's the most intuitive API?

**User Journey**:
1. Get dataset sentences
2. For each sentence:
   - Get/create annotation
   - Modify annotation
   - Save annotation
   - View history
3. Move to next sentence

---

## Decision

Use **Iterator Pattern** with Active Record integration:

```go
// ✅ Iterator pattern (chosen)
iter := dataset.Sentences(projectID)
for iter.Next() {
    sentence := iter.Current()

    // Work with sentence (Active Record)
    draft := sentence.GetCurrentAnnotation("manual")
    draft.AddEntity(0, 4, "PER")
    draft.Save()
}
```

---

## Rationale

### Why Iterator (NOT Array Access)

**Array access** (rejected):
```go
// ❌ Index-based (not fluent)
sentences := dataset.GetSentences()
for i, text := range sentences {
    annotation := client.GetAnnotation(projectID, "manual", i)
    annotation.AddEntity(...)
    client.SaveAnnotation(annotation)
}
```

**Problems**:
- Index management (manual `i`)
- NO context (sentence doesn't know projectID, client)
- NOT fluent (multiple client calls)
- User journey NOT clear

**Iterator** (chosen):
```go
// ✅ Self-documenting, fluent
iter := dataset.Sentences(projectID)
for iter.Next() {
    sentence := iter.Current()
    // Sentence has context (projectID, client)
    draft := sentence.GetCurrentAnnotation("manual")
    draft.Save() // Active Record
}
```

**Benefits**:
- ✅ Fluent (no manual index)
- ✅ Context embedded (sentence knows projectID)
- ✅ Active Record integration (sentence.GetCurrentAnnotation)
- ✅ User journey clear (next → current → work)

---

### Sentence as Rich Object (NOT string)

**Option A: Sentence = string** (rejected):
```go
iter := dataset.Sentences()
for iter.Next() {
    text := iter.Current() // Just string
    // How do I get annotation? Need client + projectID + index
}
```

**Option B: Sentence = Rich Object** (chosen):
```go
type Sentence struct {
    Index     int
    Text      string
    projectID uuid.UUID  // Context
    client    *AnnotationClient // Context
}

func (s *Sentence) GetCurrentAnnotation(source string) *AnnotationDraft
func (s *Sentence) CreateAnnotation(source string) *AnnotationDraft
func (s *Sentence) GetAnnotationVersion(source string, ver version.Version) *AnnotationVersion
func (s *Sentence) GetHistory(source string) []*AnnotationVersion
func (s *Sentence) CompareSources(sources []string) []*SentenceAnnotation
```

**Benefits**:
- Sentence knows its context (projectID, index)
- Sentence knows how to get annotations (via client)
- User doesn't repeat parameters (DRY)

---

### Iterator Pattern (Go Idiom)

**Go standard pattern**:
```go
// Standard Go iterator (bufio.Scanner, sql.Rows)
scanner := bufio.NewScanner(file)
for scanner.Next() {
    line := scanner.Text()
    // work with line
}
```

**Our implementation**:
```go
// Same idiom
iter := dataset.Sentences(projectID)
for iter.Next() {
    sentence := iter.Current()
    // work with sentence
}
```

**Familiar**: Go developers know this pattern (standard library).

---

## Implementation

### SentenceIterator

```go
type SentenceIterator struct {
    sentences []string
    index     int
    projectID uuid.UUID
    client    *AnnotationClient
}

func (i *SentenceIterator) Next() bool {
    if i.index >= len(i.sentences)-1 {
        return false
    }
    i.index++
    return true
}

func (i *SentenceIterator) Current() *Sentence {
    if i.index < 0 || i.index >= len(i.sentences) {
        return nil
    }
    return &Sentence{
        Index:     i.index,
        Text:      i.sentences[i.index],
        projectID: i.projectID,
        client:    i.client,
    }
}

func (i *SentenceIterator) Reset() {
    i.index = -1
}
```

---

### Sentence (Rich Object)

```go
type Sentence struct {
    Index     int
    Text      string
    projectID uuid.UUID
    client    *AnnotationClient
}

// Get current draft (mutable)
func (s *Sentence) GetCurrentAnnotation(source string) *AnnotationDraft {
    draft, _ := s.client.GetOrCreateDraft(s.projectID, source)
    if len(draft.Annotations) <= s.Index {
        return nil
    }
    return s.client.wrapDraft(&draft.Annotations[s.Index], s.projectID, source, s.Index)
}

// Create new annotation
func (s *Sentence) CreateAnnotation(source string) *AnnotationDraft {
    return s.client.createDraft(s.projectID, source, s.Index, s.Text)
}

// Get historical version (immutable)
func (s *Sentence) GetAnnotationVersion(source string, ver version.Version) *AnnotationVersion {
    av, _ := s.client.GetVersion(s.projectID, source, ver)
    if len(av.Annotations) <= s.Index {
        return nil
    }
    return s.client.wrapVersion(&av.Annotations[s.Index], ver, s.Index)
}

// Get history (all versions)
func (s *Sentence) GetHistory(source string) []*AnnotationVersion {
    return s.client.GetSentenceHistory(s.projectID, source, s.Index)
}

// Compare sources (multi-annotator)
func (s *Sentence) CompareSources(sources []string) []SentenceAnnotation {
    comparisons, _ := s.client.CompareSources(s.projectID, s.Index, sources)
    return comparisons
}
```

---

## User Journey (Complete Example)

```go
// Get iterator
iter := dataset.Sentences(projectID)

// Iterate sentences
for iter.Next() {
    sentence := iter.Current()
    fmt.Printf("Sentence %d: %s\n", sentence.Index, sentence.Text)

    // Get or create draft
    draft := sentence.GetCurrentAnnotation("manual")
    if draft == nil {
        draft = sentence.CreateAnnotation("manual")
    }

    // Modify (Active Record)
    draft.AddEntity(0, 4, "PER")
    draft.AddEntity(14, 19, "ORG")

    // Save (Active Record)
    draft.Save()

    // View history
    history := sentence.GetHistory("manual")
    fmt.Printf("History: %d versions\n", len(history))

    // Compare with ML
    mlVersion := sentence.GetAnnotationVersion("ml-spacy", "v1")
    if mlVersion != nil {
        diff := draft.Compare(mlVersion)
        fmt.Printf("Diff: %+v\n", diff)
    }
}

// Finalize all drafts
client.FinalizeDraft(projectID, "manual")
```

**Self-documenting**: Each step is clear, no guessing.

---

## Comparison with Alternatives

### Alternative 1: Callback Pattern (Rejected)

```go
// ❌ Callback (not idiomatic Go)
dataset.ForEachSentence(func(index int, text string) {
    // work with sentence
    // Hard to break early
    // Hard to handle errors
})
```

**Problems**:
- NOT idiomatic Go (Go prefers explicit loops)
- Hard to break early (need panic or return boolean)
- Hard to handle errors (return error from callback?)

---

### Alternative 2: Channel Pattern (Rejected)

```go
// ❌ Channel (overkill)
ch := dataset.SentencesChan()
for sentence := range ch {
    // work with sentence
}
```

**Problems**:
- Overkill (no concurrency needed)
- Harder to implement (goroutine management)
- Harder to test (channel timing)

---

### Alternative 3: Iterator Pattern (Chosen)

```go
// ✅ Iterator (idiomatic, simple)
iter := dataset.Sentences()
for iter.Next() {
    sentence := iter.Current()
    // work with sentence
}
```

**Benefits**:
- ✅ Idiomatic Go (bufio.Scanner, sql.Rows)
- ✅ Simple (no goroutines, channels)
- ✅ Easy to break (just `break`)
- ✅ Easy errors (check iter.Err())

---

## Consequences

### Positive

✅ **Fluent API**: next → current → work (natural flow)
✅ **Context embedded**: Sentence knows projectID, client (no redundancy)
✅ **Active Record integration**: sentence.GetCurrentAnnotation().Save()
✅ **Idiomatic Go**: Familiar pattern (standard library)
✅ **Self-documenting**: User journey crystal clear

### Negative

⚠️ **Sentence not domain entity**: Sentence is client-layer object (but acceptable)
⚠️ **Iterator state**: Must track index (but simple, standard)

### Trade-offs

**User Experience > Purity**:
- Sentence is rich client object (NOT pure domain)
- Pragmatic choice (user clarity > theoretical purity)
- Aligned with "Simple para leer, NO simple para escribir una vez"

---

## Future Extensions

**Potential additions** (if needed):
```go
// Filtering
iter := dataset.Sentences(projectID).
    Filter(func(s *Sentence) bool {
        return len(s.Text) > 50 // Only long sentences
    })

// Pagination
iter := dataset.Sentences(projectID).
    Limit(100).
    Offset(200)

// Parallel iteration (for ML batch processing)
iter.Parallel(func(s *Sentence) {
    // Process in parallel
})
```

**Note**: NOT implementing now (YAGNI). Document for future (Forecast Arquitectónico).

---

## References

- **Iterator Pattern** (GoF Design Patterns)
- **Go Standard Library** (bufio.Scanner, sql.Rows)
- **Manifesto**: "Simple para leer, NO simple para escribir una vez"
- **Related ADRs**:
  - ADR-002: Active Record Pattern
  - ADR-003: Type Safety for Mutability
