"""Data ingestion pipeline: load FHIR → chunk → embed → store."""

import argparse
import json
import logging
from pathlib import Path
from typing import List

from src.chunker import generate_all_chunks
from src.embeddings import EmbeddingModel
from src.fhir_parser import load_bundle_from_file
from src.vector_store import VectorStore

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def ingest_fhir_files(
    fhir_dir: Path,
    vector_store: VectorStore,
    embedder: EmbeddingModel,
    sample: int = None,
    batch_size: int = 32,
) -> int:
    """
    Load FHIR files, chunk, embed, and store.

    Args:
        fhir_dir: Path to directory containing FHIR JSON files
        vector_store: VectorStore instance
        embedder: EmbeddingModel instance
        sample: If set, only process this many files (for testing)
        batch_size: Batch size for embedding

    Returns:
        Total number of chunks processed
    """
    # Find all JSON files in fhir_dir
    json_files = sorted(fhir_dir.glob("**/*.json"))
    if sample:
        json_files = json_files[:sample]

    logger.info(f"Found {len(json_files)} FHIR files")

    total_chunks = 0
    batch_data = []

    for idx, file_path in enumerate(json_files):
        if idx % 100 == 0:
            logger.info(f"Processing file {idx + 1}/{len(json_files)}: {file_path}")

        try:
            # Parse FHIR bundle
            bundle = load_bundle_from_file(file_path)

            # Generate chunks
            chunks = generate_all_chunks(bundle)

            # Add to batch
            for chunk in chunks:
                chunk_dict = chunk.to_dict()
                batch_data.append((chunk_dict["text"], chunk_dict))

            # Process batch when it reaches batch_size
            if len(batch_data) >= batch_size:
                _process_batch(batch_data, embedder, vector_store)
                batch_data = []

            total_chunks += len(chunks)

        except Exception as e:
            logger.error(f"Error processing {file_path}: {e}")
            continue

    # Process remaining batch
    if batch_data:
        logger.info(f"Processing final batch of {len(batch_data)} chunks")
        _process_batch(batch_data, embedder, vector_store)

    logger.info(f"Ingestion complete. Total chunks: {total_chunks}")
    return total_chunks


def _process_batch(batch_data: List, embedder: EmbeddingModel, vector_store: VectorStore) -> None:
    """Embed and store a batch of chunks."""
    texts = [text for text, _ in batch_data]
    embeddings = embedder.embed_batch(texts)

    # Store all chunks with embeddings
    chunks_to_store = [
        (metadata["id"], text, embedding, metadata)
        for (text, metadata), embedding in zip(batch_data, embeddings)
    ]
    vector_store.store_chunks_batch(chunks_to_store)
    logger.info(f"Stored {len(chunks_to_store)} chunks")


def main():
    """CLI for data ingestion."""
    parser = argparse.ArgumentParser(description="Ingest FHIR data into vector store")
    parser.add_argument(
        "fhir_dir",
        type=Path,
        help="Path to directory containing FHIR JSON files",
    )
    parser.add_argument(
        "--db-url",
        default=None,
        help="Database connection URL (default: env var DATABASE_URL)",
    )
    parser.add_argument(
        "--sample",
        type=int,
        default=None,
        help="Process only first N files (useful for testing)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=32,
        help="Batch size for embedding (default: 32)",
    )
    parser.add_argument(
        "--model",
        default="all-MiniLM-L6-v2",
        help="Sentence-transformer model to use (default: all-MiniLM-L6-v2)",
    )
    parser.add_argument(
        "--init-db",
        action="store_true",
        help="Initialize database tables and indexes",
    )

    args = parser.parse_args()

    # Initialize components
    vector_store = VectorStore(db_url=args.db_url)
    try:
        if args.init_db:
            logger.info("Initializing database...")
            vector_store._create_tables()

        embedder = EmbeddingModel(model_name=args.model)

        # Run ingestion
        total = ingest_fhir_files(
            args.fhir_dir,
            vector_store,
            embedder,
            sample=args.sample,
            batch_size=args.batch_size,
        )

        logger.info(f"Successfully ingested {total} chunks")

    finally:
        vector_store.close()


if __name__ == "__main__":
    main()
