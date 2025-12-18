"""Example usage of NER Client - Fluent API demo."""

import os
from dotenv import load_dotenv
from care.ner.client import NERClient, APIError

# Load environment variables from .env (if exists)
load_dotenv()


def annotate_example():
    """
    Example: Manual annotation workflow with fluent API.

    Demonstrates:
    - Context manager for automatic session cleanup
    - Lazy iteration over sentences
    - Get or create annotation pattern
    - Fluent entity addition with method chaining
    - Active Record pattern (draft.save())
    """
    # Get configuration from environment or use defaults
    base_url = os.getenv("NER_API_BASE_URL", "http://localhost:8080")
    project_id = os.getenv("NER_PROJECT_ID")

    if not project_id:
        raise ValueError("NER_PROJECT_ID must be defined in environment or .env")

    # Context manager ensures HTTP session is properly closed
    with NERClient(base_url=base_url) as client:

        # ✅ Rich objects navigation (more fluent, more OOP)
        project = client.get_project(project_id)  # GET /projects/{id} → returns project with dataset_ref
        dataset = project.get_dataset()  # GET /datasets/{dataset_ref} → returns dataset details
        
        # Lazy iteration - fetches sentences in chunks from backend
        # GET /datasets/{id}/chunk?offset=0&limit=100
        # GET /datasets/{id}/chunk?offset=100&limit=100
        # ...
        for sentence in dataset.sentences():
            print(f"\nSentence {sentence.index}: {sentence.text}")

            # Get existing annotation or create new draft
            draft = sentence.get_annotation("manual")
            if not draft:
                draft = sentence.create_annotation("manual")
                print("  → Created new draft")
            else:
                print(f"  → Loaded existing draft ({len(draft.entities)} entities)")

            # TODO: Replace with real NER logic (spaCy, transformers, etc.)
            # For now, just demonstrate the API:
            #
            # Example with method chaining (fluent API):
            # draft.add_entity(0, 4, "PER") \
            #      .add_entity(14, 19, "ORG") \
            #      .save()
            #
            # Or step by step:
            # draft.add_entity(start, end, label)
            # draft.save()

            print(f"  → Annotation ready (source: manual)")


def demo_error_handling():
    """
    Example: Error handling with custom exceptions.

    Demonstrates:
    - Custom APIError exceptions
    - Explicit session close (without context manager)
    """
    base_url = os.getenv("NER_API_BASE_URL", "http://localhost:8080")
    project_id = os.getenv("NER_PROJECT_ID", "demo-project")
    dataset_id = os.getenv("NER_DATASET_ID", "demo-dataset")

    client = NERClient(base_url=base_url)

    try:
        for sentence in client.sentences(project_id, dataset_id):
            draft = sentence.create_annotation("manual")
            draft.save()
    except APIError as e:
        print(f"API Error: {e}")
    finally:
        # Explicit close if not using context manager
        client.close()


def main():
    """Run annotation example."""
    annotate_example()


if __name__ == "__main__":
    main()
