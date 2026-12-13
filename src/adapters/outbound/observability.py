"""Optional MLflow tracing for outbound adapters."""

import logging
import os
from threading import Lock

logger = logging.getLogger(__name__)
_lock = Lock()
_autolog_configured = False


def is_mlflow_tracing_enabled() -> bool:
    return os.getenv("MLFLOW_TRACING_ENABLED", "").strip().lower() in {"1", "true", "yes", "on"}


def configure_mlflow_tracing(tracking_uri=None, experiment_name=None) -> None:
    """Configure the destination and enable LangChain tracing once per process."""
    if not is_mlflow_tracing_enabled():
        return

    import mlflow

    global _autolog_configured
    with _lock:
        uri = tracking_uri or os.getenv("MLFLOW_TRACKING_URI")
        if uri:
            mlflow.set_tracking_uri(uri)
        if experiment_name:
            mlflow.set_experiment(experiment_name)
        if not _autolog_configured:
            mlflow.langchain.autolog(log_traces=True, silent=True)
            _autolog_configured = True


def record_trace_attributes(attributes: dict) -> None:
    if not is_mlflow_tracing_enabled():
        return

    import mlflow

    try:
        span = mlflow.get_current_active_span()
        if span is not None:
            span.set_attributes(attributes)
    except Exception:
        logger.debug("No fue posible registrar los atributos de la traza", exc_info=True)
