"""Business boundaries for the quality gate."""

from datetime import datetime

import pytest

from src.adapters.outbound.sqlite_repository import create_incident_repository
from src.application.services import (
    IncidentNotFound,
    IncidentService,
    InvalidRegistrationInput,
    InvalidSemanticSearch,
    RegistrationInput,
    RepositoryNotConfigured,
)
from src.domain.models import Incident, SimilarIncidentMatch
from src.domain.sla_calculator import evaluate_sla_status
from src.domain.triage_rules import classify_incident_report


@pytest.mark.parametrize(("severity", "elapsed", "breached", "escalated"), [
    ("P0", 63 * 60, True, True),
    ("P2", 60, False, False),
])
def test_weekend_calculation_distinguishes_sla_policies(severity, elapsed, breached, escalated):
    incident = Incident(
        "INC-00000001", "Fallo", "reporting-api", severity, "OPEN",
        datetime(2026, 12, 11, 17, 30),
    )
    result = evaluate_sla_status(incident, datetime(2026, 12, 14, 8, 30))
    assert (result.elapsed_minutes, result.is_breached, result.requires_escalation) == (
        elapsed, breached, escalated,
    )


def test_closed_incident_uses_resolution_time_at_exact_limit():
    incident = Incident(
        "INC-00000002", "Pagos", "payments-gateway", "P0", "RESOLVED",
        datetime(2026, 12, 11, 17), resolved_at=datetime(2026, 12, 11, 18),
    )
    result = evaluate_sla_status(incident, datetime(2026, 12, 14, 9))
    assert result.elapsed_minutes == result.allowed_minutes == 60
    assert result.remaining_minutes == 0
    assert result.is_breached is False
    assert result.requires_escalation is False


def test_sla_rejects_reference_before_creation():
    start = datetime(2026, 12, 11, 9)
    incident = Incident("INC-00000003", "Fallo", "reporting-api", "P2", "OPEN", start)
    with pytest.raises(ValueError, match="anterior"):
        evaluate_sla_status(incident, datetime(2026, 12, 11, 8))


@pytest.mark.parametrize(("report", "severity", "team", "key"), [
    ("Gateway de pagos con HTTP 502", "P0", "Backend-Core", "payments-gateway:http-502"),
    ("La cuenta quedó bloqueada. Necesito ingresar hoy.", "P2", "Security-IAM",
     "auth-identity:account-lockout"),
    ("Rotación de certificado TLS en staging.", "P3", "Platform-SRE",
     "infra-certificates:certificate-renewal"),
])
def test_triage_preserves_contract_regardless_of_incident_id(report, severity, team, key):
    result = classify_incident_report("INC-UNRELATED", report)
    assert (result.severity, result.recommended_team, result.duplicate_group_key) == (
        severity, team, key,
    )


def test_missing_incident_raises_business_exception():
    service = IncidentService(create_incident_repository("sqlite:///:memory:"))
    with pytest.raises(IncidentNotFound, match="INC-00000004"):
        service.get_incident("INC-00000004")


def test_invalid_registration_leaves_repository_empty():
    service = IncidentService(create_incident_repository("sqlite:///:memory:"))
    registered_at = datetime(2026, 12, 12, 10)
    with pytest.raises(InvalidRegistrationInput):
        service.register_incident(
            RegistrationInput(title="   ", raw_text="Error HTTP 502 en pagos"),
            registered_at=registered_at,
        )
    assert service.get_active_incidents_summary(None, registered_at).total_active == 0


def test_registration_requires_repository():
    service = IncidentService()
    with pytest.raises(RepositoryNotConfigured):
        service.register_incident(
            RegistrationInput(title="Pagos", raw_text="Error HTTP 502 en pagos"),
            registered_at=datetime(2026, 12, 12, 10),
        )


def test_registration_returns_prior_open_equivalent_without_including_itself():
    service = IncidentService(create_incident_repository("sqlite:///:memory:"))
    registered_at = datetime(2026, 12, 12, 10)
    raw_text = "El gateway de pagos devuelve HTTP 502"
    first = service.register_incident(
        RegistrationInput(title="Pagos A", raw_text=raw_text, incident_id="INC-00000001"),
        registered_at=registered_at,
    )
    second = service.register_incident(
        RegistrationInput(title="Pagos B", raw_text=raw_text, incident_id="INC-00000002"),
        registered_at=registered_at,
    )
    assert first.duplicate_incident_ids == []
    assert second.duplicate_incident_ids == [first.incident.incident_id]
    assert service.get_active_incidents_summary(None, registered_at).total_active == 2


class RecordingSemanticStore:
    def __init__(self, match):
        self.match = match
        self.calls = []

    def search_similar(self, query, limit, only_open):
        self.calls.append((query, limit, only_open))
        return [self.match]


def test_search_validates_before_querying_and_forwards_options():
    match = SimilarIncidentMatch(
        "INC-00000001", "Pagos", "payments-gateway", "OPEN", 0.9, "Fallo de pagos",
    )
    store = RecordingSemanticStore(match)
    service = IncidentService(semantic_store=store)

    with pytest.raises(InvalidSemanticSearch):
        service.search_similar_incidents("   ", limit=2)
    with pytest.raises(InvalidSemanticSearch):
        service.search_similar_incidents("Pagos", limit=0)
    assert store.calls == []
    assert service.search_similar_incidents("Pagos", limit=2, only_open=False) == [match]
    assert store.calls == [("Pagos", 2, False)]


def test_search_requires_semantic_store():
    with pytest.raises(InvalidSemanticSearch, match="no está configurado"):
        IncidentService().search_similar_incidents("Pagos")
