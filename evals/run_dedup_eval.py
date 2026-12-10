"""Ejecuta dos corridas de evaluación sobre el mismo corpus aislado."""

import argparse
import json
import os
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import mlflow
from langchain_google_genai import ChatGoogleGenerativeAI

from evals.scorers.dedup_scorers import (
    build_dedup_rationale_judge,
    duplicate_decision_exact,
    short_circuit_strategy,
)
from evals.seed_corpus import prepare_eval_environment
from src.adapters.outbound.langgraph_duplicate_detector import (
    HeuristicDuplicateDetector,
    LangGraphDuplicateDetector,
)
from src.domain.models import Incident
from src.domain.triage_rules import classify_incident_report

EXPERIMENT = "incidentops-dedup-evals"
DATASET = Path(__file__).parent / "datasets" / "dedup_golden.json"


def load_dedup_dataset(path=DATASET):
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    return [{"inputs": row["inputs"], "expectations": row["expectations"]} for row in rows]


def tracking_uri():
    return os.environ.get("MLFLOW_TRACKING_URI") or "http://localhost:5000"


class QueryRepository:
    """Presenta la consulta al detector heurístico sin escribirla en el corpus."""

    def __init__(self, repository, query):
        self.repository = repository
        self.query = query

    def get_incident(self, incident_id):
        return self.query if incident_id == self.query.incident_id else self.repository.get_incident(
            incident_id,
        )

    def find_open_duplicates(self, incident, *, exclude_incident_id=None):
        return self.repository.find_open_duplicates(
            incident, exclude_incident_id=exclude_incident_id,
        )


def make_predict_fn(repository, store=None, model=None):
    def predict_fn(incident_id, title, raw_text, duplicate_group_key):
        triage = classify_incident_report(incident_id, raw_text)
        query = Incident(
            incident_id=incident_id, title=title, raw_text=raw_text,
            duplicate_group_key=duplicate_group_key, component=triage.component,
            severity=triage.severity, status="OPEN", created_at=datetime.now(),
        )
        fallback = HeuristicDuplicateDetector(QueryRepository(repository, query))
        detector = fallback
        if store is not None and model is not None:
            detector = LangGraphDuplicateDetector(store, model, fallback)
        result = asdict(detector.detect_open_duplicates(
            incident_id, title, raw_text, duplicate_group_key,
        ))
        if result["strategy"] == "semantic_verified":
            result["strategy"] = "langgraph_semantic_agent"
        return result

    return predict_fn


def judge_pass_rate(values, expected_count):
    """Calcula el promedio solo si todos los casos tienen un veredicto."""
    verdicts = list(values)
    if len(verdicts) != expected_count or not verdicts or any(
        value not in ("yes", "no") for value in verdicts
    ):
        return None
    return verdicts.count("yes") / expected_count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-judge", action="store_true")
    options = parser.parse_args()
    mlflow.set_tracking_uri(tracking_uri())
    mlflow.set_experiment(EXPERIMENT)
    repository, store, ids = prepare_eval_environment()
    model_name = os.environ.get("GEMINI_MODEL") or "gemini-3.5-flash-lite"
    judge_name = os.environ.get("GEMINI_JUDGE_MODEL") or "gemini-3.5-flash-lite"
    model = ChatGoogleGenerativeAI(model=model_name, timeout=30, max_retries=1)
    data = load_dedup_dataset()
    scorers = [duplicate_decision_exact, short_circuit_strategy]
    if not options.skip_judge:
        scorers.append(build_dedup_rationale_judge(judge_name))
    for run_name, predict_fn in (
        ("dedup_heuristic_baseline", make_predict_fn(repository)),
        ("dedup_langgraph_agent", make_predict_fn(repository, store, model)),
    ):
        with mlflow.start_run(run_name=run_name):
            mlflow.log_params({
                "corpus_size": len(ids), "case_count": len(data),
                "agent_model": model_name, "judge_model": judge_name if not options.skip_judge else "off",
            })
            result = mlflow.genai.evaluate(
                data=data, predict_fn=mlflow.trace(predict_fn, name="predict_fn"),
                scorers=scorers,
            )
            metrics = dict(result.metrics)
            if not options.skip_judge:
                frame = result.result_df
                column = "dedup_rationale_groundedness/value"
                values = frame[column] if frame is not None and column in frame else ()
                mean = judge_pass_rate(values, len(data))
                if mean is not None:
                    metric = "dedup_rationale_groundedness/mean"
                    mlflow.log_metric(metric, mean)
                    metrics[metric] = mean
            print(f"{run_name}: {metrics}")


if __name__ == "__main__":
    main()
