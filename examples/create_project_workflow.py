"""
Example: Complete Project Creation + Dataset Upload + Annotation Workflow

User Journey:
1. Create a new project with entity classes
2. Create a dataset
3. Upload sentences from a .txt file
4. Link dataset to project
5. Annotate sentences (fluent API)

This demonstrates the FULL lifecycle from project creation to annotation.
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from care.ner.client import NERClient, APIError

# Load environment variables from .env (if exists)
load_dotenv()


def create_project_and_annotate():
    """
    Complete workflow: Upload dataset → Annotate.
    
    Demonstrates:
    - Multi-format upload (⭐ NEW feature)
    - Rich object navigation (fluent API)
    - Lazy iteration and annotation
    - Active Record pattern (draft.save())
    
    NOTE: This example uses existing project/dataset from mock server.
    For creating new projects, see TODO comments below.
    """
    # Configuration
    base_url = os.getenv("NER_API_BASE_URL", "http://localhost:8080")
    sentences_file = os.getenv("SENTENCES_FILE", "examples/data/medical_corpus.txt")
    
    # Use existing project/dataset from mock server
    project_id = os.getenv("NER_PROJECT_ID", "proj-123")
    dataset_id = os.getenv("NER_DATASET_ID", "ds-456")
    
    # Validate sentences file exists
    if not Path(sentences_file).exists():
        raise FileNotFoundError(f"Sentences file not found: {sentences_file}")
    
    # Context manager ensures HTTP session is properly closed
    with NERClient(base_url=base_url) as client:
        
        # ============================================================
        # STEP 1: GET EXISTING PROJECT
        # ============================================================
        print("=" * 60)
        print("STEP 1: Getting existing project...")
        print("=" * 60)
        
        # GET /api/v1/projects/{id}
        project = client.get_project(project_id)
        
        print(f"✓ Project loaded: {project.id}")
        print(f"  Name: {project.name}")
        print(f"  Entity classes: {len(project.entity_classes)}")
        
        # TODO: For creating new projects (not implemented yet):
        # project = client.create_project(
        #     name="medical-ner-demo",
        #     entity_classes=[...]
        # )
        
        # ============================================================
        # STEP 2: GET EXISTING DATASET
        # ============================================================
        print("\n" + "=" * 60)
        print("STEP 2: Getting existing dataset...")
        print("=" * 60)
        
        # GET /api/v1/datasets/{id}
        dataset = client.get_dataset(project_id, dataset_id)
        
        print(f"✓ Dataset loaded: {dataset.id}")
        print(f"  Name: {dataset.name}")
        print(f"  Lines: {dataset.lines_count}")
        
        # TODO: For creating new datasets (not implemented yet):
        # dataset = client.create_dataset(
        #     name="medical-corpus-2024"
        # )
        
        # ============================================================
        # STEP 3: UPLOAD SENTENCES from .txt file ⭐ NEW FEATURE
        # ============================================================
        print("\n" + "=" * 60)
        print("STEP 3: Uploading sentences from file...")
        print("=" * 60)
        
        # POST /api/v1/datasets/{id}/upload
        # Backend supports multiple formats:
        # - text/plain: 1 sentence per line (raw text)
        # - application/json: {"sentences": [...]}
        
        # ✅ NEW: Upload directly from file (1 line!)
        # Backend auto-detects format (.txt → text/plain, .json → application/json)
        print(f"  Uploading: {sentences_file}")
        
        result = dataset.upload_from_file(sentences_file)
        
        print(f"✓ Sentences uploaded: {result['lines_added']}")
        print(f"  Total in dataset: {result['lines_count']}")
        
        # Preview sentences (read file for display only)
        with open(sentences_file, "r", encoding="utf-8") as f:
            preview = [line.strip() for line in f if line.strip()][:3]
        
        print(f"  Preview (first 3):")
        for i, sent in enumerate(preview):
            print(f"    {i}: {sent[:60]}...")
        
        print(f"\n💡 This is the NEW feature! Before this required 5 lines of code.")
        print(f"   Now it's just: dataset.upload_from_file('corpus.txt')")
        
        # ✅ Option 2: Upload from list (backwards compatible)
        # If you already have sentences in memory:
        # sentences = ["Sentence 1.", "Sentence 2."]
        # result = dataset.upload_sentences(sentences)
        
        # ============================================================
        # STEP 4: ANNOTATE SENTENCES (Rich Object Navigation)
        # ============================================================
        print("\n" + "=" * 60)
        print("STEP 4: Annotating sentences...")
        print("=" * 60)
        
        # NOTE: For this demo, we'll use the dataset we already have
        # (Mock server doesn't support link_dataset yet)
        print(f"  Dataset sentences: {dataset.lines_count}")
        
        # Lazy iteration - fetches sentences in chunks from backend
        # GET /datasets/{id}/chunk?offset=0&limit=100
        # GET /datasets/{id}/chunk?offset=100&limit=100
        # ...
        annotated_count = 0
        
        for sentence in dataset.sentences():
            print(f"\n  Sentence {sentence.index}: {sentence.text[:60]}...")
            
            # Get existing annotation or create new draft
            draft = sentence.get_annotation("manual")
            if not draft:
                draft = sentence.create_annotation("manual")
                print("    → Created new draft")
            else:
                print(f"    → Loaded existing draft ({len(draft.entities)} entities)")
            
            # TODO: Replace with real NER logic (spaCy, transformers, rule-based, etc.)
            # For this demo, we'll add mock entities to demonstrate the API:
            
            # Example: Detect simple patterns (DEMO ONLY - not production NER!)
            text = sentence.text
            
            # Mock entity detection (replace with real NER)
            if "aspirin" in text.lower():
                start = text.lower().index("aspirin")
                draft.add_entity(start, start + 7, "MED")
                print(f"    → Added entity: aspirin [MED]")
            
            if "diabetes" in text.lower():
                start = text.lower().index("diabetes")
                draft.add_entity(start, start + 8, "COND")
                print(f"    → Added entity: diabetes [COND]")
            
            # Fluent API with method chaining:
            # draft.add_entity(0, 4, "PER") \
            #      .add_entity(14, 19, "MED") \
            #      .add_entity(25, 33, "COND") \
            #      .save()  # Active Record - object persists itself
            
            # Save annotation (Active Record pattern)
            draft.save()  # POST /projects/{id}/annotations
            
            annotated_count += 1
            
            # Process first 5 sentences only (for demo)
            if annotated_count >= 5:
                print(f"\n  ... (stopping after {annotated_count} sentences for demo)")
                break
        
        # ============================================================
        # STEP 5: SUMMARY
        # ============================================================
        print("\n" + "=" * 60)
        print("STEP 5: Summary")
        print("=" * 60)
        
        print(f"✓ Uploaded sentences using new multi-format API")
        print(f"✓ Annotated {annotated_count} sentences")
        print(f"\nNOTE: This demo shows the new upload feature!")
        print(f"      Methods like finalize_annotations() and export_spacy()")
        print(f"      are not implemented in mock server yet.")
        
        # TODO: Finalize annotations (not in mock server yet)
        # project.finalize_annotations(source="manual")
        
        # TODO: Export to SpaCy (not in mock server yet)
        # spacy_data = project.export_spacy()
        # with open("output.json", "w") as f:
        #     json.dump(spacy_data, f)
        
        # ============================================================
        # WORKFLOW COMPLETE
        # ============================================================
        print("\n" + "=" * 60)
        print("✅ WORKFLOW COMPLETE")
        print("=" * 60)
        print(f"Project ID: {project.id}")
        print(f"Dataset ID: {dataset.id}")
        print(f"Annotated: {annotated_count} sentences")
        print(f"\n⭐ NEW FEATURE DEMONSTRATED:")
        print(f"   dataset.upload_from_file('corpus.txt')")
        print(f"   - Auto-detects format (text/plain, JSON)")
        print(f"   - 80% less code (1 line vs 5 lines)")
        print(f"   - File validation at load (fail fast)")
        print("=" * 60)


def main():
    """Run the complete project creation workflow."""
    try:
        create_project_and_annotate()
    except APIError as e:
        print(f"\n❌ API Error: {e}")
        print(f"   Status: {e.status_code if hasattr(e, 'status_code') else 'N/A'}")
        print(f"   Message: {e}")
    except FileNotFoundError as e:
        print(f"\n❌ File Error: {e}")
        print("\nTip: Create a file with sentences (1 per line):")
        print("     echo 'Patient was prescribed aspirin for pain.' > data/medical_corpus.txt")
        print("     echo 'Diabetes diagnosis confirmed yesterday.' >> data/medical_corpus.txt")
    except Exception as e:
        print(f"\n❌ Unexpected Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
