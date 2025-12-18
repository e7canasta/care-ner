"""Mock NER API Server - For testing the Python client."""

from flask import Flask, jsonify, request
from datetime import datetime

app = Flask(__name__)

# ============================================================================
# In-Memory Storage (Mock Data)
# ============================================================================

PROJECTS = {
    "proj-123": {
        "id": "proj-123",
        "name": "Medical NER Project",
        "state": "active",
        "dataset_ref": "ds-456",
        "entity_classes": [
            {"code": "PER", "label": "Person", "color": "#FF5733", "state": "active"},
            {"code": "ORG", "label": "Organization", "color": "#33FF57", "state": "active"},
            {"code": "LOC", "label": "Location", "color": "#3357FF", "state": "active"}
        ],
        "created": "2025-01-15T10:00:00Z"
    }
}

DATASETS = {
    "ds-456": {
        "id": "ds-456",
        "name": "Medical Corpus",
        "state": "mutable",
        "lines_count": 10,
        "created": "2025-01-15T09:00:00Z"
    }
}

# Sample sentences (10 sentences)
SENTENCES = [
    "John Smith works at Apple Inc.",
    "Mary visited Paris last summer.",
    "The company Microsoft was founded in 1975.",
    "Dr. Johnson examined the patient in London.",
    "Google announced new products in California.",
    "Sarah Chen is a researcher at MIT.",
    "The Eiffel Tower is located in France.",
    "Amazon opened a new office in Seattle.",
    "Professor Williams teaches at Harvard University.",
    "The meeting was held at the United Nations."
]

# Annotations storage: {project_id: {source: {sentence_index: annotation}}}
ANNOTATIONS = {
    "proj-123": {
        "manual": {}
    }
}

# ============================================================================
# API Endpoints
# ============================================================================

@app.route('/projects/<project_id>', methods=['GET'])
def get_project(project_id):
    """GET /projects/{id} - Get project details."""
    project = PROJECTS.get(project_id)
    if not project:
        return jsonify({"error": "Project not found"}), 404
    return jsonify(project)


@app.route('/datasets/<dataset_id>', methods=['GET'])
def get_dataset(dataset_id):
    """GET /datasets/{id} - Get dataset details."""
    dataset = DATASETS.get(dataset_id)
    if not dataset:
        return jsonify({"error": "Dataset not found"}), 404
    return jsonify(dataset)


@app.route('/datasets/<dataset_id>/chunk', methods=['GET'])
def get_sentences_chunk(dataset_id):
    """GET /datasets/{id}/chunk?offset=0&limit=100 - Get chunk of sentences."""
    dataset = DATASETS.get(dataset_id)
    if not dataset:
        return jsonify({"error": "Dataset not found"}), 404
    
    offset = int(request.args.get('offset', 0))
    limit = int(request.args.get('limit', 100))
    
    # Return chunk of sentences
    chunk = []
    for i in range(offset, min(offset + limit, len(SENTENCES))):
        chunk.append({
            "index": i,
            "text": SENTENCES[i]
        })
    
    print(f"📦 Chunk request: offset={offset}, limit={limit}, returned={len(chunk)} sentences")
    return jsonify(chunk)


@app.route('/datasets/<dataset_id>/upload', methods=['POST'])
def upload_sentences(dataset_id):
    """
    POST /datasets/{id}/upload - Upload sentences (multi-format support).
    
    Supports:
    - Content-Type: text/plain (1 sentence per line)
    - Content-Type: application/json ({"sentences": [...]})
    """
    dataset = DATASETS.get(dataset_id)
    if not dataset:
        return jsonify({"error": "Dataset not found"}), 404
    
    content_type = request.headers.get('Content-Type', '')
    sentences = []
    
    # ========================================================================
    # Multi-format Support ⭐ NEW
    # ========================================================================
    
    if content_type.startswith('text/plain'):
        # ====================================================================
        # FORMAT 1: text/plain (raw text, 1 sentence per line)
        # ====================================================================
        content = request.data.decode('utf-8')
        lines = content.split('\n')
        sentences = [line.strip() for line in lines if line.strip()]
        
        print(f"📄 Upload (text/plain): {len(sentences)} sentences")
    
    elif content_type.startswith('application/json'):
        # ====================================================================
        # FORMAT 2: application/json ({"sentences": [...]})
        # ====================================================================
        data = request.json
        sentences = data.get('sentences', [])
        
        print(f"📋 Upload (application/json): {len(sentences)} sentences")
    
    else:
        # Unsupported Content-Type
        return jsonify({
            "error": f"Unsupported Content-Type: {content_type}",
            "supported": ["text/plain", "application/json"]
        }), 415
    
    if not sentences:
        return jsonify({"error": "No sentences provided"}), 400
    
    # ========================================================================
    # Append to dataset
    # ========================================================================
    lines_before = len(SENTENCES)
    SENTENCES.extend(sentences)
    lines_after = len(SENTENCES)
    
    # Update dataset metadata
    DATASETS[dataset_id]['lines_count'] = lines_after
    
    result = {
        "dataset_id": dataset_id,
        "lines_added": len(sentences),
        "lines_count": lines_after
    }
    
    print(f"✅ Uploaded: {len(sentences)} sentences (total: {lines_after})")
    print(f"   Preview: {sentences[0][:50]}..." if sentences else "")
    
    return jsonify(result), 200


@app.route('/projects/<project_id>/annotations', methods=['GET', 'POST'])
def annotations(project_id):
    """
    GET /projects/{id}/annotations?source=manual&sentence_index=0
    POST /projects/{id}/annotations
    """
    if project_id not in PROJECTS:
        return jsonify({"error": "Project not found"}), 404
    
    if request.method == 'GET':
        # Get annotation for sentence
        source = request.args.get('source', 'manual')
        sentence_index = int(request.args.get('sentence_index', 0))
        
        annotation = ANNOTATIONS.get(project_id, {}).get(source, {}).get(sentence_index)
        if not annotation:
            return jsonify({"error": "Annotation not found"}), 404
        
        print(f"📖 Get annotation: source={source}, sentence_index={sentence_index}")
        return jsonify(annotation)
    
    elif request.method == 'POST':
        # Save annotation
        data = request.json
        source = data.get('source', 'manual')
        sentence_index = data.get('sentence_index')
        entities = data.get('entities', [])
        
        # Ensure project exists in annotations
        if project_id not in ANNOTATIONS:
            ANNOTATIONS[project_id] = {}
        if source not in ANNOTATIONS[project_id]:
            ANNOTATIONS[project_id][source] = {}
        
        # Save annotation
        ANNOTATIONS[project_id][source][sentence_index] = {
            "source": source,
            "sentence_index": sentence_index,
            "entities": entities
        }
        
        print(f"💾 Saved annotation: source={source}, sentence_index={sentence_index}, entities={len(entities)}")
        return jsonify({"status": "ok"}), 201


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint."""
    return jsonify({
        "status": "ok",
        "timestamp": datetime.now().isoformat(),
        "projects": len(PROJECTS),
        "datasets": len(DATASETS),
        "sentences": len(SENTENCES)
    })


# ============================================================================
# Main
# ============================================================================

if __name__ == '__main__':
    print("=" * 60)
    print("🚀 Mock NER API Server Starting...")
    print("=" * 60)
    print()
    print("Available endpoints:")
    print("  GET  /health")
    print("  GET  /projects/{id}")
    print("  GET  /datasets/{id}")
    print("  GET  /datasets/{id}/chunk?offset=0&limit=100")
    print("  POST /datasets/{id}/upload ⭐ NEW (multi-format)")
    print("  GET  /projects/{id}/annotations?source=manual&sentence_index=0")
    print("  POST /projects/{id}/annotations")
    print()
    print("Sample data:")
    print(f"  Project: proj-123 (dataset_ref: ds-456)")
    print(f"  Dataset: ds-456 ({len(SENTENCES)} sentences)")
    print()
    print("Test with:")
    print("  curl http://localhost:8080/health")
    print("  curl http://localhost:8080/projects/proj-123")
    print("  curl http://localhost:8080/datasets/ds-456")
    print('  curl "http://localhost:8080/datasets/ds-456/chunk?offset=0&limit=3"')
    print()
    print("Upload (text/plain): ⭐ NEW")
    print('  curl -X POST -H "Content-Type: text/plain" \\')
    print('       --data-binary @corpus.txt \\')
    print('       http://localhost:8080/datasets/ds-456/upload')
    print()
    print("Upload (JSON): ⭐ NEW")
    print('  curl -X POST -H "Content-Type: application/json" \\')
    print('       -d \'{"sentences": ["Sent 1", "Sent 2"]}\' \\')
    print('       http://localhost:8080/datasets/ds-456/upload')
    print()
    print("=" * 60)
    print()
    
    app.run(host='0.0.0.0', port=8080, debug=True)
