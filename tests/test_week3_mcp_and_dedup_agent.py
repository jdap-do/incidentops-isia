"""Regresiones sin red para correlación semántica y herramientas MCP."""

from datetime import datetime
from math import sqrt

import pytest

from src.adapters.inbound import mcp_server
from src.adapters.outbound.langgraph_duplicate_detector import LangGraphDuplicateDetector
from src.adapters.outbound.sqlite_repository import create_incident_repository
from src.application.services import IncidentService
from src.domain.models import DuplicateDetectionResult, SimilarIncidentMatch


class MemorySearch:
    def __init__(self, rows=()):
        self.rows = list(rows)
        self.calls = []

    def index_incident(self, incident_id, title, raw_text, component, status):
        self.rows.append(SimilarIncidentMatch(incident_id, title, component, status, 0, raw_text))

    def search_similar(
        self, query_text, limit=5, only_open=True, exclude_incident_id=None, min_similarity=0.45,
    ):
        self.calls.append((query_text, limit, only_open, exclude_incident_id, min_similarity))
        matches = []
        for row in self.rows:
            if row.incident_id == exclude_incident_id or (only_open and row.status == "RESOLVED"):
                continue
            score = self._cosine(query_text, f"{row.title} {row.snippet}")
            if score >= min_similarity:
                matches.append(SimilarIncidentMatch(
                    row.incident_id, row.title, row.component, row.status, score, row.snippet,
                ))
        return sorted(matches, key=lambda match: -match.similarity_score)[:limit]

    @staticmethod
    def _cosine(first, second):
        def embed(text):
            words = text.lower()
            return (
                1,
                int(any(marker in words for marker in ("tarjeta", "checkout", "cobro"))),
                int("redis" in words),
            )

        left, right = embed(first), embed(second)
        return sum(a * b for a, b in zip(left, right)) / sqrt(
            sum(a * a for a in left) * sum(b * b for b in right)
        )


class FakeVerifier:
    def __init__(self, ids=(), fail=False):
        self.ids = ids
        self.fail = fail
        self.calls = 0

    def with_structured_output(self, schema):
        self.schema = schema
        return self

    def invoke(self, messages):
        self.calls += 1
        if self.fail:
            raise TimeoutError("simulado")
        return self.schema(duplicate_of=list(self.ids), rationale="Comparación de causa")


class FakeFallback:
    def detect_open_duplicates(self, incident_id, title, raw_text, duplicate_group_key):
        return DuplicateDetectionResult(False, [], "heuristic_fallback", "Respaldo", [])


@pytest.mark.parametrize(("candidate", "accepted", "failing", "strategy"), [
    (True, True, False, "semantic_verified"),
    (True, False, False, "semantic_verified"),
    (False, False, False, "semantic_short_circuit"),
    (True, False, True, "heuristic_fallback"),
])
def test_duplicate_paths(candidate, accepted, failing, strategy):
    if candidate and not accepted and not failing:
        component, title = "auth-identity", "Sesiones Redis"
        prior = "Timeout del pool de conexiones Redis durante el checkout."
        report = "Redis se quedó sin memoria y rechaza tokens de sesión."
    else:
        component, title = "payments-gateway", "Checkout"
        prior = "El gateway de pagos devuelve HTTP 502 en cobros con tarjeta."
        report = "Los clientes no logran finalizar compras con tarjeta."
    row = SimilarIncidentMatch("INC-00003201", title, component, "OPEN", 0, prior)
    store = MemorySearch([row] if candidate else [])
    judge = FakeVerifier([row.incident_id] if accepted else [], fail=failing)
    graph = LangGraphDuplicateDetector(store, judge, FakeFallback())
    result = graph.detect_open_duplicates("INC-00003202", title, report, f"{component}:unclassified")
    assert result.strategy == strategy
    assert result.duplicate_of == ([row.incident_id] if accepted else [])
    assert judge.calls == int(candidate)
    assert store.calls[0][1:] == (5, True, "INC-00003202", 0.50)


def test_mcp_registers_and_searches(monkeypatch):
    store = MemorySearch()
    repo = create_incident_repository("sqlite:///:memory:")
    monkeypatch.setattr(mcp_server, "_service", lambda: IncidentService(repo, semantic_store=store))
    result = mcp_server.create_incident(
        "Pagos", "Error 502 en cobros con tarjeta", "INC-00003201",
        datetime(2026, 11, 5).isoformat(),
    )
    assert result["incident"]["incident_id"] == "INC-00003201"
    assert mcp_server.search_similar_incidents("cobros")[0]["incident_id"] == "INC-00003201"
