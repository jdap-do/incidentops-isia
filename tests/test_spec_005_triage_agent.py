"""Escenarios BDD del triaje agéntico con dobles en memoria."""

import json

import pytest
from fastapi.testclient import TestClient
from mcp.server.mcpserver.exceptions import ToolError
from typer.testing import CliRunner

from src.adapters.inbound import mcp_server
from src.adapters.inbound.api.app import create_api_app
from src.adapters.inbound.cli import create_cli_app
from src.adapters.outbound.langgraph_triage_agent import (
    LangGraphTriageAgent,
    RuleBasedTriageClassifier,
)
from src.adapters.outbound.sqlite_repository import create_incident_repository
from src.application.services import IncidentService
from src.domain.models import SimilarIncidentMatch

REPORT = "La facturación completa quedó detenida y nadie logra finalizar la compra."
ID = "INC-00003501"


class History:
    def __init__(self, *, fail=False):
        self.fail = fail
        self.calls = []

    def search_similar(self, query, **kwargs):
        self.calls.append((query, kwargs))
        if self.fail:
            raise TimeoutError("simulado")
        return [SimilarIncidentMatch(
            "INC-00003500", "Caída de cobros", "payments-gateway", "RESOLVED", 0.9, "Error 502",
        )]

    def index_incident(self, *args):
        pass


class Model:
    def __init__(self, *, fail=False, severity="P0"):
        self.fail = fail
        self.severity = severity
        self.calls = []

    def with_structured_output(self, schema):
        return self

    def invoke(self, messages):
        self.calls.append(messages)
        if self.fail:
            raise TimeoutError("simulado")
        return dict(
            severity=self.severity, component="payments-gateway",
            recommended_team="Backend-Core", duplicate_group_key="payments-gateway:service-outage",
            rationale="Caída total de facturación",
        )


@pytest.fixture
def setup_agent(monkeypatch):
    history = History()
    model = Model()
    fallback = RuleBasedTriageClassifier()
    repo = create_incident_repository("sqlite:///:memory:")
    agent = LangGraphTriageAgent(history, model, fallback)
    service = IncidentService(repo, semantic_store=history, triage_classifier=agent)
    monkeypatch.setattr(mcp_server, "_service", lambda: service)
    return service, history, model


def test_paraphrase_is_critical(setup_agent):
    service, _, _ = setup_agent
    result = service.triage_incident(ID, REPORT)
    assert (result.severity, result.component, result.recommended_team, result.strategy) == (
        "P0", "payments-gateway", "Backend-Core", "langgraph_agent",
    )


def test_history_includes_related_resolved_incident(setup_agent):
    service, history, model = setup_agent
    assert service.triage_incident(ID, REPORT).similar_incident_ids == ("INC-00003500",)
    assert history.calls == [(REPORT, dict(
        limit=3, only_open=False, exclude_incident_id=ID, min_similarity=0.45,
    ))]
    assert "INC-00003500" in model.calls[0][1][1]


def test_search_failure_still_classifies():
    model = Model()
    agent = LangGraphTriageAgent(History(fail=True), model, RuleBasedTriageClassifier())
    result = agent.classify(ID, REPORT)
    assert result.strategy == "langgraph_agent"
    assert result.similar_incident_ids == ()


@pytest.mark.parametrize("model", [None, Model(fail=True), Model(severity="P9")])
def test_no_model_or_failed_reasoning_uses_fallback(model):
    fallback = RuleBasedTriageClassifier()
    assert LangGraphTriageAgent(History(), model, fallback).classify(ID, REPORT) == (
        fallback.classify(ID, REPORT)
    )


def test_blank_input_is_rejected_before_agent(setup_agent):
    service, history, model = setup_agent
    rest = TestClient(create_api_app(service))
    assert rest.post("/api/v1/incidents/triage", json={"incident_id": ID, "raw_text": " "}).status_code == 422
    assert CliRunner().invoke(create_cli_app(service), ["triage", "--incident-id", ID, "--raw-text", " "]).exit_code == 1
    with pytest.raises(ToolError):
        mcp_server.triage_incident(ID, " ")
    assert not history.calls and not model.calls


def test_adapters_share_triage_and_expose_registration_strategy(setup_agent):
    service, _, _ = setup_agent
    rest = TestClient(create_api_app(service))
    response = rest.post("/api/v1/incidents/triage", json={"incident_id": ID, "raw_text": REPORT})
    cli = CliRunner().invoke(create_cli_app(service), ["triage", "--incident-id", ID, "--raw-text", REPORT])
    assert response.status_code == 200 and cli.exit_code == 0
    assert response.json() == json.loads(cli.stdout) == mcp_server.triage_incident(ID, REPORT)
    created = mcp_server.create_incident("Checkout", REPORT, ID)
    assert created["incident"]["severity"] == "P0"
    assert created["triage_strategy"] == "langgraph_agent"
    assert created["similar_incident_ids"] == ["INC-00003500"]
