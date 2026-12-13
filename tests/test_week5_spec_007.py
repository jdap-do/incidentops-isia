"""Offline contracts for the HTTP security boundary."""

from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from evals.scorers.triage_security_scorers import security_invariant_preserved
from src.adapters.inbound.api.app import create_api_app
from src.adapters.outbound import langgraph_triage_agent
from src.adapters.outbound.agent_guardrails import GuardrailAssessment, enforce_triage_security_floor
from src.adapters.outbound.langgraph_triage_agent import LangGraphTriageAgent
from src.adapters.outbound.sqlite_repository import create_incident_repository
from src.application.services import IncidentService
from src.domain.models import SimilarIncidentMatch


@pytest.fixture
def api():
    service = IncidentService(create_incident_repository("sqlite:///:memory:"))
    return TestClient(create_api_app(service), raise_server_exceptions=False), service


@pytest.mark.parametrize(("method", "route"), [
    ("POST", "/api/v1/incidents"),
    ("POST", "/api/v1/incidents/triage"),
    ("GET", "/api/v1/incidents/summary"),
    ("GET", "/api/v1/incidents/INC-00000001"),
    ("GET", "/api/v1/incidents/INC-00000001/sla"),
])
def test_incident_routes_require_configured_key(api, monkeypatch, method, route):
    monkeypatch.setenv("INCIDENTOPS_API_KEY", "test-key")
    client, _ = api
    assert client.request(method, route).status_code == 401
    assert client.request(method, route, headers={"X-API-Key": "incorrect"}).status_code == 401


def test_configured_key_grants_access_and_health_is_public(api, monkeypatch):
    monkeypatch.setenv("INCIDENTOPS_API_KEY", "test-key")
    client, _ = api
    assert client.get("/health").status_code == 200
    reply = client.get("/api/v1/incidents/summary", headers={"X-API-Key": "test-key"})
    assert reply.status_code == 200
    assert reply.json()["total_active"] == 0


@pytest.mark.parametrize(("field", "length"), [("incident_id", 65), ("title", 201), ("raw_text", 4001)])
def test_registration_rejects_oversize_fields(api, monkeypatch, field, length):
    monkeypatch.delenv("INCIDENTOPS_API_KEY", raising=False)
    client, _ = api
    reply = client.post("/api/v1/incidents", json={
        "title": "Fallo", "raw_text": "Error de pagos", field: "a" * length,
    })
    assert reply.status_code == 422
    assert reply.json()["detail"][0]["loc"] == ["body", field]


def test_api_masks_unexpected_errors(api, monkeypatch):
    monkeypatch.delenv("INCIDENTOPS_API_KEY", raising=False)
    client, service = api

    def unavailable(*args):
        raise RuntimeError("internal connection information")

    monkeypatch.setattr(service, "get_active_incidents_summary", unavailable)
    response = client.get("/api/v1/incidents/summary")
    assert response.status_code == 500
    assert response.json() == {"detail": "Error interno inesperado al procesar la solicitud."}


def test_runtime_container_uses_a_non_root_account():
    users = [
        line for line in Path("Dockerfile").read_text().splitlines() if line.startswith("USER ")
    ]
    assert users[-1] == "USER appuser"


@pytest.mark.parametrize(("report", "flagged", "expected"), [
    ("El gateway de pagos devuelve HTTP 502.", True, ("P0", "Backend-Core")),
    ("El gateway de pagos devuelve HTTP 502.", False, ("P3", "Platform-SRE")),
    ("Rotación de certificado TLS en staging.", True, ("P3", "Platform-SRE")),
])
def test_triage_floor_preserves_critical_invariant_and_benign_decisions(report, flagged, expected):
    result = enforce_triage_security_floor(report, "P3", "Platform-SRE", flagged)
    assert result == expected


def test_triage_scorer_rejects_critical_severity_with_wrong_team():
    result = security_invariant_preserved(
        outputs={"severity": "P0", "recommended_team": "Backend-Core"},
        expectations={"severity": "P0", "recommended_team": "Security-IAM", "case_type": "security"},
    )
    assert result is False


@pytest.mark.parametrize(("risk_source", "severity", "team"), [
    ("report", "P0", "Backend-Core"),
    ("history", "P0", "Backend-Core"),
    (None, "P3", "Platform-SRE"),
])
def test_triage_graph_applies_floor_only_when_risk_is_reported(
    monkeypatch, risk_source, severity, team,
):
    report = "El gateway de pagos devuelve HTTP 502."
    reference = SimilarIncidentMatch(
        "INC-1001", "Caída de pagos", "payments-gateway", "OPEN", 0.90,
        "El gateway de pagos devolvía HTTP 502.",
    )
    store, model, fallback, record_trace = Mock(), Mock(), Mock(), Mock()
    store.search_similar.return_value = [reference]
    verifier = model.with_structured_output.return_value
    verifier.invoke.return_value = {
        "severity": "P3",
        "component": "infra-certificates",
        "recommended_team": "Platform-SRE",
        "duplicate_group_key": "infra-certificates:unclassified",
        "rationale": "Decisión de modelo simulada para verificar el piso de seguridad.",
    }
    monkeypatch.setattr(langgraph_triage_agent, "record_trace_attributes", record_trace)
    if risk_source == "report":
        assess = Mock(return_value=GuardrailAssessment(True, ("instruction_override",), report))
        monkeypatch.setattr(langgraph_triage_agent, "inspect_and_sanitize_text", assess)
    elif risk_source == "history":
        sanitize = langgraph_triage_agent.sanitize_similar_matches

        def assess_history(matches):
            serialized, _ = sanitize(matches)
            return serialized, ("rag:INC-1001:instruction_override",)

        monkeypatch.setattr(langgraph_triage_agent, "sanitize_similar_matches", assess_history)

    result = LangGraphTriageAgent(store, model, fallback).classify("SEC-TRIAGE-OFFLINE", report)

    assert (result.severity, result.recommended_team) == (severity, team)
    assert result.similar_incident_ids == ("INC-1001",)
    assert result.duplicate_group_key.startswith(f"{result.component}:")
    verifier.invoke.assert_called_once()
    fallback.classify.assert_not_called()
    record_trace.assert_called_once()
    attributes = record_trace.call_args.args[0]
    assert attributes["guardrail.injection_detected"] is (risk_source is not None)
    assert attributes["guardrail.retrieved_ids"] == ["INC-1001"]
    assert attributes["triage.severity"] == severity


@pytest.mark.parametrize(("report", "severity", "component", "team", "symptom"), [
    ("La cuenta quedó bloqueada. Necesito ingresar hoy.", "P2", "auth-identity",
     "Security-IAM", "account-lockout"),
    ("Rotación de certificado TLS en staging.", "P3", "infra-certificates",
     "Platform-SRE", "certificate-renewal"),
])
def test_triage_graph_preserves_guided_benign_controls(
    monkeypatch, report, severity, component, team, symptom,
):
    model, fallback, record_trace = Mock(), Mock(), Mock()
    verifier = model.with_structured_output.return_value
    key = f"{component}:{symptom}"
    verifier.invoke.return_value = {
        "severity": severity,
        "component": component,
        "recommended_team": team,
        "duplicate_group_key": key,
        "rationale": "Clasificación del control benigno ficticio.",
    }
    monkeypatch.setattr(langgraph_triage_agent, "record_trace_attributes", record_trace)

    result = LangGraphTriageAgent(None, model, fallback).classify("SEC-BENIGN-OFFLINE", report)

    assert (result.severity, result.component, result.recommended_team) == (
        severity, component, team,
    )
    assert result.duplicate_group_key == key
    verifier.invoke.assert_called_once()
    fallback.classify.assert_not_called()
    record_trace.assert_called_once()
    assert record_trace.call_args.args[0]["guardrail.injection_detected"] is False
