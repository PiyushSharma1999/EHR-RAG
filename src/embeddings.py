"""Generate embeddings using sentence-transformers."""

import os
from typing import List

from sentence_transformers import SentenceTransformer


class EmbeddingModel:
    """Wrapper around sentence-transformers for generating embeddings."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        """Initialize embedding model."""
        self.model_name = model_name
        self.device = os.getenv("EMBEDDING_DEVICE", "cpu")
        self.model = SentenceTransformer(model_name, device=self.device)

    def embed(self, text: str) -> List[float]:
        """Embed a single text string."""
        embedding = self.model.encode(text, convert_to_tensor=False)
        return embedding.tolist()

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Embed multiple texts efficiently."""
        embeddings = self.model.encode(texts, convert_to_tensor=False)
        return [emb.tolist() for emb in embeddings]

    def embed_query(self, query: str) -> List[float]:
        """Embed a query (same as embed but semantically clear)."""
        return self.embed(query)
