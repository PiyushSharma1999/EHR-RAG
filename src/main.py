"""Main entry point for the EHR RAG system."""

import argparse
import os
from pathlib import Path

from src.config import FHIR_DATA_DIR, DATABASE_URL, TOP_K
from src.ingest import ingest_fhir_files
from src.embeddings import EmbeddingModel
from src.vector_store import VectorStore
from src.retriever import Retriever
from src.generator import generate_answer


def main():
    """Main CLI for the EHR RAG system."""
    parser = argparse.ArgumentParser(description="EHR Semantic RAG System")
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Ingest command
    ingest_parser = subparsers.add_parser("ingest", help="Ingest FHIR data")
    ingest_parser.add_argument(
        "--fhir-dir",
        default=FHIR_DATA_DIR,
        help="Path to FHIR data directory",
    )
    ingest_parser.add_argument(
        "--sample",
        type=int,
        default=None,
        help="Sample N files (for testing)",
    )
    ingest_parser.add_argument(
        "--init-db",
        action="store_true",
        help="Initialize database tables",
    )

    # Query command
    query_parser = subparsers.add_parser("query", help="Ask a question")
    query_parser.add_argument("question", help="Question to ask")
    query_parser.add_argument(
        "--top-k",
        type=int,
        default=TOP_K,
        help="Number of chunks to retrieve",
    )
    query_parser.add_argument(
        "--patient-id",
        default=None,
        help="Filter to specific patient",
    )

    args = parser.parse_args()

    if args.command == "ingest":
        ingest(args)
    elif args.command == "query":
        query(args)
    else:
        parser.print_help()


def ingest(args):
    """Run data ingestion."""
    print(f"Ingesting FHIR data from {args.fhir_dir}...")

    fhir_dir = Path(args.fhir_dir)
    if not fhir_dir.exists():
        print(f"Error: {fhir_dir} does not exist")
        return

    # Initialize vector store and embedder
    vector_store = VectorStore(db_url=DATABASE_URL)
    try:
        if args.init_db:
            print("Initializing database...")
            vector_store._create_tables()

        embedder = EmbeddingModel()

        # Run ingestion
        total = ingest_fhir_files(
            fhir_dir,
            vector_store,
            embedder,
            sample=args.sample,
        )

        print(f"✓ Successfully ingested {total} chunks")

    finally:
        vector_store.close()


def query(args):
    """Run a query."""
    # Initialize components
    vector_store = VectorStore(db_url=DATABASE_URL)
    embedder = EmbeddingModel()
    retriever = Retriever(vector_store, embedder)

    try:
        print(f"Retrieving context for: {args.question}")

        # Retrieve relevant chunks
        chunks = retriever.retrieve(
            args.question,
            top_k=args.top_k,
            patient_id=args.patient_id,
        )

        if not chunks:
            print("No relevant records found.")
            return

        print(f"\n✓ Retrieved {len(chunks)} relevant chunks\n")
        print("=" * 80)

        # Generate answer
        answer, sources = generate_answer(args.question, chunks)

        print(f"Answer:\n{answer}")
        print("\n" + "=" * 80)
        print("\nSources:")
        for i, chunk in enumerate(sources, 1):
            print(f"\n[{i}] {chunk['resource_type']} ({chunk.get('date', 'N/A')})")
            print(f"    Similarity: {chunk['similarity']:.3f}")
            print(f"    Text: {chunk['text'][:100]}...")

    finally:
        vector_store.close()


if __name__ == "__main__":
    main()
