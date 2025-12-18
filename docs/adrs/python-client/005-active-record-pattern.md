# ADR-005: Active Record Pattern (Python Client)

**Date**: 2025-12-17  
**Status**: Accepted  
**Context**: Python Client Architecture

---

## Decision

Usar **Active Record Pattern**: objetos de dominio se persisten a sí mismos.

```python
draft.add_entity(0, 4, "PER")  # Muta objeto
draft.save()                    # Se persiste a sí mismo
```

**NO** usar Data Mapper o Repository Pattern para el cliente.

---

## Context

### Problema

¿Cómo manejar persistencia en objetos de dominio?

**Opciones:**
1. Active Record (objeto se persiste)
2. Data Mapper (servicio externo persiste)
3. Repository (colección abstracta)

---

## Solution

### Active Record con Client Inyectado

```python
class AnnotationDraft:
    """
    Mutable annotation draft (Builder + Active Record).
    """
    
    def __init__(self, sentence, source, client):
        self._sentence = sentence  # Context
        self._source = source
        self._client = client      # Inyectado para persistencia
        self._entities = []
    
    def add_entity(self, start, end, label):
        """Add entity (fluent)."""
        self._entities.append(Entity(start=start, end=end, label=label))
        return self  # Method chaining
    
    def save(self):
        """Save annotation (Active Record)."""
        # Objeto se persiste a sí mismo
        self._client.save_annotation(
            project_id=self._sentence._project_id,
            source=self._source,
            sentence_index=self._sentence.index,
            entities=self._entities
        )
```

### Flujo de Usuario

```python
# 1. Create draft
draft = sentence.create_annotation("manual")

# 2. Modify (mutable)
draft.add_entity(0, 4, "PER") \
     .add_entity(14, 19, "ORG")

# 3. Persist (Active Record)
draft.save()  # ← Objeto se persiste

# 4. Continue modifying
draft.add_entity(25, 30, "LOC")
draft.save()  # Save again
```

---

## Consequences

### Positive

✅ **API fluida**
```python
# Method chaining natural
draft.add_entity(0, 4, "PER") \
     .add_entity(14, 19, "ORG") \
     .save()

# vs Data Mapper:
draft.add_entity(0, 4, "PER")
draft.add_entity(14, 19, "ORG")
mapper.save(draft)  # External service
```

✅ **Self-documenting**
```python
# Clear what object does
draft.save()  # "Draft saves itself"

# vs external service:
annotation_service.persist(draft)  # Less clear
```

✅ **Context embedded**
```python
# Draft knows how to save itself
draft.save()  # No params needed!

# vs:
service.save(draft, project_id, source, index)  # Redundant
```

✅ **Pythonic**
```python
# Similar a:
file.write("data")  # File saves itself
connection.commit()  # Connection commits itself
```

### Negative

⚠️ **Acopla dominio a infraestructura**
- Draft conoce Client (que conoce HTTP)

**Mitigación**: 
- Client es abstracción (interface)
- Fácil mockear para tests
- Trade-off aceptable para cliente (no backend)

⚠️ **Testing requiere mock client**
```python
# Necesita mock
draft = AnnotationDraft(..., client=MockClient())
draft.save()  # Llama mock

# vs Data Mapper:
draft = AnnotationDraft(...)
mapper.save(draft)  # Test mapper separado
```

**Mitigación**: Mocking es simple en Python

---

## Alternatives Considered

### Alternative 1: Data Mapper Pattern

```python
class AnnotationMapper:
    def save(self, draft, project_id, source, index):
        payload = self._to_json(draft)
        self._http.save_annotation(...)

# Usage:
draft = AnnotationDraft(...)
draft.add_entity(0, 4, "PER")
mapper.save(draft, project_id, source, index)
```

**Pros:**
- Separación completa domain/infraestructura
- Tests más puros

**Cons:**
- Menos fluido
- IDs repetidos
- Más clases

**Rejected**: Overhead innecesario para cliente

### Alternative 2: Repository Pattern

```python
class AnnotationRepository:
    def find_by_sentence(self, sentence, source): ...
    def save(self, annotation): ...

# Usage:
draft = repo.find_by_sentence(sentence, "manual")
draft.add_entity(0, 4, "PER")
repo.save(draft)
```

**Pros:**
- Abstracción colección
- Queries centralizados

**Cons:**
- Overkill para cliente HTTP
- Más complejidad

**Rejected**: No necesario para este caso

### Alternative 3: Hybrid (save via parameter)

```python
class AnnotationDraft:
    def save(self, saver):
        saver.save_annotation(self)

# Usage:
draft.save(client)
```

**Pros:**
- Menos acoplamiento
- Flexible

**Cons:**
- Menos fluido
- Usuario debe pasar saver

**Rejected**: Menos intuitivo

---

## Implementation Guidelines

### Cuándo usar Active Record

✅ **Objetos mutables con persistencia:**
- AnnotationDraft
- (Future) ProjectBuilder

❌ **Objetos inmutables:**
- Sentence (read-only from backend)
- Entity (value object, Pydantic frozen)

❌ **Objetos sin persistencia:**
- Config objects
- DTOs temporales

### Client Injection

```python
class Sentence:
    def __init__(self, index, text, project_id, client):
        self._client = client  # Inyectado
    
    def create_annotation(self, source):
        # Factory inyecta client
        return AnnotationDraft(self, source, self._client)
```

**Beneficios:**
- Client fluye de arriba a abajo
- Usuario no ve client injection
- Active Record funciona transparente

### Testing

```python
# Mock client para tests
class MockNERClient:
    def __init__(self):
        self.saved_annotations = []
    
    def save_annotation(self, **kwargs):
        self.saved_annotations.append(kwargs)

# Test
client = MockNERClient()
sentence = Sentence(..., client=client)
draft = sentence.create_annotation("manual")
draft.add_entity(0, 4, "PER")
draft.save()

assert len(client.saved_annotations) == 1
assert client.saved_annotations[0]['entities'][0].label == "PER"
```

---

## Comparison

| Pattern | Fluent | Testable | Complexity | Coupling |
|---------|--------|----------|------------|----------|
| Active Record | ✅ High | ✅ Good | ✅ Low | ⚠️ Medium |
| Data Mapper | ⚠️ Medium | ✅ Excellent | ⚠️ Medium | ✅ Low |
| Repository | ⚠️ Medium | ✅ Good | ❌ High | ✅ Low |

**Para cliente HTTP:** Active Record wins (fluency > pure domain)

**Para backend Go:** Data Mapper better (purity > fluency)

---

## Related

- **ADR-004**: Rich Object Navigation
- **ADR-002**: Bridge/Adapter Pattern
- Backend **ADR-002**: Active Record Pattern (Go implementation)

---

## References

- Martin Fowler - "Patterns of Enterprise Application Architecture" (Active Record)
- Rails - Active Record implementation
- Django - ORM (similar pattern)

---

**Author**: Claude & Visiona  
**Last Updated**: 2025-12-17
