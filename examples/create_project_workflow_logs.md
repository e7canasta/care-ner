


```bash
uv run python mock_server.py                                           ✔ 
============================================================

 * Serving Flask app 'mock_server'
 * Debug mode: on
WARNING: This is a development server. Do not use it in a production deployment. Use a production WSGI server instead.
 * Running on all addresses (0.0.0.0)
 * Running on http://127.0.0.1:8080
 * Running on http://192.168.0.11:8080
Press CTRL+C to quit
 * Restarting with stat
============================================================
🚀 Mock NER API Server Starting...
============================================================

Available endpoints:
  GET  /health
  GET  /projects/{id}
  GET  /datasets/{id}
  GET  /datasets/{id}/chunk?offset=0&limit=100
  POST /datasets/{id}/upload ⭐ NEW (multi-format)
  GET  /projects/{id}/annotations?source=manual&sentence_index=0
  POST /projects/{id}/annotations

Sample data:
  Project: proj-123 (dataset_ref: ds-456)
  Dataset: ds-456 (10 sentences)

Test with:
  curl http://localhost:8080/health
  curl http://localhost:8080/projects/proj-123
  curl http://localhost:8080/datasets/ds-456
  curl "http://localhost:8080/datasets/ds-456/chunk?offset=0&limit=3"

Upload (text/plain): ⭐ NEW
  curl -X POST -H "Content-Type: text/plain" \
       --data-binary @corpus.txt \
       http://localhost:8080/datasets/ds-456/upload

Upload (JSON): ⭐ NEW
  curl -X POST -H "Content-Type: application/json" \
       -d '{"sentences": ["Sent 1", "Sent 2"]}' \
       http://localhost:8080/datasets/ds-456/upload

============================================================

 * Debugger is active!
 * Debugger PIN: 189-261-680
127.0.0.1 - - [18/Dec/2025 00:24:09] "GET /projects/proj-123 HTTP/1.1" 200 -
127.0.0.1 - - [18/Dec/2025 00:24:09] "GET /datasets/ds-456 HTTP/1.1" 200 -
📄 Upload (text/plain): 10 sentences
✅ Uploaded: 10 sentences (total: 20)
   Preview: Patient John Smith was prescribed aspirin for chro...
127.0.0.1 - - [18/Dec/2025 00:24:09] "POST /datasets/ds-456/upload HTTP/1.1" 200 -
📦 Chunk request: offset=0, limit=100, returned=20 sentences
127.0.0.1 - - [18/Dec/2025 00:24:09] "GET /datasets/ds-456/chunk?offset=0&limit=100 HTTP/1.1" 200 -
127.0.0.1 - - [18/Dec/2025 00:24:09] "GET /projects/proj-123/annotations?source=manual&sentence_index=0 HTTP/1.1" 404 -
💾 Saved annotation: source=manual, sentence_index=0, entities=0
127.0.0.1 - - [18/Dec/2025 00:24:09] "POST /projects/proj-123/annotations HTTP/1.1" 201 -
127.0.0.1 - - [18/Dec/2025 00:24:09] "GET /projects/proj-123/annotations?source=manual&sentence_index=1 HTTP/1.1" 404 -
💾 Saved annotation: source=manual, sentence_index=1, entities=0
127.0.0.1 - - [18/Dec/2025 00:24:09] "POST /projects/proj-123/annotations HTTP/1.1" 201 -
127.0.0.1 - - [18/Dec/2025 00:24:09] "GET /projects/proj-123/annotations?source=manual&sentence_index=2 HTTP/1.1" 404 -
💾 Saved annotation: source=manual, sentence_index=2, entities=0
127.0.0.1 - - [18/Dec/2025 00:24:09] "POST /projects/proj-123/annotations HTTP/1.1" 201 -
127.0.0.1 - - [18/Dec/2025 00:24:09] "GET /projects/proj-123/annotations?source=manual&sentence_index=3 HTTP/1.1" 404 -
💾 Saved annotation: source=manual, sentence_index=3, entities=0
127.0.0.1 - - [18/Dec/2025 00:24:09] "POST /projects/proj-123/annotations HTTP/1.1" 201 -
127.0.0.1 - - [18/Dec/2025 00:24:09] "GET /projects/proj-123/annotations?source=manual&sentence_index=4 HTTP/1.1" 404 -
💾 Saved annotation: source=manual, sentence_index=4, entities=0
127.0.0.1 - - [18/Dec/2025 00:24:09] "POST /projects/proj-123/annotations HTTP/1.1" 201 -

```


```bash
uv run examples/create_project_workflow.py                             ✔ 
============================================================
STEP 1: Getting existing project...
============================================================
✓ Project loaded: proj-123
  Name: Medical NER Project
  Entity classes: 3

============================================================
STEP 2: Getting existing dataset...
============================================================
✓ Dataset loaded: ds-456
  Name: Medical Corpus
  Lines: 20

============================================================
STEP 3: Uploading sentences from file...
============================================================
  Uploading: examples/data/medical_corpus.txt
✓ Sentences uploaded: 10
  Total in dataset: 30
  Preview (first 3):
    0: Patient John Smith was prescribed aspirin for chronic pain m...
    1: Diabetes mellitus type 2 diagnosis confirmed on December 15,...
    2: Dr. Sarah Johnson recommended metformin 500mg twice daily fo...

💡 This is the NEW feature! Before this required 5 lines of code.
   Now it's just: dataset.upload_from_file('corpus.txt')

============================================================
STEP 4: Annotating sentences...
============================================================
  Dataset sentences: 20

  Sentence 0: John Smith works at Apple Inc....
    → Loaded existing draft (0 entities)

  Sentence 1: Mary visited Paris last summer....
    → Loaded existing draft (0 entities)

  Sentence 2: The company Microsoft was founded in 1975....
    → Loaded existing draft (0 entities)

  Sentence 3: Dr. Johnson examined the patient in London....
    → Loaded existing draft (0 entities)

  Sentence 4: Google announced new products in California....
    → Loaded existing draft (0 entities)

  ... (stopping after 5 sentences for demo)

============================================================
STEP 5: Summary
============================================================
✓ Uploaded sentences using new multi-format API
✓ Annotated 5 sentences

NOTE: This demo shows the new upload feature!
      Methods like finalize_annotations() and export_spacy()
      are not implemented in mock server yet.

============================================================
✅ WORKFLOW COMPLETE
============================================================
Project ID: proj-123
Dataset ID: ds-456
Annotated: 5 sentences

⭐ NEW FEATURE DEMONSTRATED:
   dataset.upload_from_file('corpus.txt')
   - Auto-detects format (text/plain, JSON)
   - 80% less code (1 line vs 5 lines)
   - File validation at load (fail fast)
============================================================

```