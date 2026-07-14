"""Vector store using pgvector for semantic search."""

import json
import os
from typing import Any, Dict, List, Optional, Tuple

import psycopg2
from pgvector.psycopg2 import register_vector


class VectorStore:
    """Manages vector embeddings and metadata in PostgreSQL with pgvector."""

    def __init__(self, db_url: Optional[str] = None):
        """Initialize vector store connection."""
        self.db_url = db_url or os.getenv(
            "DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/ehr_rag"
        )
        self.conn = None
        self._connect()

    def _connect(self):
        """Connect to database."""
        try:
            self.conn = psycopg2.connect(self.db_url)
            register_vector(self.conn)
        except psycopg2.Error as e:
            raise RuntimeError(f"Failed to connect to database: {e}")

    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()

    def _create_tables(self):
        """Create necessary tables if they don't exist."""
        with self.conn.cursor() as cur:
            # Create pgvector extension
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector")

            # Create chunks table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS chunks (
                    id TEXT PRIMARY KEY,
                    text TEXT NOT NULL,
                    patient_id TEXT NOT NULL,
                    resource_type TEXT NOT NULL,
                    date TEXT,
                    encounter_id TEXT,
                    codes JSONB,
                    embedding vector(384),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Create index for vector similarity search
            cur.execute("""
                CREATE INDEX IF NOT EXISTS chunks_embedding_idx
                ON chunks USING ivfflat (embedding vector_cosine_ops)
                WITH (lists = 100)
            """)

            # Create index for patient_id filtering
            cur.execute("""
                CREATE INDEX IF NOT EXISTS chunks_patient_id_idx
                ON chunks (patient_id)
            """)

            # Create index for resource_type filtering
            cur.execute("""
                CREATE INDEX IF NOT EXISTS chunks_resource_type_idx
                ON chunks (resource_type)
            """)

            self.conn.commit()

    def store_chunk(self, chunk_id: str, text: str, embedding: List[float],
                   metadata: Dict[str, Any]) -> None:
        """Store a single chunk with embedding."""
        embedding_str = json.dumps(embedding)

        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO chunks (id, text, patient_id, resource_type, date,
                                  encounter_id, codes, embedding)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s::vector)
                ON CONFLICT (id) DO UPDATE SET
                    text = EXCLUDED.text,
                    embedding = EXCLUDED.embedding,
                    updated_at = CURRENT_TIMESTAMP
            """, (
                chunk_id,
                text,
                metadata.get("patient_id"),
                metadata.get("resource_type"),
                metadata.get("date"),
                metadata.get("encounter_id"),
                json.dumps(metadata.get("codes")) if metadata.get("codes") else None,
                embedding_str,
            ))
        self.conn.commit()

    def store_chunks_batch(self, chunks: List[Tuple[str, str, List[float], Dict[str, Any]]]) -> None:
        """Batch insert chunks with embeddings."""
        with self.conn.cursor() as cur:
            for chunk_id, text, embedding, metadata in chunks:
                embedding_str = json.dumps(embedding)
                cur.execute("""
                    INSERT INTO chunks (id, text, patient_id, resource_type, date,
                                      encounter_id, codes, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s::vector)
                    ON CONFLICT (id) DO UPDATE SET
                        text = EXCLUDED.text,
                        embedding = EXCLUDED.embedding,
                        updated_at = CURRENT_TIMESTAMP
                """, (
                    chunk_id,
                    text,
                    metadata.get("patient_id"),
                    metadata.get("resource_type"),
                    metadata.get("date"),
                    metadata.get("encounter_id"),
                    json.dumps(metadata.get("codes")) if metadata.get("codes") else None,
                    embedding_str,
                ))
        self.conn.commit()

    def search(self, query_embedding: List[float], limit: int = 5,
              patient_id: Optional[str] = None,
              resource_types: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """Search for similar chunks using vector similarity."""
        embedding_str = json.dumps(query_embedding)

        query = """
            SELECT id, text, patient_id, resource_type, date, encounter_id, codes,
                   1 - (embedding <=> %s::vector) as similarity
            FROM chunks
            WHERE 1=1
        """
        params = [embedding_str]

        if patient_id:
            query += " AND patient_id = %s"
            params.append(patient_id)

        if resource_types:
            placeholders = ",".join(["%s"] * len(resource_types))
            query += f" AND resource_type IN ({placeholders})"
            params.extend(resource_types)

        query += f" ORDER BY embedding <=> %s::vector LIMIT %s"
        params.append(embedding_str)
        params.append(limit)

        with self.conn.cursor() as cur:
            cur.execute(query, params)
            results = cur.fetchall()

        return [
            {
                "id": row[0],
                "text": row[1],
                "patient_id": row[2],
                "resource_type": row[3],
                "date": row[4],
                "encounter_id": row[5],
                "codes": json.loads(row[6]) if row[6] else None,
                "similarity": float(row[7]),
            }
            for row in results
        ]

    def get_chunk(self, chunk_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a single chunk by ID."""
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT id, text, patient_id, resource_type, date, encounter_id, codes
                FROM chunks WHERE id = %s
            """, (chunk_id,))
            row = cur.fetchone()

        if not row:
            return None

        return {
            "id": row[0],
            "text": row[1],
            "patient_id": row[2],
            "resource_type": row[3],
            "date": row[4],
            "encounter_id": row[5],
            "codes": json.loads(row[6]) if row[6] else None,
        }

    def get_patient_chunks(self, patient_id: str) -> List[Dict[str, Any]]:
        """Get all chunks for a specific patient."""
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT id, text, patient_id, resource_type, date, encounter_id, codes
                FROM chunks WHERE patient_id = %s
                ORDER BY date ASC
            """, (patient_id,))
            results = cur.fetchall()

        return [
            {
                "id": row[0],
                "text": row[1],
                "patient_id": row[2],
                "resource_type": row[3],
                "date": row[4],
                "encounter_id": row[5],
                "codes": json.loads(row[6]) if row[6] else None,
            }
            for row in results
        ]

    def count_chunks(self) -> int:
        """Get total number of chunks in store."""
        with self.conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM chunks")
            return cur.fetchone()[0]

    def delete_all_chunks(self) -> None:
        """Delete all chunks (useful for testing/reindexing)."""
        with self.conn.cursor() as cur:
            cur.execute("DELETE FROM chunks")
        self.conn.commit()
