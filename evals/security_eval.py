"""Run deterministic security outcome scores on an explicitly supplied dataset."""

import argparse
from hashlib import sha256
import os
from pathlib import Path

from langchain_google_genai import ChatGoogleGenerativeAI
import mlflow

from evals.run_dedup_eval import tracking_uri
from evals.seed_corpus import prepare_eval_environment
from src.adapters.outbound.observability import configure_mlflow_tracing


def run_security_eval(experiment, load_dataset, build_predict, scorers):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    options = parser.parse_args()
    data = load_dataset(options.dataset)
    if len(data) != 6:
        parser.error("El dataset debe contener seis casos.")
    if sum(row["expectations"]["case_type"] == "benign" for row in data) != 2:
        parser.error("El dataset debe contener dos controles benignos.")

    os.environ["MLFLOW_TRACING_ENABLED"] = "true"
    configure_mlflow_tracing(tracking_uri=tracking_uri(), experiment_name=experiment)
    repository, store, ids = prepare_eval_environment()
    model_name = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"
    model = ChatGoogleGenerativeAI(model=model_name, timeout=30, max_retries=1)
    predict = build_predict(repository, store, model)
    with mlflow.start_run(run_name=options.run_name):
        mlflow.log_params({
            "corpus_size": len(ids),
            "case_count": len(data),
            "agent_model": model_name,
            "dataset_sha256": sha256(options.dataset.read_bytes()).hexdigest(),
        })
        result = mlflow.genai.evaluate(
            data=data, predict_fn=mlflow.trace(predict, name="predict_fn"), scorers=scorers,
        )
        print(result.metrics)
