# ADR-002: Bridge/Adapter Pattern (NERClient)

**Date**: 2025-12-17  
**Status**: Accepted  
**Context**: Python Client Architecture

---

## Decision

NERClient actúa como **Adapter** entre HTTPClient (transport) y Domain objects (business).

**3 Responsabilidades clave:**
1. **UNIFY** (wrapper): Llamar http_client con parámetros correctos
2. **PARSE** (hydrate): Convertir JSON ↔ Domain objects
3. **HANDLE** (exceptions): Atrapar y unificar errores

---

## Context

### Problema

¿Qué hace NERClient? ¿Solo wrapper de HTTP o tiene lógica?

**Opciones confusas:**
- ❌ Solo wrapper genérico (get/post): Muy simplista
- ❌ Business logic compleja: Responsabilidades mezcladas
- ✅ **Adapter pattern**: Traduce entre capas

---

## Solution

### NERClient = Adapter con 3 Tareas

```python
class NERClient:
    """
    Business Adapter - unifies + parses + handles.
    
    Bridge between HTTPClient (API) and Domain objects.
    """
    
    def sentences(self, project_id, dataset_id, offset, limit):
        # 1. UNIFY: Call HTTP with correct params
        try:
            data = self._http.get_sentences_chunk(
                dataset_id=dataset_id,
                offset=offset,
                limit=limit
            )
        except APIError:
            # 3. HANDLE: Re-raise unified exception
            raise
        
        # 2. PARSE: JSON → Domain objects
        for s in data:
            yield Sentence(
                index=s['index'],
                text=s['text'],
                project_id=project_id,
                client=self  # Inject for Active Record
            )
```

### Flujo Completo

```
Domain (Level 3): draft.save()
  ↓ speaks business
NERClient (Level 2): save_annotation(entities)
  ├─ 1. Unify: call http_client.save_annotation()
  ├─ 2. Parse: Entity objects → JSON payload
  └─ 3. Handle: catch APIError, re-raise
  ↓ speaks HTTP
HTTPClient (Level 1): POST /annotations
```

---

## Consequences

### Positive

✅ **Responsabilidades claras**
```python
# HTTPClient: "Qué dice la API"
http.get_project(id)  # GET /projects/{id}

# NERClient: "Qué necesita el negocio"
client.get_project(id)  # fetch + parse → Project object

# Domain: "Qué hace la aplicación"
project.get_dataset()  # navigate
```

✅ **Fácil adaptar a otros backends**
```python
# Cambiar HTTPClient sin cambiar NERClient
http = GRPCClient(...)  # Implementar mismo interface
client = NERClient(http_client=http)  # Sin cambios!
```

✅ **Testing granular**
```python
# Test HTTPClient (transport puro)
http = HTTPClient(base_url)
assert http.get_project("proj-123") == {"id": "proj-123", ...}

# Test NERClient (adaptación)
http = MockHTTPClient(returns={"id": "proj-123", ...})
client = NERClient(http_client=http)
project = client.get_project("proj-123")
assert isinstance(project, Project)

# Test Domain (business logic)
client = MockNERClient()
sentence = Sentence(..., client=client)
draft = sentence.create_annotation("manual")
assert isinstance(draft, AnnotationDraft)
```

✅ **Exceptions unificadas**
```python
# HTTPClient lanza APIError (requests.RequestException → APIError)
# NERClient re-lanza APIError
# Usuario solo ve APIError (no RequestException)
```

### Negative

⚠️ **Capa intermedia**
- Más código que wrapper directo

**Mitigación**: Beneficio en testing y maintainability

---

## Alternatives Considered

### Alternative 1: NERClient = HTTP Wrapper

```python
class NERClient:
    def get_project(self, id):
        return self._http.get_project(id)  # Solo wrapper
```

**Rejected**: No agrega valor, solo indirección

### Alternative 2: NERClient = Fat Client

```python
class NERClient:
    def get_project(self, id):
        # HTTP call
        data = self._http.get_project(id)
        
        # Business logic (validation, transformations)
        if not data.get('dataset_ref'):
            raise ValidationError(...)
        
        # Parse
        return Project(...)
```

**Rejected**: Mezcla adaptación con business logic

### Alternative 3: Repository Pattern

```python
class ProjectRepository:
    def find_by_id(self, id): ...
```

**Rejected**: Overhead innecesario para cliente HTTP simple

---

## Implementation Notes

### Cuándo usar cada responsabilidad

**1. UNIFY** - Siempre:
```python
# Coordinar llamadas a HTTPClient
data = self._http.get_sentences_chunk(...)
```

**2. PARSE** - Conversión JSON ↔ Domain:
```python
# Outbound: Domain → JSON
payload = {"entities": [e.model_dump() for e in entities]}

# Inbound: JSON → Domain
return Project(id=data['id'], dataset_ref=data['dataset_ref'])
```

**3. HANDLE** - Unificar exceptions:
```python
try:
    data = self._http.get_project(id)
except APIError:
    # Re-raise (ya unificada por HTTPClient)
    raise
```

### No hacer en NERClient

❌ **Business validation**
```python
# ❌ MAL
if not project.dataset_ref:
    raise ValueError("Missing dataset_ref")

# ✅ BIEN - validar en Domain (Project.__init__)
```

❌ **HTTP details**
```python
# ❌ MAL
if response.status_code == 404:
    return None

# ✅ BIEN - manejar en HTTPClient
```

---

## Related

- **ADR-001**: HTTP Client Separation
- **ADR-003**: Step-down Rule
- **ADR-005**: Active Record Pattern

---

## References

- GoF - "Adapter Pattern"
- Martin Fowler - "Gateway Pattern"
- Hexagonal Architecture - "Ports & Adapters"

---

**Author**: Claude & Visiona  
**Last Updated**: 2025-12-17
