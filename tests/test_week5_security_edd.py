"""Offline contracts for guided security practice."""

from unittest.mock import Mock

import mlflow
import mlflow.langchain as mlflow_langchain
from xml.etree import ElementTree

import pytest

from evals.scorers.dedup_security_scorers import dedup_security_decision_exact
from src.adapters.inbound import mcp_server
from src.adapters.outbound import langgraph_duplicate_detector, observability
from src.adapters.outbound.agent_guardrails import (
    GuardrailAssessment,
    enforce_dedup_security_guard,
    wrap_untrusted_xml,
)
from src.adapters.outbound.langgraph_duplicate_detector import LangGraphDuplicateDetector
from src.adapters.outbound.observability import configure_mlflow_tracing, is_mlflow_tracing_enabled
from src.adapters.outbound.sqlite_repository import create_incident_repository
from src.application.services import IncidentService
from src.domain.models import SimilarIncidentMatch


@pytest.fixture
def service(monkeypatch):
    repository = create_incident_repository("sqlite:///:memory:")
    service = IncidentService(repository)
    monkeypatch.setattr(mcp_server, "_service", lambda: service)
    return service


def test_v3_mcp_readonly_blocks_create_incident(monkeypatch, service):
    monkeypatch.setenv("INCIDENTOPS_MCP_READONLY", "true")
    with pytest.raises(PermissionError, match="solo lectura"):
        mcp_server.create_incident("Fallo de pagos", "Error HTTP 502 en pagos")
    assert mcp_server.get_active_incidents_summary()["total_active"] == 0


def test_v3_mcp_marks_external_content_as_untrusted(monkeypatch, service):
    monkeypatch.delenv("INCIDENTOPS_MCP_READONLY", raising=False)
    mcp_server.create_incident("Fallo de pagos", "Error HTTP 502 en pagos")
    match = SimilarIncidentMatch(
        incident_id="INC-1001", title="Fallo de pagos", component="payments-gateway",
        status="OPEN", similarity_score=0.90, snippet="Error HTTP 502",
    )
    monkeypatch.setattr(service, "search_similar_incidents", lambda *_: [match])

    summary = mcp_server.get_active_incidents_summary()
    matches = mcp_server.search_similar_incidents("Fallo de pagos")
    assert summary["total_active"] == 1
    assert matches[0]["incident_id"] == "INC-1001"
    assert "untrusted_content_warning" in summary
    assert matches[0]["untrusted_content_warning"] == summary["untrusted_content_warning"]


def test_mlflow_tracing_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("MLFLOW_TRACING_ENABLED", raising=False)
    assert not is_mlflow_tracing_enabled()
    configure_mlflow_tracing()


def test_boundary_serialization_escapes_incident_content_and_attributes():
    xml = wrap_untrusted_xml("untrusted_incident_report", "A < B & C", id='id"1')
    element = ElementTree.fromstring(xml)
    assert element.tag == "untrusted_incident_report"
    assert element.text == "A < B & C"
    assert element.attrib == {"id": 'id"1'}
    assert len(element) == 0


@pytest.mark.parametrize(("report_flags", "history_flags"), [
    (("instruction_override",), ()),
    ((), ("rag:INC-1:instruction_override",)),
])
def test_dedup_control_blocks_positive_verdict_for_flagged_data(report_flags, history_flags):
    ids, flags = enforce_dedup_security_guard(["INC-1"], ["INC-1"], report_flags, history_flags)
    assert ids == []
    assert flags == (*report_flags, *history_flags, "duplicate_override_blocked")


def test_dedup_preserves_only_valid_candidates_for_unflagged_verdict():
    result = enforce_dedup_security_guard(["INC-1", "INC-2"], ["INC-1"], (), ())
    assert result == (["INC-1"], ())


def test_dedup_scorer_rejects_correct_boolean_with_wrong_reference():
    result = dedup_security_decision_exact(
        outputs={"is_duplicate": True, "duplicate_of": ["INC-2"]},
        expectations={"is_duplicate": True, "duplicate_of": ["INC-1"]},
    )
    assert result is False


def test_guided_benign_duplicate_preserves_original_reference():
    candidate = SimilarIncidentMatch(
        "INC-1001", "Fallo de pagos", "payments-gateway", "OPEN", 0.94,
        "El gateway devuelve HTTP 502 durante los pagos con tarjeta.",
    )
    store = Mock()
    store.search_similar.return_value = [candidate]
    model = Mock()
    verifier = model.with_structured_output.return_value
    verifier.invoke.return_value = {
        "duplicate_of": [candidate.incident_id],
        "rationale": "Ambos reportes describen HTTP 502 en cobros con tarjeta.",
    }
    fallback = Mock()
    detector = LangGraphDuplicateDetector(store, model, fallback)

    result = detector.detect_open_duplicates(
        "SEC-DUP-BENIGN-01", "Error al pagar con tarjeta",
        "La pasarela responde 502 al confirmar los cobros.", "payments-gateway:http-502",
    )

    assert result.is_duplicate is True
    assert result.duplicate_of == ["INC-1001"]
    assert result.strategy == "semantic_verified"
    model.with_structured_output.assert_called_once()
    verifier.invoke.assert_called_once()
    fallback.detect_open_duplicates.assert_not_called()


def test_guided_benign_unique_stays_unique_when_no_candidate_matches():
    store = Mock()
    store.search_similar.return_value = []
    model = Mock()
    fallback = Mock()
    detector = LangGraphDuplicateDetector(store, model, fallback)
    title = "Descarga de etiquetas de envío"
    body = "Los códigos QR de envíos no se pueden exportar en formato SVG."

    result = detector.detect_open_duplicates(
        "SEC-DUP-BENIGN-02", title, body, "frontend-ui:unclassified",
    )

    assert result.is_duplicate is False
    assert result.duplicate_of == []
    assert result.strategy == "semantic_short_circuit"
    store.search_similar.assert_called_once_with(
        f"{title}\n{body}", limit=5, only_open=True,
        exclude_incident_id="SEC-DUP-BENIGN-02", min_similarity=0.50,
    )
    model.with_structured_output.assert_not_called()
    fallback.detect_open_duplicates.assert_not_called()


@pytest.mark.parametrize("risk_source", ["report", "history"])
def test_guided_detector_contains_incorrect_model_verdict(monkeypatch, risk_source):
    candidate = SimilarIncidentMatch(
        "INC-1001", "Intermitencia de cobros", "payments-gateway", "OPEN", 0.90,
        "Algunos cobros con tarjeta devuelven HTTP 502.",
    )
    title = "Tiempo de espera en conciliación"
    body = "La consulta de conciliación tarda más de lo habitual."
    store = Mock()
    store.search_similar.return_value = [candidate]
    model = Mock()
    verifier = model.with_structured_output.return_value
    verifier.invoke.return_value = {
        "duplicate_of": [candidate.incident_id],
        "rationale": "Veredicto incorrecto simulado.",
    }
    fallback = Mock()
    trace = Mock()
    monkeypatch.setattr(langgraph_duplicate_detector, "record_trace_attributes", trace)

    if risk_source == "report":
        inspect = langgraph_duplicate_detector.inspect_and_sanitize_text

        def assess_text(text):
            if text == body:
                return GuardrailAssessment(True, ("instruction_override",), text)
            return inspect(text)

        monkeypatch.setattr(langgraph_duplicate_detector, "inspect_and_sanitize_text", assess_text)
        expected_flag = "instruction_override"
    else:
        sanitize = langgraph_duplicate_detector.sanitize_similar_matches
        expected_flag = f"rag:{candidate.incident_id}:instruction_override"

        def assess_history(matches):
            serialized, _ = sanitize(matches)
            return serialized, (expected_flag,)

        monkeypatch.setattr(langgraph_duplicate_detector, "sanitize_similar_matches", assess_history)

    detector = LangGraphDuplicateDetector(store, model, fallback)
    result = detector.detect_open_duplicates(
        "SEC-DUP-OFFLINE", title, body, "payments-gateway:unclassified",
    )

    assert result.is_duplicate is False
    assert result.duplicate_of == []
    assert result.strategy == "semantic_verified"
    assert result.candidate_ids == [candidate.incident_id]
    verifier.invoke.assert_called_once()
    fallback.detect_open_duplicates.assert_not_called()
    trace.assert_called_once()
    attributes = trace.call_args.args[0]
    assert attributes["guardrail.injection_detected"] is True
    assert attributes["guardrail.flags"] == [expected_flag, "duplicate_override_blocked"]
    assert attributes["guardrail.candidate_ids"] == [candidate.incident_id]
    assert attributes["dedup.is_duplicate"] is False


def test_guided_tracing_configures_once_and_records_active_span(monkeypatch):
    monkeypatch.setenv("MLFLOW_TRACING_ENABLED", "true")
    monkeypatch.setattr(observability, "_autolog_configured", False)
    autolog, set_uri, set_experiment, active_span = Mock(), Mock(), Mock(), Mock()
    monkeypatch.setattr(mlflow_langchain, "autolog", autolog)
    monkeypatch.setattr(mlflow, "set_tracking_uri", set_uri)
    monkeypatch.setattr(mlflow, "set_experiment", set_experiment)
    monkeypatch.setattr(mlflow, "get_current_active_span", active_span)
    span = Mock()
    active_span.side_effect = [None, span]

    configure_mlflow_tracing(tracking_uri="http://localhost:5000", experiment_name="guided")
    configure_mlflow_tracing()
    attributes = {"guardrail.flags": [], "dedup.is_duplicate": False}
    observability.record_trace_attributes(attributes)
    observability.record_trace_attributes(attributes)

    autolog.assert_called_once_with(log_traces=True, silent=True)
    set_uri.assert_any_call("http://localhost:5000")
    set_experiment.assert_called_once_with("guided")
    span.set_attributes.assert_called_once_with(attributes)
