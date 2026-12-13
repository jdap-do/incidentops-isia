"""Composición de adaptadores de salida y casos de uso para IncidentOps."""

from __future__ import annotations

import os
from urllib.parse import urlparse

from src.adapters.outbound.observability import configure_mlflow_tracing
from src.adapters.outbound.sqlite_repository import create_incident_repository
from src.application.ports import IncidentRepositoryPort
from src.application.services import IncidentService


def create_repository(database_url: str | None = None) -> IncidentRepositoryPort | None:
    """Resuelve el adaptador de persistencia seleccionado por ``DATABASE_URL``.

    Args:
        database_url: URL de conexión opcional. Si es ``None``, se lee desde
            ``DATABASE_URL`` del entorno. Valores vacíos o ``sqlite:`` usan SQLite;
            ``postgresql:`` usa PostgreSQL.

    Returns:
        Un adaptador que implementa ``IncidentRepositoryPort``, o ``None`` si el
        esquema no es soportado.

    Errors:
        Propaga errores de construcción del adaptador concreto cuando la URL es
        soportada pero inválida para ese motor.
    """
    resolved_url = os.environ.get("DATABASE_URL") if database_url is None else database_url
    if resolved_url is None or not resolved_url.strip():
        return create_incident_repository()
    value = resolved_url.strip()
    scheme = urlparse(value).scheme.lower()
    if scheme == "sqlite":
        return create_incident_repository(value)
    if scheme == "postgresql":
        from src.adapters.outbound.postgres_repository import create_postgres_repository

        return create_postgres_repository(value)
    return None


def create_incident_service(
    repository: IncidentRepositoryPort | None = None,
) -> IncidentService:
    """Construye ``IncidentService`` con el repositorio configurado.

    Args:
        repository: Repositorio explícito para pruebas o composición controlada.
            Si es ``None``, se resuelve mediante ``create_repository()``.

    Returns:
        Instancia de ``IncidentService`` con el puerto de persistencia inyectado
        (o ``None`` si la configuración de entorno no es soportada).

    Errors:
        No lanza por ausencia de repositorio; el servicio devuelve estado no sano
        ante verificaciones de salud cuando no hay repositorio.
    """
    configure_mlflow_tracing()
    selected = repository if repository is not None else create_repository()
    from src.adapters.outbound.langgraph_triage_agent import (
        LangGraphTriageAgent,
        RuleBasedTriageClassifier,
    )

    triage_fallback = RuleBasedTriageClassifier()
    if selected is None:
        return IncidentService(triage_classifier=triage_fallback)
    from src.adapters.outbound.langgraph_duplicate_detector import (
        HeuristicDuplicateDetector,
        LangGraphDuplicateDetector,
    )
    from src.adapters.outbound.postgres_repository import PostgreSQLIncidentRepository

    fallback = HeuristicDuplicateDetector(selected)
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return IncidentService(
            selected, duplicate_detector=fallback, triage_classifier=triage_fallback,
        )

    from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings

    from src.adapters.outbound.pgvector_semantic_store import PgVectorIncidentSemanticStore

    model = ChatGoogleGenerativeAI(
        model=os.environ.get("GEMINI_MODEL") or "gemini-3.5-flash-lite",
        google_api_key=key, timeout=15, max_retries=0,
    )
    if not isinstance(selected, PostgreSQLIncidentRepository):
        return IncidentService(
            selected, duplicate_detector=fallback,
            triage_classifier=LangGraphTriageAgent(None, model, triage_fallback),
        )
    embeddings = GoogleGenerativeAIEmbeddings(
        model=os.environ.get("GEMINI_EMBEDDING_MODEL") or "gemini-embedding-001",
        google_api_key=key, output_dimensionality=768, request_options={"timeout": 10},
    )
    store = PgVectorIncidentSemanticStore(selected.database_url, embeddings)
    return IncidentService(
        selected, semantic_store=store,
        duplicate_detector=LangGraphDuplicateDetector(store, model, fallback),
        triage_classifier=LangGraphTriageAgent(store, model, triage_fallback),
    )
