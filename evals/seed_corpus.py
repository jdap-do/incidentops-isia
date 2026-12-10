"""Siembra reproducible de ocho incidentes en PostgreSQL de evaluación."""

import json
import os
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from src.adapters.outbound.factory import create_repository
from src.adapters.outbound.pgvector_semantic_store import PgVectorIncidentSemanticStore
from src.domain.models import Incident
from src.domain.triage_rules import classify_incident_report

SAMPLE_PATH = Path(__file__).resolve().parents[1] / "data" / "sample_incidents.json"
TITLES = {
    "INC-1001": "Caída del gateway de pagos con HTTP 502",
    "INC-1002": "Bloqueo de cuenta después de varios intentos",
    "INC-1003": "Lentitud del dashboard de reportes históricos",
    "INC-1004": "Cambio de color del botón de exportación",
    "INC-1005": "Saturación del pool de conexiones de PostgreSQL",
    "INC-1007": "Exposición de facturas de otra organización",
    "INC-1009": "Lentitud al exportar reportes a Excel",
    "INC-1010": "Próximo vencimiento de certificado TLS en staging",
}


def _target(dsn: str) -> tuple[str, int, str]:
    url = urlsplit(dsn)
    if url.scheme != "postgresql" or not url.hostname or url.query or url.fragment:
        raise ValueError("Se requiere una URL PostgreSQL directa sin parámetros.")
    host = url.hostname
    if host in {"localhost", "::1", "127.0.0.1"}:
        host = "loopback"
    return host, url.port or 5432, url.path.removeprefix("/")


def resolve_eval_database_url(eval_dsn: str | None = None) -> str:
    dsn = eval_dsn if eval_dsn is not None else os.environ.get("EVAL_DATABASE_URL", "")
    target = _target(dsn)
    if target != ("loopback", 5433, "incidentops_eval"):
        raise ValueError("EVAL_DATABASE_URL debe apuntar a incidentops_eval local en el puerto 5433.")
    production = os.environ.get("DATABASE_URL", "")
    if production and urlsplit(production).scheme == "postgresql":
        configured = urlsplit(production)
        prod_host = configured.hostname
        prod_port = configured.port or 5432
        if prod_host in {"localhost", "::1", "127.0.0.1"} and prod_port == 5433:
            raise ValueError("DATABASE_URL usa el mismo servidor que EVAL_DATABASE_URL.")
    return dsn


def reset_eval_tables(eval_dsn: str) -> None:
    dsn = resolve_eval_database_url(eval_dsn)
    with psycopg.connect(dsn, connect_timeout=5) as conn:
        if conn.execute("SELECT current_database()").fetchone()[0] != "incidentops_eval":
            raise RuntimeError("PostgreSQL no confirmó el nombre de la base de evaluación.")
        for exists, statement in (
            ("incident_embeddings", "TRUNCATE TABLE public.incident_embeddings"),
            ("incidents", "TRUNCATE TABLE public.incidents"),
        ):
            if conn.execute("SELECT to_regclass(%s)", (f"public.{exists}",)).fetchone()[0]:
                conn.execute(statement)


def load_seed_corpus(sample_path=SAMPLE_PATH) -> list[Incident]:
    rows = json.loads(Path(sample_path).read_text(encoding="utf-8"))
    selected = [row for row in rows if row["id"] in TITLES]
    if len(selected) != len(TITLES) or {row["id"] for row in selected} != TITLES.keys():
        raise ValueError("La muestra debe contener exactamente una fila por incidente canónico.")
    incidents = []
    for row in selected:
        incident_id = row["id"]
        raw_text = row["raw_text"]
        triage = classify_incident_report(incident_id, raw_text)
        incident = Incident(
            incident_id=incident_id, title=TITLES[incident_id], component=triage.component,
            severity=triage.severity, status="OPEN", created_at=datetime.fromisoformat(row["created_at"]),
            raw_text=raw_text, duplicate_group_key=triage.duplicate_group_key,
        )
        incidents.append(incident)
    return incidents


def seed_eval_corpus(repository, semantic_store=None, sample_path=SAMPLE_PATH) -> list[str]:
    incidents = load_seed_corpus(sample_path)
    for incident in incidents:
        repository.save_incident(incident)
        if semantic_store is not None:
            semantic_store.index_incident(
                incident.incident_id, incident.title, incident.raw_text,
                incident.component, incident.status,
            )
    return [incident.incident_id for incident in incidents]


def prepare_eval_environment():
    dsn = resolve_eval_database_url()
    if not os.environ.get("GEMINI_API_KEY", "").strip():
        raise ValueError("GEMINI_API_KEY es necesaria para indexar el corpus.")
    embeddings = GoogleGenerativeAIEmbeddings(
        model=os.environ.get("GEMINI_EMBEDDING_MODEL") or "gemini-embedding-001",
        output_dimensionality=768,
    )
    repository = create_repository(dsn)
    store = PgVectorIncidentSemanticStore(dsn, embeddings)
    reset_eval_tables(dsn)
    return repository, store, seed_eval_corpus(repository, store)


def main():
    _, _, ids = prepare_eval_environment()
    print("Incidentes indexados:", ", ".join(ids))


if __name__ == "__main__":
    main()
