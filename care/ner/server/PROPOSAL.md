Agent-native guidance for working with the NER Annotator API codebase.

**DESIGN PHASE** - Architecture documented, implementation not started yet.

**Current State:**
- Design docs complete in `docs/` directory
- Placeholder `main.py` (Python-based, migration to Go planned)
- Target architecture: Go + Gin/Fiber API server + Python ML workers

## Project Overview

**NER Annotator API** - Backend providing persistent storage, ML suggestions orchestration, and export for NER annotation tool.


**Core Design Philosophy:**
- **File-based storage as source of truth** - Git-friendly, portable, human-readable
- **Go for concurrency** - HTTP, worker pool management
- **Python for ML** - Subprocess workers (stdin/stdout JSON protocol)

**Tech Stack:** Go + Gin/Fiber + GORM + SQLite (API) | Python + SpaCy/Transformers (ML 
workers)

**Note:**:  **foundation** only manual annotation apply, worker pools and subprocess workers python not apply.



## Journeys - Api Flows

   - Phase 1: Manual annotation (foundation)

## Documentation

**docs/STORAGE-ARCHITECTURE.md**
**docs/FILE-SCHEMA.md** - File formats (project.json, sentences.txt, annotations.jsonl)


## Key Architectural Patterns

### 1. File-Based Storage (Source of Truth)

**Pattern:** Files on filesystem, NOT database as primary storage.

**Structure:** `projects/{name}/` contains `project.json`, `sentences.txt`, `annotations/` (versioned)

**Benefits:** Git version control, portability, human-readable, zero config

**See:** `docs/STORAGE-ARCHITECTURE.md` for complete rationale + implementation


### 2 Annotation Versioning (Multi-Source Annotations)

**Pattern:** Hierarchical `annotations/{source}/{version}.jsonl` structure

**Structure:**
```
annotations/
├── manifest.json              # Metadata registry
├── manual/{v1,v2,latest}.jsonl
├── spacy-base/{run1,run2,latest}.jsonl
└── consensus/{v1,latest}.jsonl
```

**Self-contained JSONL:** First line = `{"_meta": {...}}` (portable, no manifest dependency)

**Use Cases:** Iterative annotation, model predictions, inter-rater agreement, fine-tuning lineage

**See:** Complejidad por Diseño section below + `docs/FILE-SCHEMA.md` for complete spec

**Note:**:  **foundation** only manual annotation apply.




---

## Implementation Roadmap

**Phase 1:** Go API Foundation (FileStorage, HTTP handlers)


## Implementation Directives

✅ **Always write metadata header** (first line of JSONL) - Self-contained, portable files
✅ **Keep Python workers stateless** - Pure stdin/stdout communication, no shared state

❌ **NO changing storage philosophy** - Files = source of truth (core design decision)
❌ **NO skipping file writes** - Always append to JSONL, even in hybrid mode
❌ **NO breaking file format** - Schemas in FILE-SCHEMA.md are fixed
❌ **NO overwriting versions** - Create new (v1, v2, v3), preserve history
❌ **NO skipping metadata header** - Breaks portability (files must be self-contained)



---

## Complejidad por Diseño (Justificación)


### Annotation Versioning: Complejidad Real del Dominio

En workflows de mannual annotation para NER, necesitamos:

## Critical Design Decisions

### 1. Self-Contained JSONL with Metadata Header

**Rationale:** First line = `{"_meta": {...}}` makes files portable (copy file + sentences.txt = complete dataset)

**Trade-off:** Metadata duplicated (header + manifest.json) → **Ganancia:** Portability, robustness

**See:** `docs/FILE-SCHEMA.md` for complete spec


## Anti-Patterns (Avoid Always)

❌ **Database-first thinking** - Files are source of truth, SQLite is optional index (future)
❌ **Skipping metadata header** - Breaks portability (files must be self-contained)
❌ **Overwriting versions** - Create new (v1, v2, v3), preserve history
una ves generada la version seria equivalente a un tag de githug. solo podemos acutalizar corregir la latest version o current (similar al master).
❌ **Sentences / Dataset del Projecto** - en esta version fundacional evitaremos o simplificaremos los datasets pensandolos unicamente como appendeables. no se puede editar las lineas ni borrarlas una ves generada una version si se podra skipear de anotarla o ignorarla. en la annotation actual. y se podra agregar nuevas lineas al final. esto nos permitira al pasar linea o sentencia a sentencia pedir las annotaciones el historial de las mismas tanto en disntias fuentes como la manual y sus distintas versiones como las automaticas o sugeridas por ml como spacy (no en la foundation version).


## File Formats & Versioning

**Quick Reference:**
- `project.json` - Metadata + entity classes + annotations pointer
- `sentences.txt` - Raw text (1 per line, UTF-8)
- `annotations/{source}/{version}.jsonl` - Versioned annotations with metadata header


**Versioning Structure:**
```
annotations/
├── manifest.json                    # Registry (regenerable from headers)
├── manual/{v1,v2,latest}.jsonl      # Human annotations
├── spacy-base/{run1,run2,latest}.jsonl
└── consensus/{v1,latest}.jsonl
```

**Self-contained JSONL:** First line = `{"_meta": {...}}` (portable + sentences.txt = complete dataset)

**See:** `docs/FILE-SCHEMA.md` for complete schemas, manifest structure, Go types, examples


