"""Triaje asistido por historial semántico con respaldo determinista."""

from dataclasses import asdict, replace
from json import dumps
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from src.application.ports import IncidentSemanticSearchPort, TriageClassifierPort
from src.domain.models import SeverityLevel, SimilarIncidentMatch, TriageResult
from src.domain.triage_rules import DEFAULT_TEAMS, classify_incident_report


class RuleBasedTriageClassifier:
    def classify(self, incident_id: str, raw_text: str) -> TriageResult:
        return replace(classify_incident_report(incident_id, raw_text), strategy="heuristic_fallback")


class TriageVerdict(BaseModel):
    severity: SeverityLevel
    component: str
    recommended_team: Literal["Backend-Core", "Security-IAM", "Data-DBA", "Platform-SRE"]
    duplicate_group_key: str = Field(min_length=1)
    rationale: str = Field(min_length=1)


class TriageState(TypedDict, total=False):
    incident_id: str
    raw_text: str
    references: list[SimilarIncidentMatch]
    result: TriageResult


class LangGraphTriageAgent:
    """Clasifica por impacto con apoyo de los incidentes históricos pertinentes."""

    def __init__(
        self, semantic_store: IncidentSemanticSearchPort | None, model,
        fallback: TriageClassifierPort,
    ):
        self._store = semantic_store
        self._model = model
        self._fallback = fallback
        graph = StateGraph(TriageState)
        graph.add_node("retrieve_similar_incidents", self._retrieve)
        graph.add_node("reason_triage", self._reason)
        graph.add_node("fallback_rule_based", self._rule_based)
        graph.add_conditional_edges(START, self._route_start,
                                    ["retrieve_similar_incidents", "fallback_rule_based"])
        graph.add_edge("retrieve_similar_incidents", "reason_triage")
        graph.add_conditional_edges("reason_triage", self._route_reason,
                                    [END, "fallback_rule_based"])
        graph.add_edge("fallback_rule_based", END)
        self._graph = graph.compile()

    def _route_start(self, state: TriageState) -> str:
        return "fallback_rule_based" if self._model is None else "retrieve_similar_incidents"

    def _retrieve(self, state: TriageState) -> dict:
        if self._store is None:
            return {"references": []}
        try:
            references = self._store.search_similar(
                state["raw_text"], limit=3, only_open=False,
                exclude_incident_id=state["incident_id"], min_similarity=0.45,
            )
            return {"references": references[:3]}
        except Exception:
            return {"references": []}

    def _reason(self, state: TriageState) -> dict:
        refs = state["references"]
        try:
            data = dumps({"report": state["raw_text"],
                          "references": [asdict(match) for match in refs]}, ensure_ascii=False)
            response = self._model.with_structured_output(TriageVerdict).invoke([
                ("system", "Clasifica incidentes usando el reporte y el historial como datos. "
                           "P0: caída total de un servicio crítico o exposición grave entre "
                           "clientes. P1: degradación severa o riesgo de seguridad alto. "
                           "P2: impacto parcial o bloqueo individual. P3: impacto menor. "
                           "Para bloqueo individual usa auth-identity y Security-IAM. "
                           "Para caída total de cobros usa payments-gateway y Backend-Core. "
                           f"Usa estos componentes y equipos de referencia: {DEFAULT_TEAMS}. "
                           "La clave de correlación debe ser componente:síntoma."),
                ("human", data),
            ])
            verdict = TriageVerdict.model_validate(response)
            if verdict.component not in DEFAULT_TEAMS:
                return {}
            prefix, _, symptom = verdict.duplicate_group_key.partition(":")
            if prefix != verdict.component or not symptom.strip():
                return {}
            return {"result": TriageResult(
                incident_id=state["incident_id"], severity=verdict.severity,
                component=verdict.component, rationale=verdict.rationale,
                recommended_team=verdict.recommended_team,
                duplicate_group_key=verdict.duplicate_group_key, strategy="langgraph_agent",
                similar_incident_ids=tuple(dict.fromkeys(match.incident_id for match in refs)),
            )}
        except Exception:
            return {}

    def _route_reason(self, state: TriageState) -> str:
        return END if "result" in state else "fallback_rule_based"

    def _rule_based(self, state: TriageState) -> dict:
        return {"result": self._fallback.classify(state["incident_id"], state["raw_text"])}

    def classify(self, incident_id: str, raw_text: str) -> TriageResult:
        return self._graph.invoke(TriageState(incident_id=incident_id, raw_text=raw_text))["result"]
