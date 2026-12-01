"""Raíz de composición compatible con adaptadores existentes."""

from src.adapters.outbound.factory import (
    create_incident_service,
    create_repository,
)
from src.application.ports import IncidentRepositoryPort
from src.application.services import IncidentService


def resolve_incident_repository(
    database_url: str | None,
) -> IncidentRepositoryPort | None:
    """Resuelve el adaptador de salida seleccionado por ``DATABASE_URL``."""
    return create_repository(database_url)


def build_incident_service(
    repository: IncidentRepositoryPort | None = None,
) -> IncidentService:
    """Construye el servicio con el repositorio configurado por entorno."""
    return create_incident_service(repository)
