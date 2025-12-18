# Architecture Decision Records - Python Client

ADRs específicos para el cliente Python del NER Annotator.

---

## Index

### Core Architecture

- **[ADR-001: HTTP Client Separation](001-http-client-separation.md)**
  - **Decision**: Separar HTTPClient (transport) de NERClient (business)
  - **Why**: Step-down Rule, testability, maintainability
  - **Status**: ✅ Accepted

- **[ADR-002: Bridge/Adapter Pattern](002-bridge-adapter-pattern.md)**
  - **Decision**: NERClient como Adapter (Unify + Parse + Handle)
  - **Why**: Clear responsibilities, easy to test, portable
  - **Status**: ✅ Accepted

- **[ADR-003: Step-down Rule](003-step-down-rule.md)**
  - **Decision**: Respetar niveles de abstracción (no zigzag)
  - **Why**: Readable code, easy navigation, testable layers
  - **Status**: ✅ Accepted

### Domain Design

- **[ADR-004: Rich Object Navigation](004-rich-object-navigation.md)**
  - **Decision**: Rich objects navegables (no IDs primitivos)
  - **Why**: Fluent API, reflects domain, less errors
  - **Status**: ✅ Accepted

- **[ADR-005: Active Record Pattern](005-active-record-pattern.md)**
  - **Decision**: Objetos se persisten a sí mismos (draft.save())
  - **Why**: Fluent, self-documenting, pythonic
  - **Status**: ✅ Accepted

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 3: DOMAIN (Business Language)                         │
│                                                              │
│ NERClient                                                    │
│   ├─ get_project() → Project                                │
│   └─ get_dataset() → Dataset                                │
│       ↓                                                      │
│ Project (Aggregate Root)                                     │
│   └─ get_dataset() → Dataset (1:1)                          │
│       ↓                                                      │
│ Dataset (Corpus)                                             │
│   └─ sentences() → Iterator[Sentence]                       │
│       ↓                                                      │
│ Sentence (Immutable)                                         │
│   ├─ get_annotation() → AnnotationDraft                     │
│   └─ create_annotation() → AnnotationDraft                  │
│       ↓                                                      │
│ AnnotationDraft (Active Record)                             │
│   ├─ add_entity() → Self                                    │
│   └─ save() → None                                          │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 2: NERClient (Business Adapter)                       │
│ Unify + Parse + Handle                                       │
│                                                              │
│ ├─ get_project(id) → fetch + parse → Project                │
│ ├─ get_dataset(id) → fetch + parse → Dataset                │
│ ├─ sentences(...) → fetch chunks + parse → Iterator         │
│ ├─ get_annotation(...) → fetch + reconstruct → Draft        │
│ └─ save_annotation(...) → prepare + save                    │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 1: HTTPClient (API Client)                            │
│ Each method = 1 OpenAPI endpoint                            │
│                                                              │
│ ├─ get_project(id) → GET /projects/{id}                     │
│ ├─ get_dataset(id) → GET /datasets/{id}                     │
│ ├─ get_sentences_chunk(id, offset, limit)                   │
│ │  → GET /datasets/{id}/chunk?offset=...                    │
│ ├─ get_annotation(proj, source, index)                      │
│ │  → GET /projects/{proj}/annotations?...                   │
│ └─ save_annotation(proj, payload)                           │
│    → POST /projects/{proj}/annotations                      │
└─────────────────────────────────────────────────────────────┘
```

---

## Key Principles

### 1. Separation of Concerns (ADR-001)

```python
# HTTPClient: Knows OpenAPI spec
http.get_project(id)  # GET /projects/{id}

# NERClient: Knows business needs
client.get_project(id)  # fetch + parse → Project

# Domain: Knows business logic
project.get_dataset()  # navigate
```

### 2. Step-down Rule (ADR-003)

```python
# Flow descendente (no zigzag)
draft.save()                      # Level 3
  ↓
client.save_annotation(...)       # Level 2
  ↓
http.save_annotation(...)         # Level 1
  ↓
POST /annotations                 # External
```

### 3. Rich Objects (ADR-004)

```python
# NO primitive obsession
project = client.get_project("proj-123")
dataset = project.get_dataset()  # Knows dataset_ref
for sentence in dataset.sentences():
    draft = sentence.create_annotation("manual")
    draft.add_entity(0, 4, "PER").save()
```

### 4. Active Record (ADR-005)

```python
# Objects self-persist
draft.add_entity(0, 4, "PER")
draft.save()  # Object knows how to save itself
```

---

## Design Decisions Summary

| ADR | Decision | Trade-off | Status |
|-----|----------|-----------|--------|
| 001 | HTTP Client Separation | More files vs Clean layers | ✅ Accepted |
| 002 | Bridge/Adapter Pattern | Indirection vs Testability | ✅ Accepted |
| 003 | Step-down Rule | More methods vs Readability | ✅ Accepted |
| 004 | Rich Object Navigation | More classes vs Fluency | ✅ Accepted |
| 005 | Active Record | Coupling vs Fluency | ✅ Accepted |

---

## Related Documentation

- **[ARCHITECTURE.md](../../../care/ner/client/ARCHITECTURE.md)** - Complete architecture guide
- **[REFACTORING-SUMMARY.md](../../../REFACTORING-SUMMARY.md)** - Refactoring history
- **[FLUENT-API-IMPROVEMENT.md](../../../FLUENT-API-IMPROVEMENT.md)** - Rich objects improvement
- **[GUIDE.md](../../../GUIDE.md)** - User guide

---

## References

### Books
- Robert C. Martin - "Clean Code" (Step-down Rule, Functions)
- Robert C. Martin - "Clean Architecture" (Dependency Rule)
- Martin Fowler - "Patterns of Enterprise Application Architecture" (Active Record, Data Mapper)
- Eric Evans - "Domain-Driven Design" (Entities, Aggregates)
- Gang of Four - "Design Patterns" (Adapter, Bridge)

### Internal
- **Manifesto Visiona** - Design philosophy
- **ANNEX-007** - Abstraction Level Discipline
- **Backend ADRs** - Go implementation decisions (similar patterns)

---

**Created**: 2025-12-17  
**Authors**: Claude & Visiona  
**Status**: Living document (will evolve)
