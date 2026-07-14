"""Retrieval from vector store with semantic search and filtering."""

from typing import Any, Dict, List, Optional

from src.embeddings import EmbeddingModel
from src.vector_store import VectorStore


class Retriever:
    """Retrieves relevant chunks for a query."""

    def __init__(self, vector_store: VectorStore, embedder: EmbeddingModel):
        """Initialize retriever."""
        self.vector_store = vector_store
        self.embedder = embedder

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        patient_id: Optional[str] = None,
        resource_types: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve top-k relevant chunks for a query.

        Args:
            query: Natural language query
            top_k: Number of results to return
            patient_id: Optional filter to specific patient
            resource_types: Optional filter to specific resource types

        Returns:
            List of relevant chunks with metadata and similarity scores
        """
        # Embed the query
        query_embedding = self.embedder.embed_query(query)

        # Search in vector store
        results = self.vector_store.search(
            query_embedding=query_embedding,
            limit=top_k,
            patient_id=patient_id,
            resource_types=resource_types,
        )

        return results

    def retrieve_summary_chunks(self, patient_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get patient summary chunks (useful for broad questions)."""
        results = self.vector_store.search(
            query_embedding=[0.0] * 384,  # Dummy embedding
            limit=1,
            patient_id=patient_id,
            resource_types=["PatientSummary"],
        )
        # This is a hack - in practice we'd want a dedicated method
        # For now, we'll just search by resource type and patient
        return results
