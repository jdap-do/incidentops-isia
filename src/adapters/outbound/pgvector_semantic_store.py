"""Índice semántico de incidentes con pgvector y embeddings Gemini."""

from contextlib import contextmanager

import psycopg
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from pgvector.psycopg import register_vector

from src.domain.models import IncidentStatus, SimilarIncidentMatch


class PgVectorIncidentSemanticStore:
    """Guarda y recupera representaciones de 768 dimensiones."""

    def __init__(self, dsn: str, embeddings=None, *, model="gemini-embedding-001"):
        self._dsn = dsn
        self._embeddings = embeddings if embeddings is not None else (
            GoogleGenerativeAIEmbeddings(model=model, output_dimensionality=768)
        )
        self._schema_ready = False

    @contextmanager
    def _connection(self):
        with psycopg.connect(self._dsn, connect_timeout=5) as conn:
            if not self._schema_ready:
                conn.execute("SELECT pg_advisory_xact_lock(601202601)")
                conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
                conn.commit()
            register_vector(conn)
            if not self._schema_ready:
                conn.execute("SELECT pg_advisory_xact_lock(601202602)")
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS incident_embeddings (
                        incident_id TEXT PRIMARY KEY,
                        title TEXT NOT NULL,
                        raw_text TEXT NOT NULL,
                        component TEXT NOT NULL,
                        status TEXT NOT NULL,
                        embedding vector(768) NOT NULL
                    )
                """)
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS incident_embeddings_cosine_idx
                    ON incident_embeddings USING hnsw (embedding vector_cosine_ops)
                """)
                conn.commit()
                self._schema_ready = True
            yield conn

    def index_incident(
        self, incident_id: str, title: str, raw_text: str, component: str,
        status: IncidentStatus,
    ) -> None:
        embedding = self._embeddings.embed_documents([f"{title}\n{raw_text}"])[0]
        with self._connection() as conn:
            conn.execute("""
                INSERT INTO incident_embeddings
                    (incident_id, title, raw_text, component, status, embedding)
                VALUES (%s, %s, %s, %s, %s, %s::vector)
                ON CONFLICT (incident_id) DO UPDATE SET
                    title = EXCLUDED.title, raw_text = EXCLUDED.raw_text,
                    component = EXCLUDED.component, status = EXCLUDED.status,
                    embedding = EXCLUDED.embedding
            """, (incident_id, title, raw_text, component, status, embedding))

    def search_similar(
        self, query_text: str, limit: int = 5, only_open: bool = True,
        exclude_incident_id: str | None = None, min_similarity: float = 0.45,
    ) -> list[SimilarIncidentMatch]:
        embedding = self._embeddings.embed_query(query_text)
        with self._connection() as conn:
            rows = conn.execute("""
                SELECT incident_id, title, component, status,
                       1 - (embedding <=> %s::vector) AS similarity_score,
                       left(raw_text, 500)
                FROM incident_embeddings
                WHERE (NOT %s OR status IN ('OPEN', 'IN_PROGRESS', 'ESCALATION_REQUIRED'))
                    AND incident_id IS DISTINCT FROM %s
                    AND (embedding <=> %s::vector) <= 1 - %s
                ORDER BY embedding <=> %s::vector
                LIMIT %s
            """, (embedding, only_open, exclude_incident_id, embedding,
                  min_similarity, embedding, limit)).fetchall()
        return [SimilarIncidentMatch(*row) for row in rows]
