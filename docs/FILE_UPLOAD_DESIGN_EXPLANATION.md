# Por Qué Sí: File Upload con Multi-formato

**Pregunta:** ¿Por qué no podríamos dejar que el upload endpoint acepte JSON o raw txt, y pasar el file directamente al objeto domain canalizándolo hasta el HTTP client?

**Respuesta:** ¡SÍ PODEMOS y DEBEMOS! Aquí está el por qué y el cómo.

---

## 🎯 Respuesta Corta

**Ambas propuestas son CORRECTAS y se alinean con nuestra arquitectura:**

1. ✅ **Backend debe aceptar múltiples formatos** (JSON + raw txt via Content-Type)
2. ✅ **Domain object puede recibir file** y canalizarlo (respeta Step-down Rule)

---

## 📊 Comparación: Antes vs Después

### ❌ Diseño Actual (Verbose)

```python
# Usuario debe manejar file
with open("corpus.txt", "r", encoding="utf-8") as f:
    sentences = [line.strip() for line in f if line.strip()]

dataset.upload_sentences(sentences)  # Solo acepta list
```

**Problemas:**
- Usuario maneja encoding
- Usuario parsea formato
- Código repetido en cada proyecto
- No aprovecha capacidades del backend

---

### ✅ Diseño Propuesto (Clean)

```python
# 1. Upload desde file path (auto-detect formato)
dataset.upload_from_file("corpus.txt")   # text/plain
dataset.upload_from_file("corpus.json")  # application/json

# 2. Upload desde list (backwards compatible)
dataset.upload_sentences(["Sent 1.", "Sent 2."])

# 3. Upload desde file object (futuro)
with open("corpus.txt") as f:
    dataset.upload_from_file(f)
```

**Beneficios:**
- ✅ Una línea de código
- ✅ Auto-detecta formato
- ✅ Valida encoding temprano (fail fast)
- ✅ Backwards compatible

---

## 🏗️ Arquitectura: Flujo del File a través de Capas

```
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 4: USER CODE (Caller)                                 │
│                                                              │
│   dataset.upload_from_file("corpus.txt")                    │
│                                                              │
│   Knows: File path                                          │
│   Doesn't know: HTTP, encoding, format                      │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 3: DOMAIN (dataset.py)                                │
│                                                              │
│   def upload_from_file(self, file_path):                    │
│       return self._client.upload_dataset_file(              │
│           self.id, self._project_id, file_path              │
│       )                                                      │
│                                                              │
│   Knows: Business operation ("upload to this dataset")      │
│   Delegates: To client (business adapter)                   │
│   Doesn't know: HTTP, parsing                               │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 2: ADAPTER (client.py - NERClient)                    │
│                                                              │
│   def upload_dataset_file(self, dataset_id, proj_id, path): │
│       # 1. UNIFY: Open file                                 │
│       file_path = Path(path)                                │
│                                                              │
│       # 2. PARSE: Detect format + read                      │
│       if file_path.suffix == '.txt':                        │
│           content = open(path, 'r', encoding='utf-8').read()│
│           return self._http.upload_dataset_raw(             │
│               dataset_id, content, "text/plain"             │
│           )                                                  │
│       elif file_path.suffix == '.json':                     │
│           data = json.load(open(path))                      │
│           return self._http.upload_dataset_json(            │
│               dataset_id, data                              │
│           )                                                  │
│                                                              │
│       # 3. HANDLE: File errors                              │
│       except FileNotFoundError: raise ...                   │
│                                                              │
│   Knows: File formats, encoding, parsing                    │
│   Translates: File → HTTP payload                           │
│   Delegates: To http_client (transport)                     │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 1: TRANSPORT (http_client.py)                         │
│                                                              │
│   def upload_dataset_raw(self, dataset_id, content, ctype): │
│       response = self._session.post(                        │
│           f"{self._base_url}/datasets/{dataset_id}/upload", │
│           data=content.encode('utf-8'),                     │
│           headers={"Content-Type": ctype}                   │
│       )                                                      │
│                                                              │
│   def upload_dataset_json(self, dataset_id, payload):       │
│       response = self._session.post(                        │
│           f"{self._base_url}/datasets/{dataset_id}/upload", │
│           json=payload  # Auto-sets Content-Type            │
│       )                                                      │
│                                                              │
│   Knows: HTTP methods, Content-Type headers                 │
│   Doesn't know: File formats, business logic                │
└─────────────────────────────────────────────────────────────┘
                              ↓
                    HTTP POST to Backend
```

---

## ✅ Por Qué SÍ Respetar Step-down Rule

**Cada nivel maneja UNA responsabilidad:**

| Level | Responsabilidad | Conocimiento |
|-------|-----------------|--------------|
| **User** | Indicar qué file | File path |
| **Domain** | Business operation | "Upload to this dataset" |
| **Adapter** | Traducir file → HTTP | File formats, encoding, parsing |
| **Transport** | HTTP POST | Content-Type headers, URLs |

**NO zigzag** ❌ (Domain → Transport directamente)  
**SÍ descenso** ✅ (Domain → Adapter → Transport)

---

## 🎨 Backend: Multi-formato via Content-Type

### Opción 1: Raw Text (text/plain)

```http
POST /api/v1/datasets/{id}/upload
Content-Type: text/plain

Patient John Smith was prescribed aspirin.
Diabetes mellitus type 2 diagnosis confirmed.
Dr. Sarah Johnson recommended metformin 500mg.
```

**Backend:**
```go
if contentType == "text/plain" {
    body, _ := io.ReadAll(r.Body)
    sentences := strings.Split(string(body), "\n")
    // Filter empty lines, append to dataset
}
```

---

### Opción 2: JSON Array (application/json)

```http
POST /api/v1/datasets/{id}/upload
Content-Type: application/json

{
  "sentences": [
    "Patient John Smith was prescribed aspirin.",
    "Diabetes mellitus type 2 diagnosis confirmed.",
    "Dr. Sarah Johnson recommended metformin 500mg."
  ]
}
```

**Backend:**
```go
if contentType == "application/json" {
    var payload struct {
        Sentences []string `json:"sentences"`
    }
    json.NewDecoder(r.Body).Decode(&payload)
    // Append to dataset
}
```

---

### ✅ Ventajas de Multi-formato

1. **text/plain:**
   - ✅ Más común (archivos .txt simples)
   - ✅ Portable (Unix philosophy: text streams)
   - ✅ Menor overhead (no JSON encoding)
   - ✅ Compatible con pipelines (`cat corpus.txt | curl ...`)

2. **application/json:**
   - ✅ Estructurado (futuro: metadata por sentence)
   - ✅ Compatible con APIs REST estándar
   - ✅ Fácil de parsear

3. **Backend:**
   - ✅ Auto-detecta via `Content-Type` header
   - ✅ Un solo endpoint para ambos formatos
   - ✅ Extensible (futuro: CSV, XML, etc.)

---

## 🔍 Análisis: ¿Domain puede conocer Files?

### Pregunta
> "¿No rompe la arquitectura que Domain conozca files?"

### Respuesta: NO, es ACEPTABLE

**Files son I/O boundary (límite del sistema):**

```
┌────────────────────────────────────────┐
│         SISTEMA (Python Client)        │
│                                        │
│  Domain ← File input (I/O boundary)   │
│  Domain → HTTP output (I/O boundary)  │
│                                        │
└────────────────────────────────────────┘
```

**Analogía con otros patterns:**
- ✅ Django ORM: `Model.objects.create()` - domain persiste
- ✅ SQLAlchemy: `session.add(obj)` - domain conoce DB
- ✅ Active Record: `obj.save()` - domain conoce persistence

**En nuestro caso:**
- ✅ `dataset.upload_from_file()` - domain conoce input boundary
- ✅ `draft.save()` - domain conoce output boundary (HTTP)

**Clave:** Domain NO hace I/O directamente, **DELEGA** al adapter:

```python
# ✅ CORRECTO - Domain delega
class Dataset:
    def upload_from_file(self, path):
        return self._client.upload_dataset_file(...)  # Delega

# ❌ INCORRECTO - Domain hace I/O directo
class Dataset:
    def upload_from_file(self, path):
        with open(path) as f:  # Domain abre file directamente
            requests.post(...)  # Domain hace HTTP directamente
```

---

## 🎓 Comparación con Patrones Conocidos

### Active Record (Rails, Laravel)

```ruby
# Ruby on Rails
user = User.new(name: "John")
user.save  # Object persists itself via DB
```

**Nuestro equivalente:**
```python
dataset = client.create_dataset(name="corpus")
dataset.upload_from_file("corpus.txt")  # Object loads itself from file
```

---

### Repository Pattern (DDD)

```python
# Repository handles persistence
user = User(name="John")
user_repository.save(user)
```

**Nuestro equivalente:**
```python
# Client (adapter) handles I/O
dataset = Dataset(id="...", client=client)
dataset.upload_from_file("corpus.txt")  # Delegates to client
```

---

## 🚀 Beneficios Concretos

### 1. User Experience (DX)

**Antes:**
```python
# 5 líneas, manejo manual de encoding
with open("corpus.txt", "r", encoding="utf-8") as f:
    lines = f.readlines()
    sentences = [line.strip() for line in lines if line.strip()]
dataset.upload_sentences(sentences)
```

**Después:**
```python
# 1 línea, auto-detect formato
dataset.upload_from_file("corpus.txt")
```

**Reducción:** 80% menos código

---

### 2. Error Handling (Fail Fast)

**Antes:**
```python
# Error en runtime (cuando HTTP falla)
sentences = ["Bad encoding: \x80\x81"]  # Invalid UTF-8
dataset.upload_sentences(sentences)  # Falla en HTTP POST
```

**Después:**
```python
# Error en load (cuando abre file)
dataset.upload_from_file("bad_encoding.txt")
# → Raises UnicodeDecodeError inmediatamente
```

**Beneficio:** Errors tempranos (load time) vs tardíos (runtime)

---

### 3. Backend Flexibility

```bash
# Opción 1: Desde Python client
dataset.upload_from_file("corpus.txt")

# Opción 2: Desde curl (texto plano)
curl -X POST \
  -H "Content-Type: text/plain" \
  --data-binary @corpus.txt \
  http://localhost:8080/datasets/{id}/upload

# Opción 3: Desde curl (JSON)
curl -X POST \
  -H "Content-Type: application/json" \
  -d '{"sentences": ["Sent 1", "Sent 2"]}' \
  http://localhost:8080/datasets/{id}/upload
```

**Beneficio:** API más flexible, múltiples clientes

---

## 📋 Implementación Step-by-Step

### Paso 1: Backend (Go)

```go
// handlers/dataset.go
func (h *DatasetHandler) Upload(w http.ResponseWriter, r *http.Request) {
    datasetID := chi.URLParam(r, "id")
    contentType := r.Header.Get("Content-Type")
    
    var sentences []string
    
    switch {
    case strings.HasPrefix(contentType, "text/plain"):
        // Raw text
        body, _ := io.ReadAll(r.Body)
        lines := strings.Split(string(body), "\n")
        for _, line := range lines {
            if trimmed := strings.TrimSpace(line); trimmed != "" {
                sentences = append(sentences, trimmed)
            }
        }
    
    case strings.HasPrefix(contentType, "application/json"):
        // JSON array
        var payload struct {
            Sentences []string `json:"sentences"`
        }
        json.NewDecoder(r.Body).Decode(&payload)
        sentences = payload.Sentences
    
    default:
        http.Error(w, "Unsupported Content-Type", 415)
        return
    }
    
    // Append to dataset
    result := h.datasetService.AppendSentences(datasetID, sentences)
    json.NewEncoder(w).Encode(result)
}
```

---

### Paso 2: HTTPClient (Python - Level 1)

```python
# care/ner/client/http_client.py

def upload_dataset_raw(self, dataset_id: str, content: str) -> dict:
    """Upload raw text (1 line = 1 sentence)."""
    response = self._session.post(
        f"{self._base_url}/datasets/{dataset_id}/upload",
        data=content.encode('utf-8'),
        headers={"Content-Type": "text/plain"}
    )
    response.raise_for_status()
    return response.json()

def upload_dataset_json(self, dataset_id: str, payload: dict) -> dict:
    """Upload JSON array."""
    response = self._session.post(
        f"{self._base_url}/datasets/{dataset_id}/upload",
        json=payload  # Auto Content-Type: application/json
    )
    response.raise_for_status()
    return response.json()
```

---

### Paso 3: NERClient (Python - Level 2)

```python
# care/ner/client/client.py

def upload_dataset_file(
    self,
    dataset_id: str,
    project_id: str,
    file_path: str | Path
) -> dict:
    """Upload from file (auto-detect format)."""
    file_path = Path(file_path)
    
    # HANDLE: Validate
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    try:
        # PARSE: Detect format
        if file_path.suffix == '.txt':
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            # UNIFY: Call http_client
            return self._http.upload_dataset_raw(dataset_id, content)
        
        elif file_path.suffix == '.json':
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return self._http.upload_dataset_json(dataset_id, data)
        
        else:
            raise ValueError(f"Unsupported format: {file_path.suffix}")
    
    except UnicodeDecodeError as e:
        raise ValueError(f"Invalid UTF-8: {e}")
```

---

### Paso 4: Dataset (Python - Level 3)

```python
# care/ner/client/dataset.py

class Dataset:
    def upload_from_file(self, file_path: str | Path) -> dict:
        """
        Upload sentences from file.
        
        Supports: .txt (text/plain), .json (application/json)
        """
        return self._client.upload_dataset_file(
            dataset_id=self.id,
            project_id=self._project_id,
            file_path=file_path
        )
    
    def upload_sentences(self, sentences: list[str]) -> dict:
        """Upload from list (backwards compatible)."""
        payload = {"sentences": sentences}
        return self._client._http.upload_dataset_json(
            dataset_id=self.id,
            payload=payload
        )
```

---

## 🎯 Resumen: Por Qué SÍ

| Pregunta | Respuesta |
|----------|-----------|
| **¿Backend puede aceptar múltiples formatos?** | ✅ SÍ - Via Content-Type (text/plain, application/json) |
| **¿Domain puede recibir file path?** | ✅ SÍ - Es I/O boundary (input del sistema) |
| **¿Respeta Step-down Rule?** | ✅ SÍ - Domain → Adapter → Transport |
| **¿Rompe Bridge Pattern?** | ❌ NO - Domain delega al adapter (no hace I/O directo) |
| **¿Beneficia al usuario?** | ✅ SÍ - 1 línea vs 5 líneas, auto-detect formato |
| **¿Fail fast?** | ✅ SÍ - File errors en load, no en runtime |

---

## 📚 Referencias

- **[ADR-002](adrs/python-client/002-bridge-adapter-pattern.md)** - Bridge Pattern
- **[ADR-003](adrs/python-client/003-step-down-rule.md)** - Step-down Rule
- **[ADR-006](adrs/python-client/006-file-upload-pattern.md)** - File Upload Pattern (NEW)

---

**Conclusión:** Ambas propuestas son CORRECTAS, se alinean con la arquitectura, y mejoran significativamente la experiencia del usuario. ✅

**Next Step:** Implementar! 🚀
