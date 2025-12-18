# ADR-001: HTTP Client Separation (Transport Layer)

**Date**: 2025-12-17  
**Status**: Accepted  
**Context**: Python Client Architecture

---

## Decision

Separar completamente el transporte HTTP (HTTPClient) de la lógica de negocio (NERClient).

**HTTPClient** = API Contract (conoce OpenAPI spec)
- Cada método = 1 endpoint
- Solo HTTP/JSON
- No domain objects

**NERClient** = Business Adapter
- Traduce business ↔ HTTP
- Parsea JSON ↔ Domain objects
- Maneja exceptions

---

## Context

### Problema Original

Código mezclaba HTTP y lógica de negocio:

```python
# ❌ ANTES: Mezclado
class NERClient:
    def sentences(self, ...):
        response = self._session.get(...)  # HTTP directo
        for s in response.json():
            yield Sentence(...)  # Parseo domain
```

**Problemas:**
- Viola Step-down Rule (zigzag entre niveles)
- Difícil testear (HTTP acoplado)
- Difícil cambiar backend (acoplado a requests)
- No escalable (cada método repite código HTTP)

---

## Solution

### Arquitectura en Capas

```
LEVEL 1: HTTPClient (Transport)
  ├─ get_project(id) → GET /projects/{id}
  ├─ get_dataset(id) → GET /datasets/{id}
  └─ get_sentences_chunk(id, offset, limit) → GET /datasets/{id}/chunk
  
LEVEL 2: NERClient (Adapter)
  ├─ get_project(id) → fetch + parse → Project
  ├─ get_dataset(id) → fetch + parse → Dataset
  └─ sentences(...) → fetch chunks + parse → Iterator[Sentence]
  
LEVEL 3: Domain Objects
  ├─ Project, Dataset, Sentence
  └─ Active Record (self-persist)
```

### Código Final

**HTTPClient (Transport):**
```python
class HTTPClient:
    """Knows OpenAPI spec - each method = 1 endpoint."""
    
    def get_project(self, project_id: str) -> dict:
        """GET /projects/{id} → JSON"""
        response = self._session.get(f"{self._base_url}/projects/{project_id}")
        response.raise_for_status()
        return response.json()
```

**NERClient (Adapter):**
```python
class NERClient:
    """Adapts HTTP ↔ Domain."""
    
    def get_project(self, project_id: str) -> Project:
        """Fetch + parse → Project object."""
        # 1. Unify: call HTTPClient
        data = self._http.get_project(project_id)
        
        # 2. Parse: JSON → Domain
        return Project(
            id=data['id'],
            dataset_ref=data['dataset_ref'],
            client=self
        )
```

---

## Consequences

### Positive

✅ **Step-down Rule respetada**
- No zigzag entre niveles
- Cada capa habla su lenguaje

✅ **Fácil testear**
```python
# Mock HTTPClient (nivel bajo)
http = MockHTTPClient()
client = NERClient(http_client=http)

# O mock NERClient (nivel alto)
client = MockNERClient()
sentence = Sentence(..., client=client)
```

✅ **Fácil cambiar backend**
```python
# HTTP Backend (actual)
http = HTTPClient(base_url)

# Future: Implementar otro transport
http = GRPCClient(...)
http = MCPClient(...)
http = FileClient(...)

# Domain code sin cambios!
```

✅ **Fácil agregar endpoints**
```python
# 1. Agregar a HTTPClient (API contract)
def delete_annotation(self, project_id, annotation_id):
    return self.delete(f"/projects/{project_id}/annotations/{annotation_id}")

# 2. Agregar a NERClient (business adapter)
def delete_annotation(self, project_id, annotation_id):
    self._http.delete_annotation(project_id, annotation_id)
```

### Negative

⚠️ **Más archivos**
- Antes: 1 archivo (client.py)
- Ahora: 2 archivos (http_client.py + client.py)

**Mitigación**: Beneficio vale la pena (testability + maintainability)

⚠️ **Indirección extra**
- Llamada pasa por 2 capas en lugar de 1

**Mitigación**: Performance NO es problema (I/O bound, no CPU)

---

## Alternatives Considered

### Alternative 1: Generic HTTP wrapper

```python
class HTTPClient:
    def get(self, url): ...
    def post(self, url, data): ...
```

**Rejected**: Demasiado genérico, no captura API contract

### Alternative 2: Requests directo en NERClient

```python
class NERClient:
    def get_project(self, id):
        return requests.get(f"{self.base_url}/projects/{id}").json()
```

**Rejected**: Acopla HTTP con negocio, no testeable

### Alternative 3: HTTPClient con business logic

```python
class HTTPClient:
    def get_project(self, id) -> Project:  # Retorna domain object
        data = self._session.get(...).json()
        return Project(...)  # Parsea aquí
```

**Rejected**: HTTPClient no debe conocer domain objects

---

## Implementation Notes

### Responsabilidades Claras

**HTTPClient (Level 1):**
- ✅ Conoce: OpenAPI endpoints, HTTP methods, payloads
- ✅ Retorna: JSON (dict/list)
- ❌ NO conoce: Domain objects (Project, Dataset)

**NERClient (Level 2):**
- ✅ Conoce: Domain objects, business operations
- ✅ Traduce: JSON ↔ Domain
- ❌ NO conoce: URLs, HTTP status codes

**Domain Objects (Level 3):**
- ✅ Conoce: Business rules, self-persistence
- ❌ NO conoce: HTTP, JSON, transport

### Flujo Típico

```python
# User
project = client.get_project("proj-123")

# NERClient (Level 2)
def get_project(self, id):
    data = self._http.get_project(id)  # → Level 1
    return Project(id=data['id'], ...)  # Parse → Level 3

# HTTPClient (Level 1)
def get_project(self, id):
    response = self._session.get(f"/projects/{id}")
    return response.json()  # Raw JSON
```

---

## Related

- **ADR-002**: Bridge Pattern (NERClient como adaptador)
- **ADR-003**: Step-down Rule (niveles de abstracción)
- **ARCHITECTURE.md**: Diagrama completo de capas

---

## References

- Robert C. Martin - "Clean Architecture" (Dependency Rule)
- Martin Fowler - "Gateway Pattern" (similar concept)
- GoF - "Adapter Pattern"
- Manifesto Visiona - "Complejidad por diseño"

---

**Author**: Claude & Visiona  
**Reviewers**: N/A  
**Last Updated**: 2025-12-17
