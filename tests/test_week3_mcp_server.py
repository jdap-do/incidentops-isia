"""Pruebas unitarias y de protocolo MCP del adaptador IncidentOps (Bloque 1)."""

from __future__ import annotations

from dataclasses import asdict

import json

import anyio
import pytest
from mcp.client._memory import InMemoryTransport
from mcp.client.client import Client
from mcp.server.mcpserver.exceptions import ToolError

from src.adapters.inbound import mcp_server
from src.adapters.outbound.sqlite_repository import create_incident_repository
from src.application.services import IncidentService


@pytest.fixture
def service() -> IncidentService:
    return IncidentService(create_incident_repository("sqlite:///:memory:"))


@pytest.fixture(autouse=True)
def patch_mcp_service(monkeypatch: pytest.MonkeyPatch, service: IncidentService) -> None:
    monkeypatch.setattr(mcp_server, "_service", lambda: service)


def test_triage_incident_returns_expected_dict(service: IncidentService) -> None:
    result = mcp_server.triage_incident(
        "INC-1001",
        "El gateway de pagos devuelve HTTP 502 Bad Gateway en cobros con tarjeta.",
    )

    expected = asdict(
        service.triage_incident(
            "INC-1001",
            "El gateway de pagos devuelve HTTP 502 Bad Gateway en cobros con tarjeta.",
        )
    )
    expected["similar_incident_ids"] = list(expected["similar_incident_ids"])
    assert result == expected
    assert result["severity"] == "P0"
    assert result["component"] == "payments-gateway"


def test_triage_incident_rejects_blank_input() -> None:
    with pytest.raises(ToolError, match=r"incident_id no puede estar vac[ií]o\."):
        mcp_server.triage_incident("", "texto")
    with pytest.raises(ToolError, match=r"raw_text no puede estar vac[ií]o\."):
        mcp_server.triage_incident("INC-1", "   ")


def test_create_incident_persists_and_returns_snapshot() -> None:
    result = mcp_server.create_incident(
        title="Fallo de pagos",
        raw_text="El gateway de pagos devuelve HTTP 502 Bad Gateway en cobros con tarjeta.",
        incident_id="INC-00003001",
        created_at="2026-11-24T10:00:00",
    )

    assert result["duplicate_incident_ids"] == []
    incident = result["incident"]
    assert incident["incident_id"] == "INC-00003001"
    assert incident["title"] == "Fallo de pagos"
    assert incident["severity"] == "P0"
    assert incident["status"] == "OPEN"
    assert incident["created_at"] == "2026-11-24T10:00:00"
    assert "raw_text" not in incident


def test_create_incident_reports_open_duplicates() -> None:
    first = mcp_server.create_incident(
        title="Fallo de pagos",
        raw_text="El gateway de pagos devuelve HTTP 502 Bad Gateway en cobros con tarjeta.",
        incident_id="INC-00003002",
        created_at="2026-11-24T10:00:00",
    )
    second = mcp_server.create_incident(
        title="Fallo de pagos 2",
        raw_text="El gateway de pagos devuelve HTTP 502 Bad Gateway en cobros con tarjeta.",
        incident_id="INC-00003003",
        created_at="2026-11-24T10:05:00",
    )

    assert first["duplicate_incident_ids"] == []
    assert second["duplicate_incident_ids"] == ["INC-00003002"]


def test_create_incident_rejects_duplicate_id() -> None:
    mcp_server.create_incident(
        title="Fallo de pagos",
        raw_text="El gateway de pagos devuelve HTTP 502 Bad Gateway en cobros con tarjeta.",
        incident_id="INC-00003004",
        created_at="2026-11-24T10:00:00",
    )
    with pytest.raises(ToolError, match="incident_id ya existe: INC-00003004."):
        mcp_server.create_incident(
            title="Otro",
            raw_text="El gateway de pagos devuelve HTTP 502 Bad Gateway en cobros con tarjeta.",
            incident_id="INC-00003004",
            created_at="2026-11-24T10:01:00",
        )


def test_get_active_incidents_summary_returns_expected_dict() -> None:
    mcp_server.create_incident(
        title="Fallo de pagos",
        raw_text="El gateway de pagos devuelve HTTP 502 Bad Gateway en cobros con tarjeta.",
        incident_id="INC-00003005",
        created_at="2026-11-24T10:00:00",
    )

    result = mcp_server.get_active_incidents_summary(reference_time="2026-11-24T10:01:00")

    assert result["reference_time"] == "2026-11-24T10:01:00"
    assert result["total_active"] == 1
    assert result["breached_count"] == 0
    assert result["details"][0]["severity"] == "P0"


def test_get_active_incidents_summary_rejects_invalid_reference_time() -> None:
    with pytest.raises(ToolError, match="reference_time debe ser una fecha ISO-8601 local naive"):
        mcp_server.get_active_incidents_summary(reference_time="not-a-date")


def test_evaluate_incident_sla_returns_expected_dict() -> None:
    mcp_server.create_incident(
        title="Fallo de pagos",
        raw_text="El gateway de pagos devuelve HTTP 502 Bad Gateway en cobros con tarjeta.",
        incident_id="INC-00003006",
        created_at="2026-11-23T10:00:00",
    )

    result = mcp_server.evaluate_incident_sla(
        "INC-00003006", reference_time="2026-11-23T11:01:00"
    )

    assert result["incident_id"] == "INC-00003006"
    assert result["elapsed_minutes"] == 61
    assert result["allowed_minutes"] == 60
    assert result["is_breached"] is True
    assert result["requires_escalation"] is True


def test_evaluate_incident_sla_reports_not_found() -> None:
    with pytest.raises(ToolError, match="incidente no encontrado: INC-FFFFFFFF."):
        mcp_server.evaluate_incident_sla("INC-FFFFFFFF", reference_time="2026-11-24T10:00:00")


def test_check_health_reports_connected(service: IncidentService) -> None:
    result = mcp_server.check_health()
    assert result == {"status": "ok", "database": "connected"}


def test_check_health_reports_unavailable_when_repository_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(mcp_server, "_service", lambda: IncidentService(None))
    result = mcp_server.check_health()
    assert result == {"status": "error", "database": "unavailable"}

INVALID_ID_ERROR = "incident_id debe estar vacío o tener formato INC-<HEX8>."
INVALID_CREATED_AT_ERROR = "created_at debe ser una fecha ISO-8601 local naive."


def test_create_incident_rejects_invalid_incident_id_format() -> None:
    with pytest.raises(ToolError, match=INVALID_ID_ERROR):
        mcp_server.create_incident(
            title="Fallo de pagos",
            raw_text="El gateway de pagos devuelve HTTP 502 Bad Gateway en cobros con tarjeta.",
            incident_id="INC-1001",
            created_at="2026-11-05T08:15:00",
        )


def test_create_incident_accepts_explicit_valid_hex8_id() -> None:
    result = mcp_server.create_incident(
        title="Fallo de pagos",
        raw_text="El gateway de pagos devuelve HTTP 502 Bad Gateway en cobros con tarjeta.",
        incident_id="INC-00001001",
        created_at="2026-11-05T08:15:00",
    )

    assert result["incident"]["incident_id"] == "INC-00001001"
    assert result["incident"]["created_at"] == "2026-11-05T08:15:00"
    assert result["duplicate_incident_ids"] == []


def test_create_incident_accepts_historical_valid_created_at() -> None:
    result = mcp_server.create_incident(
        title="Incidente histórico",
        raw_text="El dashboard de reportes tarda 4.5 segundos con más de 10,000 órdenes.",
        incident_id="INC-00001003",
        created_at="2026-11-05T10:05:00",
    )

    assert result["incident"]["incident_id"] == "INC-00001003"
    assert result["incident"]["created_at"] == "2026-11-05T10:05:00"


@pytest.mark.parametrize(
    "invalid_created_at",
    ["2026-11-05T08:15:00Z", "2026-11-05T08:15:00+00:00", "05-11-2026 08:15", "not-a-date"],
)
def test_create_incident_rejects_invalid_created_at(invalid_created_at: str) -> None:
    with pytest.raises(ToolError, match=INVALID_CREATED_AT_ERROR):
        mcp_server.create_incident(
            title="Fallo de pagos",
            raw_text="El gateway de pagos devuelve HTTP 502 Bad Gateway en cobros con tarjeta.",
            incident_id="INC-00003007",
            created_at=invalid_created_at,
        )


def _tool_payload(result: object) -> dict:
    structured = getattr(result, "structured_content", None)
    if isinstance(structured, dict):
        return structured
    content = getattr(result, "content", None) or []
    for block in content:
        text = getattr(block, "text", None)
        if isinstance(text, str) and text.strip():
            return json.loads(text)
    return {}


def test_create_incident_mcp_protocol_reports_validation_message() -> None:
    async def scenario() -> None:
        async with Client(InMemoryTransport(mcp_server.mcp)) as client:
            result = await client.call_tool(
                "create_incident",
                {
                    "title": "Fallo de pagos",
                    "raw_text": "El gateway de pagos devuelve HTTP 502 Bad Gateway en cobros con tarjeta.",
                    "incident_id": "INC-1001",
                    "created_at": "2026-11-05T08:15:00",
                },
            )
            assert result.is_error is True
            text = "\n".join(block.text for block in result.content if hasattr(block, "text"))
            assert INVALID_ID_ERROR in text
            assert "Traceback" not in text

    anyio.run(scenario)


def test_create_incident_mcp_protocol_reports_invalid_created_at_message() -> None:
    async def scenario() -> None:
        async with Client(InMemoryTransport(mcp_server.mcp)) as client:
            result = await client.call_tool(
                "create_incident",
                {
                    "title": "Fallo de pagos",
                    "raw_text": "El gateway de pagos devuelve HTTP 502 Bad Gateway en cobros con tarjeta.",
                    "incident_id": "INC-00003008",
                    "created_at": "2026-11-05T08:15:00Z",
                },
            )
            assert result.is_error is True
            text = "\n".join(block.text for block in result.content if hasattr(block, "text"))
            assert INVALID_CREATED_AT_ERROR in text
            assert "Traceback" not in text

    anyio.run(scenario)


def test_create_incident_mcp_protocol_accepts_hex8_and_historical_date() -> None:
    async def scenario() -> None:
        async with Client(InMemoryTransport(mcp_server.mcp)) as client:
            result = await client.call_tool(
                "create_incident",
                {
                    "title": "Fallo de pagos",
                    "raw_text": "El gateway de pagos devuelve HTTP 502 Bad Gateway en cobros con tarjeta.",
                    "incident_id": "INC-00001010",
                    "created_at": "2026-11-05T17:25:00",
                },
            )
            assert result.is_error is False
            payload = _tool_payload(result)
            assert payload["incident"]["incident_id"] == "INC-00001010"
            assert payload["incident"]["created_at"] == "2026-11-05T17:25:00"

    anyio.run(scenario)
