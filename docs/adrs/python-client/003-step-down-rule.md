# ADR-003: Step-down Rule (Levels of Abstraction)

**Date**: 2025-12-17  
**Status**: Accepted  
**Context**: Python Client Architecture

---

## Decision

Respetar estrictamente la **Step-down Rule** de Robert C. Martin:
- Cada función llama funciones un nivel más abajo
- Sin zigzag entre niveles
- Flujo descendente consistente

---

## Context

### Problema Original

Código violaba Step-down Rule (zigzag):

```python
# ❌ ANTES: Zigzag entre niveles
class Sentence:
    def get_annotation(self, source):
        # Nivel 3 (Domain) → Nivel 1 (HTTP) directamente
        data = self._client._fetch_annotation(...)  # HTTP call
        if not data:
            return None
        
        # Nivel 3 (Domain) otra vez
        draft = AnnotationDraft(...)
        return draft
```

**Flujo zigzag:**
```
Sentence (Domain) → HTTP → Domain → HTTP → Domain
  ↑                   ↓       ↑       ↓
  Nivel 3         Nivel 1  Nivel 3  Nivel 1
```

**Problemas:**
- Difícil entender (salta niveles)
- Difícil testear (niveles mezclados)
- Difícil mantener (cambios en cascada)

---

## Solution

### Arquitectura en 3 Niveles (Descendente)

```
Level 3: Domain Objects
  ├─ Project, Dataset, Sentence, AnnotationDraft
  └─ Hablan: business language (save, get, create)
     ↓
Level 2: NERClient (Adapter)
  ├─ Traduce: business ↔ HTTP
  └─ Unify + Parse + Handle
     ↓
Level 1: HTTPClient (Transport)
  ├─ Habla: HTTP/JSON only
  └─ Cada método = 1 endpoint OpenAPI
```

### Código Correcto

**Level 3 → Level 2:**
```python
class AnnotationDraft:
    def save(self):
        # Domain → Adapter (business language)
        self._client.save_annotation(
            project_id=self._sentence._project_id,
            source=self._source,
            sentence_index=self._sentence.index,
            entities=self._entities
        )
```

**Level 2 → Level 1:**
```python
class NERClient:
    def save_annotation(self, project_id, source, index, entities):
        # Adapter → Transport (HTTP language)
        payload = {"source": source, "entities": [...]}
        self._http.save_annotation(project_id, payload)
```

**Level 1 → External:**
```python
class HTTPClient:
    def save_annotation(self, project_id, payload):
        # Transport → API (HTTP call)
        self._session.post(
            f"{self._base_url}/projects/{project_id}/annotations",
            json=payload
        )
```

### Flujo Descendente

```
draft.save()                     [Level 3: Domain]
  ↓
client.save_annotation(...)      [Level 2: Adapter]
  ↓ (prepare payload)
  ↓ (call http)
http.save_annotation(...)        [Level 1: Transport]
  ↓
POST /annotations                [External: API]
```

**✅ Sin zigzag!**

---

## Consequences

### Positive

✅ **Código legible como artículo**
```python
# Lee de arriba a abajo, cada función un nivel más abajo
def annotate_sentence(sentence):
    draft = sentence.create_annotation("manual")  # Level 3
    draft.add_entity(0, 4, "PER")                # Level 3
    draft.save()                                  # Level 3 → 2 → 1
```

✅ **Fácil navegar código**
```python
# Quiero entender cómo se guarda una annotation:
# 1. Empiezo en draft.save() (Level 3)
# 2. Bajo a client.save_annotation() (Level 2)
# 3. Bajo a http.save_annotation() (Level 1)
# 4. Llegué al HTTP POST
```

✅ **Testing por nivel**
```python
# Test Level 3 (mock Level 2)
draft = AnnotationDraft(..., client=MockNERClient())
draft.save()  # Solo testa Level 3

# Test Level 2 (mock Level 1)
client = NERClient(http_client=MockHTTPClient())
client.save_annotation(...)  # Solo testa Level 2

# Test Level 1 (mock requests)
http = HTTPClient(base_url)
http.save_annotation(...)  # Solo testa Level 1
```

✅ **Cambios localizados**
```python
# Cambiar HTTP → solo Level 1
# Cambiar parseo → solo Level 2
# Cambiar business → solo Level 3
```

### Negative

⚠️ **Más métodos intermedios**
- Antes: Domain → HTTP directo (1 llamada)
- Ahora: Domain → Adapter → HTTP (2 llamadas)

**Mitigación**: Beneficio en claridad > overhead mínimo

---

## Alternatives Considered

### Alternative 1: Direct HTTP calls en Domain

```python
class AnnotationDraft:
    def save(self):
        # Domain → HTTP directo
        requests.post(f"{self._base_url}/annotations", ...)
```

**Rejected**: Viola Step-down Rule, acopla Domain a HTTP

### Alternative 2: Pasar métodos por parámetro

```python
class AnnotationDraft:
    def __init__(self, ..., save_fn):
        self._save_fn = save_fn
    
    def save(self):
        self._save_fn(self._entities)
```

**Rejected**: Complicado, no idiomatic Python

### Alternative 3: Event-driven (publish/subscribe)

```python
class AnnotationDraft:
    def save(self):
        event_bus.publish("annotation.save", self)
```

**Rejected**: Overhead innecesario para cliente simple

---

## Implementation Guidelines

### Regla: Cada capa habla su lenguaje

**Level 3 (Domain):**
```python
# ✅ Habla: business operations
draft.save()
project.get_dataset()
sentence.create_annotation("manual")

# ❌ NO habla: HTTP
requests.post(...)
response.status_code
```

**Level 2 (Adapter):**
```python
# ✅ Habla: business + HTTP coordination
client.save_annotation(project_id, entities)
data = self._http.get_project(id)

# ❌ NO habla: business rules
if not project.is_valid():  # ← Esto va en Domain
```

**Level 1 (Transport):**
```python
# ✅ Habla: HTTP/JSON
self._session.post(url, json=payload)
response.raise_for_status()

# ❌ NO habla: domain objects
return Project(...)  # ← Esto va en Adapter
```

### Regla: Una función = un nivel de abstracción

```python
# ✅ BIEN: Todo en mismo nivel
def save_annotation(self, project_id, source, index, entities):
    payload = self._prepare_payload(source, index, entities)  # Level 2
    self._http.save_annotation(project_id, payload)           # Level 2 → 1
    
# ❌ MAL: Mezcla niveles
def save_annotation(self, project_id, source, index, entities):
    payload = {"source": source, "entities": [...]}           # Detalle bajo
    self._http.save_annotation(project_id, payload)           # Nivel medio
    print(f"Saved {len(entities)} entities")                  # Nivel alto
```

---

## Verification Checklist

Para verificar Step-down Rule:

- [ ] ¿Cada método llama métodos un nivel más abajo?
- [ ] ¿Sin saltos de 2+ niveles?
- [ ] ¿Sin zigzag (arriba → abajo → arriba)?
- [ ] ¿Cada capa habla su lenguaje consistentemente?
- [ ] ¿Tests mockeables por nivel?

---

## Related

- **ADR-001**: HTTP Client Separation
- **ADR-002**: Bridge/Adapter Pattern
- **ARCHITECTURE.md**: Diagrama de capas completo

---

## References

- Robert C. Martin - "Clean Code" (Chapter 3: Functions)
- Robert C. Martin - "Clean Architecture" (Dependency Rule)
- Manifesto Visiona - "ANNEX-007: Abstraction Level Discipline"

---

**Author**: Claude & Visiona  
**Last Updated**: 2025-12-17
