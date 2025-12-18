# ADR-006: File Upload Pattern (Multi-format Support)

**Status:** Proposed  
**Date:** 2025-12-17  
**Deciders:** Architecture Team  
**Related:** ADR-002 (Bridge Pattern), ADR-003 (Step-down Rule)

---

## Context and Problem Statement

When uploading sentences to a dataset, users might have data in different formats:
- **Raw text file** (`.txt`) - 1 sentence per line (most common, simple)
- **JSON array** - Structured data with metadata
- **In-memory list** - Already loaded in Python

**Current design** forces users to:
1. Read file themselves
2. Parse into list
3. Pass list to API

**Questions:**
1. ¿Por qué no permitir que el endpoint acepte múltiples formatos (JSON o raw txt)?
2. ¿Por qué no pasar el file directamente al objeto domain y canalizarlo hasta HTTP client?

---

## Decision Drivers

**From Visiona Manifesto:**
- ✅ **Simple para leer** - User code should be minimal
- ✅ **Pragmatismo > Purismo** - Support common use cases
- ✅ **Fail inmediato** - Validate at load (file errors early)

**Architecture Patterns:**
- ✅ **Step-down Rule** (ADR-003) - Each level one abstraction
- ✅ **Bridge Pattern** (ADR-002) - Domain → Adapter → Transport
- ✅ **Rich Objects** (ADR-004) - Objects handle their operations

**User Experience:**
```python
# ❌ Current (verbose, file handling in user code)
with open("corpus.txt") as f:
    sentences = [line.strip() for line in f if line.strip()]
dataset.upload_sentences(sentences)

# ✅ Proposed (cleaner, file handling in domain)
dataset.upload_from_file("corpus.txt")  # Auto-detects format
```

---

## Considered Options

### Option 1: Keep Current (User handles files)

**Pros:**
- ✅ Simple implementation
- ✅ Clear separation (domain doesn't know files)

**Cons:**
- ❌ Verbose user code
- ❌ User must handle encoding, parsing
- ❌ Repeated code across users

---

### Option 2: Domain accepts files + lists (RECOMMENDED)

**Pros:**
- ✅ Clean user API
- ✅ Support multiple formats (txt, json, list)
- ✅ Respects Step-down Rule (domain → adapter → transport)
- ✅ File validation at domain boundary (fail fast)
- ✅ Pragmatic (common use case)

**Cons:**
- ⚠️ Domain knows about files (acceptable - it's input/output)

---

### Option 3: Separate FileDataset class

**Pros:**
- ✅ Pure domain (no file knowledge)

**Cons:**
- ❌ Over-engineered for simple use case
- ❌ More classes to maintain

---

## Decision

**Chosen Option:** **Option 2 - Domain accepts files + lists**

### Rationale

**1. Backend API should accept multiple Content-Types:**

```http
# Raw text (1 line = 1 sentence)
POST /api/v1/datasets/{id}/upload
Content-Type: text/plain

Patient John Smith was prescribed aspirin.
Diabetes mellitus type 2 diagnosis confirmed.

# JSON array (structured)
POST /api/v1/datasets/{id}/upload
Content-Type: application/json

{
  "sentences": [
    "Patient John Smith was prescribed aspirin.",
    "Diabetes mellitus type 2 diagnosis confirmed."
  ]
}
```

**Why multiple formats?**
- ✅ Text files most common (simpler, portable)
- ✅ JSON for metadata (future: line IDs, attributes)
- ✅ Backend detects via `Content-Type` header

---

**2. Python Client should support multiple input types:**

```python
# Option A: From file path (auto-detect format)
dataset.upload_from_file("corpus.txt")  # text/plain
dataset.upload_from_file("corpus.json")  # application/json

# Option B: From file object
with open("corpus.txt") as f:
    dataset.upload_from_file(f)  # Reads + sends

# Option C: From list (current)
sentences = ["Sentence 1.", "Sentence 2."]
dataset.upload_sentences(sentences)  # Backwards compatible
```

---

**3. File flows through layers (respects Step-down Rule):**

```
USER CODE (Level 4)
  ↓
  dataset.upload_from_file("corpus.txt")

DOMAIN (Level 3) - dataset.py
  ↓ Knows: File path, validation
  ↓ Does: Open file, detect format, validate encoding
  ↓ Delegates to: client (business operation)
  
  self._client.upload_dataset_file(self.id, self._project_id, file_path)

ADAPTER (Level 2) - client.py (NERClient)
  ↓ Knows: How to read file, prepare payload
  ↓ Does: Read file, detect format, build HTTP payload
  ↓ Delegates to: http_client (transport)
  
  1. UNIFY: Open file, read lines/json
  2. PARSE: Detect format (txt vs json)
  3. HANDLE: File errors, encoding errors
  
  if file_path.endswith('.txt'):
      content = open(file_path).read()  # Raw text
      http_client.upload_dataset_raw(dataset_id, content, content_type="text/plain")
  elif file_path.endswith('.json'):
      data = json.load(open(file_path))
      http_client.upload_dataset_json(dataset_id, data)

TRANSPORT (Level 1) - http_client.py
  ↓ Knows: HTTP methods, Content-Type headers
  ↓ Does: POST with correct headers
  
  def upload_dataset_raw(self, dataset_id, content, content_type):
      response = self._session.post(
          f"{self._base_url}/datasets/{dataset_id}/upload",
          data=content,  # Raw bytes/string
          headers={"Content-Type": content_type}
      )
  
  def upload_dataset_json(self, dataset_id, payload):
      response = self._session.post(
          f"{self._base_url}/datasets/{dataset_id}/upload",
          json=payload  # requests sets Content-Type: application/json
      )
```

---

## Implementation

### 1. Backend API (Go)

```go
// POST /api/v1/datasets/{id}/upload
func (h *DatasetHandler) Upload(w http.ResponseWriter, r *http.Request) {
    contentType := r.Header.Get("Content-Type")
    
    switch {
    case strings.HasPrefix(contentType, "text/plain"):
        // Raw text - 1 line = 1 sentence
        body, _ := io.ReadAll(r.Body)
        sentences := strings.Split(string(body), "\n")
        // Filter empty, append to dataset
        
    case strings.HasPrefix(contentType, "application/json"):
        // JSON array
        var payload struct {
            Sentences []string `json:"sentences"`
        }
        json.NewDecoder(r.Body).Decode(&payload)
        // Append to dataset
        
    default:
        http.Error(w, "Unsupported Content-Type", http.StatusUnsupportedMediaType)
    }
}
```

---

### 2. HTTPClient (Level 1) - Transport

```python
# care/ner/client/http_client.py

def upload_dataset_raw(
    self, 
    dataset_id: str, 
    content: str, 
    content_type: str = "text/plain"
) -> dict:
    """
    Upload raw text content to dataset.
    
    Args:
        dataset_id: Dataset UUID
        content: Raw text (1 sentence per line)
        content_type: MIME type (text/plain)
    
    Returns:
        {"lines_added": int, "lines_count": int}
    """
    response = self._session.post(
        f"{self._base_url}/datasets/{dataset_id}/upload",
        data=content.encode('utf-8'),
        headers={"Content-Type": content_type}
    )
    response.raise_for_status()
    return response.json()


def upload_dataset_json(
    self, 
    dataset_id: str, 
    payload: dict
) -> dict:
    """
    Upload sentences as JSON array.
    
    Args:
        dataset_id: Dataset UUID
        payload: {"sentences": ["sent1", "sent2", ...]}
    
    Returns:
        {"lines_added": int, "lines_count": int}
    """
    response = self._session.post(
        f"{self._base_url}/datasets/{dataset_id}/upload",
        json=payload  # requests sets Content-Type: application/json
    )
    response.raise_for_status()
    return response.json()
```

---

### 3. NERClient (Level 2) - Adapter (Unify + Parse + Handle)

```python
# care/ner/client/client.py

def upload_dataset_file(
    self,
    dataset_id: str,
    project_id: str,
    file_path: str | Path
) -> dict:
    """
    Upload sentences from file (auto-detect format).
    
    Supports:
    - .txt (1 sentence per line, UTF-8)
    - .json ({"sentences": [...]})
    
    Args:
        dataset_id: Dataset UUID
        project_id: Project UUID (for context)
        file_path: Path to file
    
    Returns:
        {"lines_added": int, "lines_count": int}
    
    Raises:
        FileNotFoundError: File doesn't exist
        UnicodeDecodeError: Invalid encoding
        APIError: HTTP error
    """
    file_path = Path(file_path)
    
    # 3. HANDLE: Validate file exists
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    try:
        # 2. PARSE: Detect format + read
        if file_path.suffix == '.txt':
            # Raw text format
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 1. UNIFY: Call http_client
            return self._http.upload_dataset_raw(
                dataset_id=dataset_id,
                content=content,
                content_type="text/plain"
            )
        
        elif file_path.suffix == '.json':
            # JSON format
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 1. UNIFY: Call http_client
            return self._http.upload_dataset_json(
                dataset_id=dataset_id,
                payload=data
            )
        
        else:
            raise ValueError(f"Unsupported file format: {file_path.suffix}")
    
    except UnicodeDecodeError as e:
        # 3. HANDLE: Encoding errors
        raise ValueError(f"Invalid UTF-8 encoding in {file_path}: {e}")
    except APIError:
        # 3. HANDLE: Re-raise API errors
        raise


def upload_dataset_sentences(
    self,
    dataset_id: str,
    project_id: str,
    sentences: list[str]
) -> dict:
    """
    Upload sentences from list (backwards compatible).
    
    Args:
        dataset_id: Dataset UUID
        project_id: Project UUID
        sentences: List of sentence strings
    
    Returns:
        {"lines_added": int, "lines_count": int}
    """
    # 2. PARSE: Build payload
    payload = {"sentences": sentences}
    
    # 1. UNIFY: Call http_client
    return self._http.upload_dataset_json(
        dataset_id=dataset_id,
        payload=payload
    )
```

---

### 4. Dataset (Level 3) - Domain

```python
# care/ner/client/dataset.py

class Dataset:
    """
    Dataset domain object (corpus of sentences).
    """
    
    def __init__(
        self,
        id: str,
        project_id: str,
        name: str,
        client: 'NERClient'
    ):
        self.id = id
        self._project_id = project_id
        self.name = name
        self._client = client
    
    def upload_from_file(self, file_path: str | Path) -> dict:
        """
        Upload sentences from file (auto-detect format).
        
        Supported formats:
        - .txt: 1 sentence per line (UTF-8)
        - .json: {"sentences": [...]}
        
        Args:
            file_path: Path to file
        
        Returns:
            {"lines_added": int, "lines_count": int}
        
        Example:
            dataset.upload_from_file("corpus.txt")
            dataset.upload_from_file("corpus.json")
        """
        # Domain delegates to client (business operation)
        return self._client.upload_dataset_file(
            dataset_id=self.id,
            project_id=self._project_id,
            file_path=file_path
        )
    
    def upload_sentences(self, sentences: list[str]) -> dict:
        """
        Upload sentences from list (backwards compatible).
        
        Args:
            sentences: List of sentence strings
        
        Returns:
            {"lines_added": int, "lines_count": int}
        
        Example:
            dataset.upload_sentences(["Sent 1.", "Sent 2."])
        """
        return self._client.upload_dataset_sentences(
            dataset_id=self.id,
            project_id=self._project_id,
            sentences=sentences
        )
```

---

## User API (Clean!)

```python
from care.ner.client import NERClient

with NERClient("http://localhost:8080") as client:
    project = client.create_project(name="medical-ner", entity_classes=[...])
    dataset = client.create_dataset(name="corpus")
    
    # ✅ Option 1: Upload from file path (auto-detect format)
    dataset.upload_from_file("data/corpus.txt")  # text/plain
    dataset.upload_from_file("data/corpus.json")  # application/json
    
    # ✅ Option 2: Upload from list (backwards compatible)
    sentences = ["Sentence 1.", "Sentence 2."]
    dataset.upload_sentences(sentences)
    
    # ✅ Option 3: Upload with file object (future)
    with open("corpus.txt") as f:
        dataset.upload_from_file(f)
    
    # Link + annotate
    project.link_dataset(dataset.id)
    for sentence in project.dataset.sentences():
        ...
```

---

## Benefits

### 1. **Backend: Multi-format Support**
- ✅ Text files (most common, simple)
- ✅ JSON (structured, metadata)
- ✅ Auto-detect via `Content-Type` header
- ✅ Portable (Unix philosophy: text streams)

### 2. **Client: Clean User API**
- ✅ `dataset.upload_from_file("corpus.txt")` - one line!
- ✅ Auto-detect format (.txt vs .json)
- ✅ Backwards compatible (`upload_sentences([...])`)
- ✅ File validation at domain boundary (fail fast)

### 3. **Architecture: Respects Patterns**
- ✅ **Step-down Rule** - Domain → Adapter → Transport
- ✅ **Bridge Pattern** - Domain delegates to client
- ✅ **Active Record** - Object handles its operations
- ✅ **Fail Fast** - File errors at load (not runtime)

### 4. **Developer Experience**
- ✅ Less boilerplate (no file handling in user code)
- ✅ Clear error messages (file not found, encoding error)
- ✅ Type hints (`str | Path`)
- ✅ Docstrings with examples

---

## Consequences

### Positive
- ✅ Cleaner user API
- ✅ Supports common use cases
- ✅ Respects architecture patterns
- ✅ Backend more flexible

### Negative
- ⚠️ Domain knows about files (acceptable - it's I/O)
- ⚠️ More code in adapter (UNIFY + PARSE + HANDLE file)

### Neutral
- ℹ️ Backwards compatible (keep `upload_sentences`)
- ℹ️ Backend needs Content-Type detection

---

## Validation

```python
# Test: Upload txt file
dataset.upload_from_file("corpus.txt")
# → Content-Type: text/plain
# → Backend splits by \n

# Test: Upload json file
dataset.upload_from_file("corpus.json")
# → Content-Type: application/json
# → Backend parses JSON

# Test: File not found
dataset.upload_from_file("missing.txt")
# → Raises FileNotFoundError (fail fast!)

# Test: Invalid encoding
dataset.upload_from_file("latin1.txt")
# → Raises UnicodeDecodeError (fail fast!)

# Test: List (backwards compatible)
dataset.upload_sentences(["A", "B"])
# → Same as before
```

---

## Alignment with Visiona Manifesto

**Complejidad por Diseño** ✅
- File handling in adapter (not scattered in user code)
- Multi-format support (pragmatic)

**Simple para leer** ✅
- One line: `dataset.upload_from_file("corpus.txt")`
- Clear, self-documenting

**Fail inmediato** ✅
- File validation at load (domain boundary)
- Encoding errors early (not at HTTP call)

**Pragmatismo > Purismo** ✅
- Domain can know about files (it's I/O boundary)
- Support common use case (uploading files)

---

## Related ADRs

- **[ADR-002](002-bridge-adapter-pattern.md)** - Bridge Pattern (UNIFY + PARSE + HANDLE)
- **[ADR-003](003-step-down-rule.md)** - Step-down Rule (respects levels)
- **[ADR-004](004-rich-object-navigation.md)** - Rich Objects (dataset handles upload)

---

## References

- **Python file handling:** `pathlib.Path`, encoding detection
- **HTTP Content-Type:** RFC 2616 (text/plain, application/json)
- **Unix philosophy:** Text streams as universal interface

---

**Status:** Proposed (ready for implementation)  
**Next Steps:**
1. Implement backend Content-Type detection
2. Add `upload_dataset_raw()` + `upload_dataset_json()` to HTTPClient
3. Add `upload_dataset_file()` to NERClient
4. Add `upload_from_file()` to Dataset
5. Update docs + examples
