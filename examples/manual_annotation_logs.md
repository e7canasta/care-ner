



```bash

uv run python mock_server.py                                                         ✔ 
============================================================
🚀 Mock NER API Server Starting...
============================================================

Available endpoints:
  GET  /health
  GET  /projects/{id}
  GET  /datasets/{id}
  GET  /datasets/{id}/chunk?offset=0&limit=100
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

============================================================

 * Debugger is active!
 * Debugger PIN: 714-993-385
127.0.0.1 - - [17/Dec/2025 23:11:07] "GET /projects/proj-123 HTTP/1.1" 200 -
127.0.0.1 - - [17/Dec/2025 23:11:07] "GET /datasets/ds-456 HTTP/1.1" 200 -
📦 Chunk request: offset=0, limit=100, returned=10 sentences
127.0.0.1 - - [17/Dec/2025 23:11:07] "GET /datasets/ds-456/chunk?offset=0&limit=100 HTTP/1.1" 200 -
127.0.0.1 - - [17/Dec/2025 23:11:07] "GET /projects/proj-123/annotations?source=manual&sentence_index=0 HTTP/1.1" 404 -
127.0.0.1 - - [17/Dec/2025 23:11:07] "GET /projects/proj-123/annotations?source=manual&sentence_index=1 HTTP/1.1" 404 -
127.0.0.1 - - [17/Dec/2025 23:11:07] "GET /projects/proj-123/annotations?source=manual&sentence_index=2 HTTP/1.1" 404 -
127.0.0.1 - - [17/Dec/2025 23:11:07] "GET /projects/proj-123/annotations?source=manual&sentence_index=3 HTTP/1.1" 404 -
127.0.0.1 - - [17/Dec/2025 23:11:07] "GET /projects/proj-123/annotations?source=manual&sentence_index=4 HTTP/1.1" 404 -
127.0.0.1 - - [17/Dec/2025 23:11:07] "GET /projects/proj-123/annotations?source=manual&sentence_index=5 HTTP/1.1" 404 -
127.0.0.1 - - [17/Dec/2025 23:11:07] "GET /projects/proj-123/annotations?source=manual&sentence_index=6 HTTP/1.1" 404 -
127.0.0.1 - - [17/Dec/2025 23:11:07] "GET /projects/proj-123/annotations?source=manual&sentence_index=7 HTTP/1.1" 404 -
127.0.0.1 - - [17/Dec/2025 23:11:07] "GET /projects/proj-123/annotations?source=manual&sentence_index=8 HTTP/1.1" 404 -
127.0.0.1 - - [17/Dec/2025 23:11:07] "GET /projects/proj-123/annotations?source=manual&sentence_index=9 HTTP/1.1" 404 -
📦 Chunk request: offset=100, limit=100, returned=0 sentences
127.0.0.1 - - [17/Dec/2025 23:11:07] "GET /datasets/ds-456/chunk?offset=100&limit=100 HTTP/1.1" 200 -

```

```bash
uv run main.py                                                        ✔ 

Sentence 0: John Smith works at Apple Inc.
  → Created new draft
  → Annotation ready (source: manual)

Sentence 1: Mary visited Paris last summer.
  → Created new draft
  → Annotation ready (source: manual)

Sentence 2: The company Microsoft was founded in 1975.
  → Created new draft
  → Annotation ready (source: manual)

Sentence 3: Dr. Johnson examined the patient in London.
  → Created new draft
  → Annotation ready (source: manual)

Sentence 4: Google announced new products in California.
  → Created new draft
  → Annotation ready (source: manual)

Sentence 5: Sarah Chen is a researcher at MIT.
  → Created new draft
  → Annotation ready (source: manual)

Sentence 6: The Eiffel Tower is located in France.
  → Created new draft
  → Annotation ready (source: manual)

Sentence 7: Amazon opened a new office in Seattle.
  → Created new draft
  → Annotation ready (source: manual)

Sentence 8: Professor Williams teaches at Harvard University.
  → Created new draft
  → Annotation ready (source: manual)

Sentence 9: The meeting was held at the United Nations.
  → Created new draft
  → Annotation ready (source: manual)
```