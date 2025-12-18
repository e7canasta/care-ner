# File-Based Storage Schema

**Storage Type:** File system (Git-friendly, portable)
**Format:** JSON, JSONL, Plain Text
**Version:** v1.5 (Multi-Source Annotation Versioning)

---

## Overview

**Storage Philosophy:**
- **Files = Source of Truth** (not database)
- **Git-friendly** (version control, diff, merge)
- **Portable** (copy folder = full backup)
- **Self-contained** (metadata inline, no external dependencies)

**Inspired by:** Hugo, Jekyll, Obsidian (Git-based CMSs with frontmatter + generated indexes)

**Architecture Decisions:** See [adr/](./adr/) for rationale

---

## Single Source of Truth Strategy

**Evitar desincronización:** Cada dato tiene UNA única fuente de verdad, resto es regenerable.

| Data | Source of Truth | Generated/Cache | How to Regenerate |
|------|----------------|-----------------|-------------------|
| **Annotation data** | `annotations/{source}/{version}.jsonl` (line 2+) | SQLite index | `annotator rebuild-index` |
| **Version metadata** | JSONL header (line 1, `_meta`) | `manifest.json` | `annotator rebuild-manifest` |
| **Current version pointer** | `project.json` (`annotations.current_version`) | - | User sets via API/CLI |
| **Available sources list** | Filesystem (`ls annotations/`) | `project.json` | `annotator sync-project-metadata` |
| **Stats (sentence_count, etc.)** | Computed from `sentences.txt` + JSONL | `project.json`, `manifest.json` | Auto-updated on write |

**Rules:**
1. **JSONL headers** = immutable once written (source of truth)
2. **manifest.json** = regenerable from headers (`annotator rebuild-manifest`)
3. **project.json** = pointers only, no duplicated stats (avoids desync)


**Sync strategy (like Hugo):**
- Write: Update source of truth (JSONL header)
- Background: Regenerate indexes (manifest, SQLite)
- Recovery: Delete index, regenerate from sources


---

## Project Directory Structure

**Updated:** Multi-source annotation versioning (ADR-001), Dataset linking (ADR-026)

```
projects/
├── medical-ner-dataset/
│   ├── project.json          # Project metadata
│   ├── sentences.txt         # Raw text (line-separated)
│   │
│   └── annotations/          # Versioned annotations (NEW)
│       ├── manifest.json     # Version metadata + latest pointers
│       │
│       ├── manual/           # Human annotations
│       │   ├── v1.jsonl      # Version 1 (with metadata header)
│       │   ├── v2.jsonl      # Version 2 (post-review)
│       │   └── latest.jsonl  # Symlink → v2.jsonl
│       │
│       ├── spacy-base/       # SpaCy baseline predictions
│       │   ├── 2025-12-15-run1.jsonl
│       │   ├── 2025-12-15-run2.jsonl
│       │   └── latest.jsonl  # Symlink → run2.jsonl
│       │
│       ├── spacy-finetuned/  # Fine-tuned model versions
│       │   ├── v1.jsonl
│       │   └── latest.jsonl  # Symlink → v1.jsonl
│       │
│       └── consensus/        # Merged/consensus versions
│           ├── v1.jsonl
│           └── latest.jsonl  # Symlink → v1.jsonl
│
└── .index/                   # SQLite index (optional, regenerable)
    └── projects.db
```

**Key Changes:**
- `annotations.jsonl` → `annotations/` directory (hierarchical)
- Multiple sources per project (manual, models, consensus)
- Multiple versions per source (v1, v2, v3, or timestamped runs)
- Symlinks for "latest" tracking (Git-trackable)

---

## File Formats

### 1. project.json (Project Metadata)

**Location:** `projects/{project_name}/project.json`

**Schema:** (updated with annotation versioning metadata + dataset linking)
```json
{
  "name": "Medical NER Dataset",
  "description": "Clinical notes entity recognition",
  "created_at": "2025-12-15T20:00:00Z",
  "updated_at": "2025-12-15T21:30:00Z",
  "version": "1.0",

  "entity_classes": [
    {
      "id": "DISEASE",
      "name": "DISEASE",
      "color": "#FF5733",
      "description": "Disease mentions",
      "examples": ["pneumonia", "diabetes"]
    }
  ],

  "settings": {
    "separator": "\n",
    "precision_mode": "word",
    "language": "en"
  },

  "annotations": {
    "current_version": "manual/latest"
  },

  "linked_datasets": [
    {
      "dataset_id": "base-medical-corpus",
      "version": "v2.0",
      "access_level": "public",
      "owner": null,
      "linked_at": "2025-12-16T12:00:00Z"
    },
    {
      "dataset_id": "finetuning",
      "version": "v1.1",
      "access_level": "private",
      "owner": "tenant_hospitalx",
      "linked_at": "2025-12-16T13:00:00Z"
    }
  ],

  "stats": {
    "sentence_count": 150,
    "linked_sentence_count": 125200,
    "total_sentence_count": 125350
  }
}
```

**NOTE:** **entity_classes** podrian tener su propio archivo de ser necesario.

**`annotations` section (pointer only):**
- `current_version`: Default annotation version para frontend/API
  - Examples: `"manual/latest"`, `"consensus/v1"`, `"spacy-base/latest"`
  - User-settable via `annotator set-current manual/v2`

**`linked_datasets` section (NEW - dataset linking):**
- Array of linked global datasets (references, not copies)
- Each link specifies:
  - `dataset_id`: Global dataset identifier
  - `version`: Specific version to use (e.g., v2.0, latest)
  - `access_level`: "public" or "private" (cached from dataset metadata)
  - `owner`: Tenant ID for private datasets, null for public
  - `linked_at`: Timestamp when dataset was linked
- Projects can link multiple datasets (e.g., base corpus + tenant-specific)
- Sentence retrieval merges all linked datasets + project sentences

**`stats` section (computed, regenerable):**
- `sentence_count`: Project-owned sentences from `sentences.txt` (line count)
- `linked_sentence_count`: Total sentences from all linked datasets
- `total_sentence_count`: Combined (project + linked datasets)
- NO duplicated annotation stats (those live in JSONL headers + manifest)

**Benefits:**
- **No desync risk:** Pointer only, no duplicated metadata
- **Single source of truth:** Headers = metadata, project.json = pointer
- **Fast default:** Frontend knows which version to load
- **Regenerable:** `annotator sync-project-metadata` scans filesystem

**Available sources:** Computed from `ls annotations/` (no need to store)
**Version count:** Computed from `manifest.json` (regenerable)
**Last updated:** Read from JSONL header `created_at` (source of truth)

---

### 2. sentences.txt (Raw Text)

**Location:** `projects/{project_name}/sentences.txt`

**Format:** (unchanged)
```
Patient presented with fever and cough.
Prescribed amoxicillin 500mg three times daily.
Follow-up in two weeks.
```

**Rules:**
- One sentence per line
- UTF-8 encoding
- Unix newlines (`\n`)
- Line number = position (1-indexed)

---

### 3. annotations/{source}/{version}.jsonl (Versioned Annotations)

**Location:** `projects/{project_name}/annotations/{source}/{version}.jsonl`

**Format:** JSONL with metadata header (ADR-002)

**First line = metadata header, rest = annotations:**

```jsonl
{"_meta":{"source":"spacy-base","version":"2025-12-15-run1","type":"model","model_name":"en_core_web_sm","model_version":"3.7.0","engine":"spacy","created_at":"2025-12-15T21:00:00Z","parameters":{"threshold":0.7},"complete":true,"coverage":1.0,"stats":{"sentence_count":150,"entity_count":198,"sentences_total":150}}}
{"line":1,"text":"Patient presented with fever and cough.","entities":[[24,29,"SYMPTOM"],[34,39,"SYMPTOM"]]}
{"line":2,"text":"Prescribed amoxicillin 500mg.","entities":[[11,22,"DRUG"]]}
{"line":5,"text":"Diagnosed with pneumonia.","entities":[[15,24,"DISEASE"]]}
```

**Metadata Header Schema (line 1 with `_meta` key):**

```json
{
  "_meta": {
    "source": "spacy-base",
    "version": "2025-12-15-run1",
    "type": "model",
    "created_at": "2025-12-15T21:00:00Z",
    "description": "SpaCy baseline predictions",

    // Human source
    "created_by": "user@example.com",

    // Model source
    "model_name": "en_core_web_sm",
    "model_version": "3.7.0",
    "engine": "spacy",
    "parameters": {"threshold": 0.7, "beam_width": 16},
    "parent_version": "manual/v1",

    // Merged source
    "merged_from": ["manual/v1", "spacy-base/latest"],
    "strategy": "human_priority",

    // Coverage
    "complete": true,
    "coverage": 1.0,
    "stats": {
      "sentence_count": 150,
      "entity_count": 198,
      "sentences_total": 150
    }
  }
}
```

**Annotation Schema (lines 2+):**

```json
{
  "line": 1,
  "text": "Patient presented with fever and cough.",
  "entities": [[24, 29, "SYMPTOM"], [34, 39, "SYMPTOM"]]
}
```

**Fields:**
- `line` (required): Line number in sentences.txt (1-indexed)
- `text` (required): Sentence text (denormalized for validation)
- `entities` (required): Array of `[start, end, label]` tuples
  - `start`: Character offset (0-indexed)
  - `end`: Character offset (exclusive)
  - `label`: Entity class name

**Sparse Storage:**
- Only annotated sentences stored
- Line 3, 4 missing = unannotated

---

### 4. annotations/manifest.json (Version Metadata)

**Location:** `projects/{project_name}/annotations/manifest.json`

**Purpose:** Central index + latest pointers (ADR-003)

**Schema:**
```json
{
  "default_version": "manual/latest",
  "sources": {
    "manual": {
      "type": "human",
      "description": "Manual annotations by team",
      "latest": "v2",
      "versions": {
        "v1": {
          "path": "manual/v1.jsonl",
          "created_at": "2025-12-15T20:00:00Z",
          "created_by": "user@example.com",
          "description": "Initial manual annotations",
          "complete": false,
          "coverage": 0.567,
          "stats": {
            "sentence_count": 85,
            "entity_count": 135,
            "sentences_total": 150
          }
        },
        "v2": {
          "path": "manual/v2.jsonl",
          "created_at": "2025-12-15T22:00:00Z",
          "created_by": "user@example.com",
          "description": "Post-review corrections",
          "complete": false,
          "coverage": 0.680,
          "stats": {
            "sentence_count": 102,
            "entity_count": 165,
            "sentences_total": 150
          }
        }
      }
    },
    "spacy-base": {
      "type": "model",
      "model_name": "en_core_web_sm",
      "model_version": "3.7.0",
      "engine": "spacy",
      "description": "SpaCy baseline predictions",
      "latest": "2025-12-15-run2",
      "versions": {
        "2025-12-15-run1": {
          "path": "spacy-base/2025-12-15-run1.jsonl",
          "created_at": "2025-12-15T21:00:00Z",
          "parameters": {"threshold": 0.5},
          "complete": true,
          "coverage": 1.0,
          "stats": {"sentence_count": 150, "entity_count": 245, "sentences_total": 150}
        },
        "2025-12-15-run2": {
          "path": "spacy-base/2025-12-15-run2.jsonl",
          "created_at": "2025-12-15T21:15:00Z",
          "parameters": {"threshold": 0.7},
          "complete": true,
          "coverage": 1.0,
          "stats": {"sentence_count": 150, "entity_count": 198, "sentences_total": 150}
        }
      }
    }
  }
}
```

**Dual Metadata Strategy (ADR-003):**
- **manifest.json:** Fast listing, latest pointers, dashboard
- **JSONL header:** Self-contained, portable, debugging

---

### 5. annotations/{source}/latest.jsonl (Symlink)

**Location:** `projects/{project_name}/annotations/{source}/latest.jsonl`

**Type:** Symbolic link (ADR-004)

**Example:**
```bash
ls -la annotations/manual/
# -rw-r--r-- manual/v1.jsonl
# -rw-r--r-- manual/v2.jsonl
# lrwxrwxrwx manual/latest.jsonl → v2.jsonl
```

**Purpose:**
- API stability (`GET /annotations?version=manual/latest`)
- Git-trackable (symlink changes in commits)
- Filesystem-visible (ls shows pointer)

**Creation:**
```bash
ln -sf v2.jsonl manual/latest.jsonl  # Relative symlink
```

---

## File Operations (Go)

### Read Annotations with Metadata

**Updated:** Parse metadata header (ADR-002)

```go
func GetAnnotations(projectName, versionPath string) (map[int]Annotation, *VersionMetadata, error) {
    // Resolve symlink if needed (manual/latest → manual/v2)
    actualPath := resolveVersionPath(projectName, versionPath)

    path := filepath.Join("projects", projectName, "annotations", actualPath + ".jsonl")
    file, _ := os.Open(path)
    defer file.Close()

    annotations := make(map[int]Annotation)
    var metadata *VersionMetadata

    scanner := bufio.NewScanner(file)
    lineNum := 0

    for scanner.Scan() {
        lineNum++
        line := scanner.Bytes()

        // Line 1: check for metadata header
        if lineNum == 1 {
            var metaWrapper struct {
                Meta *VersionMetadata `json:"_meta"`
            }
            if err := json.Unmarshal(line, &metaWrapper); err == nil && metaWrapper.Meta != nil {
                metadata = metaWrapper.Meta
                continue // Skip to annotations
            }
        }

        // Parse annotation
        var ann Annotation
        json.Unmarshal(line, &ann)
        annotations[ann.Line] = ann
    }

    return annotations, metadata, nil
}
```

### Resolve Symlink

**Updated:** Handle `latest.jsonl` symlinks (ADR-004)

```go
func resolveVersionPath(projectName, versionPath string) string {
    // versionPath example: "manual/latest"
    if strings.HasSuffix(versionPath, "/latest") {
        symlinkPath := filepath.Join("projects", projectName, "annotations", versionPath + ".jsonl")
        target, err := os.Readlink(symlinkPath)
        if err != nil {
            // Fallback to manifest "latest" key
            return fallbackToManifest(projectName, versionPath)
        }
        source := filepath.Dir(versionPath)
        version := strings.TrimSuffix(filepath.Base(target), ".jsonl")
        return filepath.Join(source, version)
    }
    return versionPath
}
```

### Create New Version

**Updated:** Write metadata header + update manifest + symlink (ADR-002, ADR-003, ADR-004)

```go
func CreateAnnotationVersion(projectName, source, version string, metadata VersionMetadata) error {
    // 1. Create source directory
    sourceDir := filepath.Join("projects", projectName, "annotations", source)
    os.MkdirAll(sourceDir, 0755)

    // 2. Create JSONL file with metadata header
    versionPath := filepath.Join(sourceDir, version + ".jsonl")
    file, _ := os.Create(versionPath)
    defer file.Close()

    // Write metadata header (line 1)
    metadata.Path = filepath.Join(source, version + ".jsonl")
    metaWrapper := map[string]*VersionMetadata{"_meta": &metadata}
    metaLine, _ := json.Marshal(metaWrapper)
    file.Write(metaLine)
    file.Write([]byte("\n"))

    // 3. Update manifest.json
    manifest := readManifest(projectName)
    if manifest.Sources[source] == nil {
        manifest.Sources[source] = &SourceMetadata{
            Name: source,
            Versions: make(map[string]*VersionMetadata),
        }
    }
    manifest.Sources[source].Versions[version] = &metadata
    manifest.Sources[source].Latest = version

    manifestPath := filepath.Join("projects", projectName, "annotations", "manifest.json")
    data, _ := json.MarshalIndent(manifest, "", "  ")
    os.WriteFile(manifestPath, data, 0644)

    // 4. Update "latest" symlink
    latestPath := filepath.Join(sourceDir, "latest.jsonl")
    os.Remove(latestPath)
    os.Symlink(version + ".jsonl", latestPath)

    return nil
}
```

### Append Annotation

**Updated:** Preserves metadata header (ADR-002)

```go
func SaveAnnotation(projectName, versionPath string, ann Annotation) error {
    actualPath := resolveVersionPath(projectName, versionPath)
    path := filepath.Join("projects", projectName, "annotations", actualPath + ".jsonl")

    // Append annotation (metadata header already at line 1)
    file, _ := os.OpenFile(path, os.O_APPEND|os.O_WRONLY, 0644)
    defer file.Close()

    data, _ := json.Marshal(ann)
    file.Write(data)
    file.Write([]byte("\n"))

    return nil
}
```

---


---

### Annotation Line References

**JSONL annotations reference merged line numbers:**
```jsonl
{"line":1,"text":"Patient presented...","entities":[[24,29,"SYMPTOM"]]}           # base-corpus line 1
{"line":120001,"text":"Hospital X protocol...","entities":[[0,10,"PROTOCOL"]]}      # finetuning line 1
{"line":125201,"text":"Custom case...","entities":[[0,6,"CUSTOM"]]}                # project line 1
```

**Go Implementation:**
```go
func GetMergedSentences(projectName string) ([]string, error) {
    project := readProject(projectName)
    sentences := []string{}

    // 1. Add linked datasets (in order)
    for _, link := range project.LinkedDatasets {
        datasetPath := filepath.Join("datasets", link.AccessLevel,
                                     link.Owner, link.DatasetID, link.Version, "sentences.txt")
        datasetSentences := readLines(datasetPath)
        sentences = append(sentences, datasetSentences...)
    }

    // 2. Add project sentences (if exists)
    projectSentences := filepath.Join("projects", projectName, "sentences.txt")
    if fileExists(projectSentences) {
        projectLines := readLines(projectSentences)
        sentences = append(sentences, projectLines...)
    }

    return sentences, nil
}

func GetSentenceByLine(projectName string, lineNum int) (string, error) {
    allSentences := GetMergedSentences(projectName)
    if lineNum < 1 || lineNum > len(allSentences) {
        return "", fmt.Errorf("line %d out of bounds (1-%d)", lineNum, len(allSentences))
    }
    return allSentences[lineNum-1], nil  // 1-indexed
}
```

---


---

## Backup & Recovery

### Backup

```bash
# Full backup (all versions)
cp -r projects/medical-ner/ backup/

# Specific version (self-contained)
cp annotations/manual/v1.jsonl backup/
cp sentences.txt backup/
# Header has full metadata, no external dependencies
```

---

### Validation Command

```bash
annotator validate --project medical-ner

# Checks:
# ✓ project.json valid schema
# ✓ sentences.txt exists, UTF-8 encoded
# ✓ annotations/manifest.json matches headers
# ✓ All symlinks valid (not broken)
# ✓ JSONL headers present in all version files
# ✓ No orphaned files (JSONL not in manifest)

# Output:
# ✓ All checks passed
# Sources: manual (2 versions), spacy-base (3 versions)
# Current version: manual/latest → v2
```

---

## Architecture Decisions

**See [adr/](./adr/) for rationale:**

- **[ADR-001](./adr/001-annotation-versioning-hierarchy.md):** Hierarchical source/version structure
- **[ADR-002](./adr/002-self-contained-jsonl-metadata.md):** Self-contained JSONL with metadata header
- **[ADR-003](./adr/003-hybrid-metadata-strategy.md):** Dual metadata (header + manifest)
- **[ADR-004](./adr/004-symlink-latest-tracking.md):** Symlink-based latest pointers

---

## Migration Path

**Old structure (flat file):**
```
projects/medical-ner/
├── annotations.jsonl    # Old location
```

**Auto-migrate to versioned:**
```bash
annotator migrate-annotations --project medical-ner

# Result:
projects/medical-ner/
└── annotations/
    ├── manifest.json
    └── manual/
        ├── v1.jsonl           # Moved from annotations.jsonl + metadata header added
        └── latest.jsonl → v1.jsonl
```

---

**File Schema Complete - Multi-source annotation versioning with self-contained metadata.**


---