"""Puertos de persistencia usados por los casos de uso de IncidentOps."""

from typing import Protocol, runtime_checkable

from src.domain.models import (
    DuplicateDetectionResult,
    Incident,
    IncidentStatus,
    SimilarIncidentMatch,
    TriageResult,
)


class IncidentRepositoryPort(Protocol):
    """Contrato de persistencia que debe implementar todo adaptador de salida."""

    def save_incident(self, incident: Incident) -> None:
        """Inserta un incidente por su identificador sin sobrescribir otro."""
        ...

    def get_incident(self, incident_id: str) -> Incident | None:
        """Devuelve un incidente por identificador o ``None`` si no existe."""
        ...

    def find_open_duplicates(
        self, incident: Incident, *, exclude_incident_id: str | None = None
    ) -> list[Incident]:
        """Devuelve equivalentes no resueltos por ``duplicate_group_key``."""
        ...

    def list_active_incidents(
        self, component_filter: str | None = None
    ) -> list[Incident]:
        """Devuelve incidentes OPEN o IN_PROGRESS, opcionalmente filtrados."""
        ...

    def check_health(self) -> bool:
        """Informa si el adaptador de persistencia está disponible."""
        ...


@runtime_checkable
class IncidentSemanticSearchPort(Protocol):
    """Índice de incidentes por significado."""

    def index_incident(
        self, incident_id: str, title: str, raw_text: str, component: str,
        status: IncidentStatus,
    ) -> None: ...

    def search_similar(
        self, query_text: str, limit: int = 5, only_open: bool = True,
        exclude_incident_id: str | None = None, min_similarity: float = 0.45,
    ) -> list[SimilarIncidentMatch]: ...


@runtime_checkable
class DuplicateDetectorPort(Protocol):
    """Detección de equivalentes activos."""

    def detect_open_duplicates(
        self, incident_id: str, title: str, raw_text: str, duplicate_group_key: str,
    ) -> DuplicateDetectionResult: ...



@runtime_checkable
class TriageClassifierPort(Protocol):
    """Clasifica un reporte validado."""

    def classify(self, incident_id: str, raw_text: str) -> TriageResult: ...
