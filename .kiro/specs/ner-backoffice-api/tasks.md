# Implementation Plan

- [x] 1. Setup project structure and core infrastructure
  - Create Python package structure with bounded context directories
  - Setup FastAPI application with basic configuration
  - Configure pytest, hypothesis, black, and mypy
  - Create base exception hierarchy
  - _Requirements: 9.1, 9.2_

- [ ]* 1.1 Write property test for project structure validation
  - **Property 1: Project creation generates valid file structure**
  - **Validates: Requirements 1.1**

- [x] 2. Implement Generic Subdomain - Storage Context
  - [x] 2.1 Implement JSONLStorage service for JSONL operations
    - Write JSONL with metadata header (atomic writes)
    - Read JSONL and extract metadata header
    - Append annotations to existing JSONL files
    - _Requirements: 3.1, 7.4, 8.1_

- [ ]* 2.2 Write property test for JSONL serialization round-trip
  - **Property 25: Serialization round-trip consistency**
  - **Validates: Requirements 6.5, 8.3**

- [ ]* 2.3 Write property test for metadata header validation
  - **Property 32: Metadata header structure validation**
  - **Validates: Requirements 8.4**

- [x] 2.4 Implement FileSystemAdapter for path operations
    - Relative path resolution
    - Atomic file writes with temp + rename
    - Directory creation and validation
    - _Requirements: 7.1, 7.2_

- [ ]* 2.5 Write property test for relative path portability
  - **Property 26: Relative path portability**
  - **Validates: Requirements 7.1**

- [x] 3. Implement Core Domain - Entity Management Context
  - [x] 3.1 Create EntityClass value object with validation
    - Code uniqueness validation
    - Label and color validation
    - State management (active/deprecated)
    - _Requirements: 1.2_

- [ ]* 3.2 Write property test for entity class uniqueness
  - **Property 2: Entity class uniqueness validation**
  - **Validates: Requirements 1.2**

- [x] 3.3 Create EntityClassService domain service
    - Validate uniqueness across entity class collections
    - State transition validation
    - _Requirements: 1.2, 1.3, 1.4, 1.5_

- [x] 4. Implement Core Domain - Project Management Context
  - [x] 4.1 Create Project aggregate root with state machine
    - Project states: draft, active, archived
    - State transition logic with validation
    - Entity class management based on state
    - _Requirements: 1.1, 1.3, 1.4, 1.5_

- [ ]* 4.2 Write property test for state-based entity operations
  - **Property 3: State-based entity class operations**
  - **Validates: Requirements 1.3, 1.5**

- [ ]* 4.3 Write property test for state transition restrictions
  - **Property 4: State transition restrictions**
  - **Validates: Requirements 1.4**

- [x] 4.4 Create ProjectRepository interface and FileSystem implementation
    - Save project to project.json
    - Load project from filesystem
    - List all projects
    - _Requirements: 1.1, 7.1, 7.2_

- [ ]* 4.5 Write property test for backup portability
  - **Property 27: Backup portability**
  - **Validates: Requirements 7.2, 7.3**

- [x] 5. Implement Supporting Subdomain - Dataset Context
  - [x] 5.1 Create Dataset entity with append-only behavior
    - Sentence storage (1 per line, UTF-8)
    - Append-only operations
    - State management (mutable/frozen)
    - Line indexing (1-based)
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5_

- [ ]* 5.2 Write property test for append-only behavior
  - **Property 5: Dataset append-only behavior**
  - **Validates: Requirements 2.2**

- [ ]* 5.3 Write property test for dataset state permissions
  - **Property 6: Dataset state permissions**
  - **Validates: Requirements 2.3, 2.4**

- [ ]* 5.4 Write property test for line indexing consistency
  - **Property 7: Line indexing consistency**
  - **Validates: Requirements 2.5**

- [x] 5.5 Create DatasetRepository interface and implementation
    - Save dataset to sentences.txt
    - Load dataset from filesystem
    - _Requirements: 2.1, 7.1_

- [x] 6. Implement Core Domain - Annotation Context
  - [x] 6.1 Create Annotation value object with entity validation
    - Entity tuple (start, end, label)
    - Offset validation against text
    - Label validation against project schema
    - _Requirements: 3.2, 3.5_

- [ ]* 6.2 Write property test for entity offset validation
  - **Property 9: Entity offset validation**
  - **Validates: Requirements 3.2**

- [ ]* 6.3 Write property test for entity label validation
  - **Property 12: Entity label validation against project schema**
  - **Validates: Requirements 3.5**

- [x] 6.4 Create AnnotationVersion aggregate with state machine
    - Draft and finalized states
    - Add/update annotations in draft mode
    - Finalization logic (draft → immutable version)
    - _Requirements: 3.1, 3.3, 3.4_

- [ ]* 6.5 Write property test for JSONL format with metadata
  - **Property 8: JSONL format with metadata header**
  - **Validates: Requirements 3.1**

- [ ]* 6.6 Write property test for draft persistence consistency
  - **Property 10: Draft persistence consistency**
  - **Validates: Requirements 3.3**

- [ ]* 6.7 Write property test for finalization immutability
  - **Property 11: Finalization creates immutable version**
  - **Validates: Requirements 3.4**

- [x] 6.8 Create AnnotationRepository interface and implementation
    - Save draft annotations to JSONL
    - Finalize version (create immutable, remove draft)
    - Load annotations by source and version
    - _Requirements: 3.1, 3.3, 3.4_

- [x] 7. Implement Supporting Subdomain - Versioning Context
  - [x] 7.1 Create VersioningService for version management
    - Generate next version number
    - Update "latest" symlink
    - Regenerate manifest from JSONL headers
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5_

- [ ]* 7.2 Write property test for version metadata completeness
  - **Property 18: Version metadata completeness**
  - **Validates: Requirements 5.1**

- [ ]* 7.3 Write property test for latest pointer maintenance
  - **Property 19: Latest pointer maintenance**
  - **Validates: Requirements 5.2**

- [ ]* 7.4 Write property test for manifest regeneration
  - **Property 20: Manifest regeneration from headers**
  - **Validates: Requirements 5.3**

- [ ]* 7.5 Write property test for symlink resolution
  - **Property 17: Symlink resolution consistency**
  - **Validates: Requirements 4.5, 5.4**

- [x] 7.6 Create Manifest value object
    - Source metadata structure
    - Regeneration from filesystem
    - _Requirements: 5.3, 5.5_

- [ ]* 7.7 Write property test for index regeneration consistency
  - **Property 29: Index regeneration consistency**
  - **Validates: Requirements 7.5**

- [x] 8. Implement Supporting Subdomain - Import Context
  - [x] 8.1 Create ImportService for ML annotation import
    - Validate JSONL format
    - Create source directory structure
    - Store model metadata in header
    - _Requirements: 4.1, 4.2, 4.3_

- [ ]* 8.2 Write property test for ML import structure creation
  - **Property 13: ML import creates proper source structure**
  - **Validates: Requirements 4.1**

- [ ]* 8.3 Write property test for model metadata preservation
  - **Property 14: Model metadata preservation**
  - **Validates: Requirements 4.2**

- [ ]* 8.4 Write property test for import format validation
  - **Property 15: Import format validation**
  - **Validates: Requirements 4.3**

- [x] 8.5 Create ImportUseCase application service
    - Orchestrate import workflow
    - Validate against project schema
    - _Requirements: 4.1, 4.2, 4.3_

- [x] 9. Implement Supporting Subdomain - Export Context
  - [x] 9.1 Create SpacyFormat value object
    - SpaCy JSON structure
    - Serialization with pretty printer
    - Deserialization for round-trip testing
    - _Requirements: 6.1, 6.5_

- [ ]* 9.2 Write property test for SpaCy format compatibility
  - **Property 21: SpaCy format compatibility**
  - **Validates: Requirements 6.1**

- [ ]* 9.3 Write property test for pretty printer formatting
  - **Property 31: Pretty printer formatting**
  - **Validates: Requirements 8.2**

- [x] 9.4 Create ExportService domain service
    - Export to SpaCy format
    - Sparse export with index preservation
    - Version-specific filtering
    - Metadata inclusion
    - _Requirements: 6.1, 6.2, 6.3, 6.4_

- [ ]* 9.5 Write property test for sparse export index preservation
  - **Property 22: Sparse export index preservation**
  - **Validates: Requirements 6.2**

- [ ]* 9.6 Write property test for version-specific export
  - **Property 23: Version-specific export filtering**
  - **Validates: Requirements 6.3**

- [ ]* 9.7 Write property test for export metadata inclusion
  - **Property 24: Export metadata inclusion**
  - **Validates: Requirements 6.4**

- [x] 10. Implement Application Layer Use Cases
  - [x] 10.1 Create CreateProjectUseCase
    - Validate input
    - Create project aggregate
    - Persist to filesystem
    - _Requirements: 1.1, 1.2_

  - [x] 10.2 Create AddAnnotationUseCase
    - Load project and dataset
    - Validate entity offsets and labels
    - Save to draft JSONL
    - _Requirements: 3.2, 3.3, 3.5_

  - [x] 10.3 Create FinalizeVersionUseCase
    - Load draft version
    - Create immutable version
    - Update latest symlink
    - Remove draft file
    - _Requirements: 3.4, 5.2_

  - [x] 10.4 Create ExportSpacyUseCase
    - Load project and annotations
    - Generate SpaCy format
    - Return serialized JSON
    - _Requirements: 6.1, 6.2, 6.3, 6.4_

- [x] 11. Implement HTTP API Layer with FastAPI
  - [x] 11.1 Create project endpoints
    - POST /api/v1/projects (create)
    - GET /api/v1/projects (list)
    - GET /api/v1/projects/{id} (get)
    - PATCH /api/v1/projects/{id} (update)
    - _Requirements: 9.1, 9.2, 9.3_

- [ ]* 11.2 Write property test for HTTP response format
  - **Property 34: HTTP response format consistency**
  - **Validates: Requirements 9.1**

- [ ]* 11.3 Write property test for error response completeness
  - **Property 35: Error response completeness**
  - **Validates: Requirements 9.2**

- [ ]* 11.4 Write property test for input validation
  - **Property 36: Input validation before processing**
  - **Validates: Requirements 9.3**

  - [x] 11.5 Create dataset endpoints
    - POST /api/v1/datasets (create)
    - GET /api/v1/datasets/{id} (get)
    - POST /api/v1/datasets/{id}/sentences (append)
    - PATCH /api/v1/datasets/{id} (freeze)
    - _Requirements: 2.1, 2.2, 2.4, 9.5_

- [ ]* 11.6 Write property test for pagination handling
  - **Property 38: Pagination parameter handling**
  - **Validates: Requirements 9.5**

  - [x] 11.7 Create annotation endpoints
    - GET /api/v1/projects/{id}/annotations/{source}/draft (get draft)
    - POST /api/v1/projects/{id}/annotations/{source}/draft (save)
    - POST /api/v1/projects/{id}/annotations/{source}/finalize (finalize)
    - GET /api/v1/projects/{id}/annotations/{source}/versions (list)
    - GET /api/v1/projects/{id}/annotations/{source}/{version} (get version)
    - _Requirements: 3.3, 3.4, 4.4, 5.5_

- [ ]* 11.8 Write property test for source listing completeness
  - **Property 16: Source listing completeness**
  - **Validates: Requirements 4.4**

  - [x] 11.9 Create import/export endpoints
    - POST /api/v1/projects/{id}/annotations/import (import ML)
    - GET /api/v1/projects/{id}/export/spacy (export SpaCy)
    - _Requirements: 4.1, 4.2, 4.3, 6.1_

  - [x] 11.10 Implement error handling middleware
    - Map domain exceptions to HTTP status codes
    - Format error responses consistently
    - Log errors appropriately
    - _Requirements: 9.2_

  - [x] 11.11 Implement request validation with Pydantic
    - Define request/response models
    - Automatic validation at API boundary
    - _Requirements: 9.3_

- [x] 12. Implement concurrency and atomic operations
  - [x] 12.1 Add file locking for write operations
    - Atomic writes using temp + rename pattern
    - Lock files during critical sections
    - _Requirements: 9.4_

- [ ]* 12.2 Write property test for concurrent operation consistency
  - **Property 37: Concurrent operation consistency**
  - **Validates: Requirements 9.4**

- [x] 13. Add parsing error handling and reporting
  - [x] 13.1 Implement detailed parse error reporting
    - Line number tracking
    - Error type classification
    - Helpful error messages
    - _Requirements: 8.5_

- [ ]* 13.2 Write property test for JSONL line validation
  - **Property 30: JSONL line validation**
  - **Validates: Requirements 8.1**

- [ ]* 13.3 Write property test for parse error reporting
  - **Property 33: Parse error reporting**
  - **Validates: Requirements 8.5**

- [x] 14. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 15. Add self-contained metadata validation
  - [x] 15.1 Validate metadata completeness in JSONL headers
    - Required fields validation
    - Type checking
    - _Requirements: 7.4_

- [ ]* 15.2 Write property test for self-contained metadata
  - **Property 28: Self-contained metadata**
  - **Validates: Requirements 7.4**

- [x] 16. Final Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 17. Add lazy iteration endpoint for datasets
  - [x] 17.1 Add GET /datasets/{id}/chunk endpoint for paginated sentences
    - Return format: [{"index": int, "text": str}, ...]
    - Support offset and limit query params
    - Return empty list when offset exceeds dataset size
    - _Requirements: 10.1, 10.2, 10.3_

- [x] 18. Add multi-format upload endpoint for datasets
  - [x] 18.1 Add POST /datasets/{id}/upload endpoint
    - Support Content-Type: text/plain (1 sentence per line, UTF-8)
    - Support Content-Type: application/json ({"sentences": [...]})
    - Return: {"lines_added": int, "lines_count": int}
    - Return 400 on invalid encoding
    - _Requirements: 11.1, 11.2, 11.3, 11.4_

- [x] 19. Add annotation query and save endpoints for client
  - [x] 19.1 Add GET /projects/{id}/annotations query endpoint
    - Support query params: source, sentence_index
    - Return annotation for specific sentence or 404
    - _Requirements: 12.1, 12.2_

  - [x] 19.2 Add POST /projects/{id}/annotations save endpoint
    - Accept: {"source": str, "sentence_index": int, "entities": [...]}
    - Validate entity offsets against sentence text
    - Save to draft JSONL
    - _Requirements: 12.3, 12.4_

- [x] 20. Add route prefix compatibility
  - [x] 20.1 Register routes with and without /api/v1 prefix
    - All endpoints available at both paths
    - Identical behavior regardless of prefix
    - _Requirements: 13.1, 13.2, 13.3_

- [x] 21. Checkpoint - Verify client compatibility
  - Run example workflows against server
  - Ensure all client operations work correctly
