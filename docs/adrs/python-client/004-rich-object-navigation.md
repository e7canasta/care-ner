# ADR-004: Rich Object Navigation (No Primitive Obsession)

**Date**: 2025-12-17  
**Status**: Accepted  
**Context**: Python Client Architecture

---

## Decision

Usar **Rich Objects** navegables en lugar de IDs primitivos:
- `Project` → `Dataset` → `Sentence` (navegación fluida)
- Objetos saben cómo navegar a relacionados
- Active Record: objetos se auto-persisten

**NO** pasar IDs primitivos en cada llamada.

---

## Context

### Problema Original

API primitiva (IDs everywhere):

```python
# ❌ ANTES: Primitive Obsession
for sentence in client.sentences(project_id, dataset_id):
    draft = client.create_annotation(sentence, "manual", project_id)
    client.save_annotation(draft, project_id)
```

**Problemas:**
- IDs repetidos en cada llamada
- Poco fluido (no OOP)
- Fácil pasar ID equivocado
- No refleja relaciones del dominio

---

## Solution

### Rich Objects Navegables

```python
# ✅ AHORA: Rich Object Navigation
with NERClient(base_url) as client:
    # 1. Get project (fetches from backend)
    project = client.get_project("proj-123")
    # → GET /projects/proj-123
    # → Returns Project with dataset_ref
    
    # 2. Project knows its dataset (1:1)
    dataset = project.get_dataset()  # Or project.dataset (lazy)
    # → GET /datasets/{dataset_ref}
    # → Returns Dataset with lines_count
    
    # 3. Dataset yields sentences
    for sentence in dataset.sentences():
        # → GET /datasets/{id}/chunk?offset=0&limit=100
        
        # 4. Sentence creates annotation
        draft = sentence.create_annotation("manual")
        
        # 5. Draft persists itself (Active Record)
        draft.add_entity(0, 4, "PER").save()
        # → POST /projects/{id}/annotations
```

### Arquitectura de Objetos

```
NERClient
  ├─ get_project(id) → Project
  │
  └→ Project (Aggregate Root)
      ├─ id: str
      ├─ dataset_ref: str  ← from backend
      ├─ entity_classes: list
      │
      └─ get_dataset() → Dataset
          │
          └→ Dataset (Corpus)
              ├─ id: str
              ├─ lines_count: int
              │
              └─ sentences() → Iterator[Sentence]
                  │
                  └→ Sentence
                      ├─ index: int
                      ├─ text: str
                      │
                      └─ create_annotation(source) → AnnotationDraft
                          │
                          └→ AnnotationDraft (Active Record)
                              ├─ add_entity(...) → Self
                              └─ save() → None
```

---

## Consequences

### Positive

✅ **API fluida (method chaining)**
```python
# Fluent navigation
project = client.get_project("proj-123")
dataset = project.get_dataset()  # Knows dataset_ref
sentences = dataset.sentences()  # Knows dataset_id

# vs primitive obsession:
sentences = client.get_sentences(project_id, dataset_id)
```

✅ **Refleja dominio (DDD)**
```python
# Backend architecture:
# Project (1) → (1) Dataset (via dataset_ref)
# Dataset (1) → (N) Sentences

# Python client reflects this:
project.get_dataset()  # 1:1 (no parameter needed!)
dataset.sentences()    # 1:N
```

✅ **Menos errores**
```python
# ❌ Con primitivos: fácil equivocarse
client.save_annotation(draft, wrong_project_id)  # Ooops!

# ✅ Con rich objects: imposible
draft.save()  # Ya conoce su project_id
```

✅ **Context embedded**
```python
# Sentence knows its context
sentence.index           # Position in dataset
sentence.project_id      # Parent project
sentence._client         # For Active Record

# No redundancy:
draft = sentence.create_annotation("manual")
# NO necesita: draft = sentence.create_annotation("manual", project_id)
```

✅ **Active Record natural**
```python
# Objects self-persist (fluent)
draft.add_entity(0, 4, "PER") \
     .add_entity(14, 19, "ORG") \
     .save()

# vs procedural:
draft = create_draft()
add_entity(draft, 0, 4, "PER")
save_draft(draft, project_id, source, index)  # IDs repetidos
```

### Negative

⚠️ **Más clases**
- Antes: Solo NERClient
- Ahora: NERClient + Project + Dataset + Sentence + AnnotationDraft

**Mitigación**: Beneficio en usability > overhead

⚠️ **Referencias circulares potenciales**
- Sentence → Client → Sentence

**Mitigación**: Usar TYPE_CHECKING para evitar imports circulares

---

## Alternatives Considered

### Alternative 1: Primitive IDs everywhere

```python
for sentence_data in client.get_sentences(project_id, dataset_id):
    draft_id = client.create_annotation(
        project_id, sentence_data['index'], "manual"
    )
    client.add_entity(draft_id, 0, 4, "PER")
    client.save_annotation(draft_id, project_id)
```

**Rejected**: Verbose, error-prone, no fluent

### Alternative 2: DTOs sin comportamiento

```python
class ProjectDTO:
    def __init__(self, id, dataset_ref):
        self.id = id
        self.dataset_ref = dataset_ref

project = client.get_project("proj-123")
dataset = client.get_dataset(project.dataset_ref)  # Manual navigation
```

**Rejected**: No aprovecha OOP, sigue siendo primitivo

### Alternative 3: Builder pattern everywhere

```python
draft = AnnotationBuilder() \
    .for_project(project_id) \
    .for_sentence(sentence_index) \
    .with_source("manual") \
    .add_entity(0, 4, "PER") \
    .build()

client.save(draft)
```

**Rejected**: Verbose para uso simple

---

## Implementation Notes

### Cuándo usar Rich Objects

✅ **Entidades del dominio:**
- Project, Dataset, Sentence, AnnotationDraft
- Tienen identidad + comportamiento

✅ **Value Objects complejos:**
- Entity (start, end, label) - Pydantic model

❌ **Primitivos OK para:**
- IDs en URLs (string)
- Offsets/limits (int)
- Flags booleanos

### Lazy Loading

```python
class Project:
    @property
    def dataset(self) -> Dataset:
        """Lazy load dataset on first access."""
        if self._dataset is None:
            self._dataset = self.get_dataset()
        return self._dataset
```

**Beneficios:**
- Usuario puede escribir `project.dataset` (property)
- O `project.get_dataset()` (explicit method)
- Fetch solo cuando necesita (lazy)

### Active Record con Context

```python
class AnnotationDraft:
    def __init__(self, sentence, source, client):
        self._sentence = sentence  # Context
        self._source = source      # Context
        self._client = client      # For persistence
    
    def save(self):
        # Uses embedded context (no params needed)
        self._client.save_annotation(
            project_id=self._sentence._project_id,
            source=self._source,
            sentence_index=self._sentence.index,
            entities=self._entities
        )
```

---

## Related

- **ADR-005**: Active Record Pattern
- **ADR-006**: Aggregate Root (Project)
- **ADR-002**: Bridge/Adapter Pattern

---

## References

- Martin Fowler - "Refactoring" (Replace Data Value with Object)
- Eric Evans - "Domain-Driven Design" (Entities & Value Objects)
- GoF - "Active Record Pattern"

---

**Author**: Claude & Visiona  
**Last Updated**: 2025-12-17
