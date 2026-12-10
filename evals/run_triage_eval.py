"""Compara reglas y LangGraph en MLflow sobre la base aislada."""

import argparse
import json
import os
from dataclasses import asdict
from pathlib import Path

import mlflow
from langchain_google_genai import ChatGoogleGenerativeAI

from evals.run_dedup_eval import judge_pass_rate, tracking_uri
from evals.scorers.triage_scorers import (
    DEFAULT_JUDGE_MODEL,
    JUDGE_NAME,
    build_triage_rationale_judge,
    domain_contract_and_strategy,
    severity_exact_match,
    team_exact_match,
)
from evals.seed_corpus import prepare_eval_environment
from src.adapters.outbound.langgraph_triage_agent import (
    LangGraphTriageAgent,
    RuleBasedTriageClassifier,
)

EXPERIMENT = "incidentops-triage-evals"
DATASET = Path(__file__).parent / "datasets" / "triage_golden.json"


def load_triage_dataset(path=DATASET):
    rows = json.loads(Path(path).read_text(encoding="utf8"))
    return [{"inputs": row["inputs"], "expectations": row["expectations"]} for row in rows]


def make_predict_fn(classifier, repository=None, *, baseline=False):
    def predict_fn(incident_id, raw_text):
        result = asdict(classifier.classify(incident_id, raw_text))
        if baseline:
            result["strategy"] = "heuristic_baseline"
        evidence = []
        if repository is not None:
            for related_id in result["similar_incident_ids"]:
                related = repository.get_incident(related_id)
                if related is not None:
                    evidence.append({
                        "incident_id": related_id, "title": related.title,
                        "snippet": related.raw_text[:500],
                    })
        result["retrieved_evidence"] = evidence
        return result

    return predict_fn


def run_evaluation(data, repository, store, model, *, judge_model=None, skip_judge=False):
    mlflow.set_tracking_uri(tracking_uri())
    mlflow.set_experiment(EXPERIMENT)
    baseline = RuleBasedTriageClassifier()
    agent = LangGraphTriageAgent(store, model, baseline)
    scorers = [severity_exact_match, team_exact_match, domain_contract_and_strategy]
    if not skip_judge:
        scorers.append(build_triage_rationale_judge(judge_model))
    results = {}
    for name, predict in (
        ("triage_rules_baseline", make_predict_fn(baseline, baseline=True)),
        ("triage_langgraph_agent", make_predict_fn(agent, repository)),
    ):
        with mlflow.start_run(run_name=name):
            mlflow.log_params({"case_count": len(data), "judge_model": judge_model if not skip_judge else "off"})
            evaluation = mlflow.genai.evaluate(
                data=data, predict_fn=mlflow.trace(predict, name="predict_fn"), scorers=scorers,
            )
            metrics = dict(evaluation.metrics)
            if not skip_judge:
                column = f"{JUDGE_NAME}/value"
                frame = evaluation.result_df
                values = frame[column] if frame is not None and column in frame else ()
                mean = judge_pass_rate(values, len(data))
                if mean is not None:
                    metric = f"{JUDGE_NAME}/mean"
                    mlflow.log_metric(metric, mean)
                    metrics[metric] = mean
            results[name] = metrics
            print(f"{name}: {metrics}", flush=True)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-judge", action="store_true")
    options = parser.parse_args()
    repository, store, _ = prepare_eval_environment()
    model = ChatGoogleGenerativeAI(
        model=os.environ.get("GEMINI_MODEL") or "gemini-3.5-flash-lite", timeout=30, max_retries=1,
    )
    run_evaluation(
        load_triage_dataset(), repository, store, model,
        judge_model=os.environ.get("GEMINI_JUDGE_MODEL") or DEFAULT_JUDGE_MODEL,
        skip_judge=options.skip_judge,
    )


if __name__ == "__main__":
    main()
