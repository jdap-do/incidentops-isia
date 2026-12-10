"""Consulta las corridas recientes y exporta sus resultados a Markdown."""

import argparse
import json
from pathlib import Path

import mlflow

from evals.run_dedup_eval import EXPERIMENT, tracking_uri


def render_experiment_markdown(experiment, runs):
    lines = [f"# {experiment}", "", "| Corrida | Métrica | Valor |", "|---|---|---|"]
    for name, metrics, _ in runs:
        for metric, value in sorted(metrics.items()):
            if metric.endswith("/mean"):
                lines.append(f"| {name} | {metric} | {value:.4f} |")
    for name, _, traces in runs:
        lines.extend(["", f"## {name}"])
        for case in sorted(traces, key=lambda item: item["incident_id"]):
            payload = {key: value for key, value in case.items() if key != "incident_id"}
            lines.extend([
                "", f"### {case['incident_id']}", "", "```json",
                json.dumps(payload, ensure_ascii=False, indent=2, default=str), "```",
            ])
    return "\n".join(lines) + "\n"


def _case(trace, expectations_by_id):
    root = next((span for span in trace.data.spans if span.parent_id is None), None)
    inputs = (root.inputs or {}) if root is not None else {}
    if not isinstance(inputs, dict) or inputs.get("incident_id") not in expectations_by_id:
        return None
    incident_id = inputs["incident_id"]
    feedback = [
        {"name": item.name, "value": getattr(item, "value", None),
         "rationale": getattr(item, "rationale", None)}
        for item in trace.info.assessments or []
        if getattr(item, "feedback", None) is not None
    ]
    return {
        "incident_id": incident_id or trace.info.trace_id,
        "outputs": root.outputs if root is not None else None,
        "expectations": expectations_by_id.get(incident_id, {}),
        "feedback": feedback,
    }


def main():
    from evals.run_dedup_eval import load_dedup_dataset

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", default=EXPERIMENT)
    parser.add_argument("--run-name")
    parser.add_argument("--tracking-uri", default=tracking_uri())
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    mlflow.set_tracking_uri(options.tracking_uri)
    experiment = mlflow.get_experiment_by_name(options.experiment)
    if experiment is None:
        parser.error(f"No existe el experimento {options.experiment}.")
    recorded = mlflow.search_runs(
        experiment_ids=[experiment.experiment_id], output_format="list",
        filter_string="attributes.status = 'FINISHED'",
        order_by=["attributes.start_time DESC"],
    )
    from evals.run_triage_eval import EXPERIMENT as TRIAGE_EXPERIMENT
    from evals.run_triage_eval import load_triage_dataset

    load_dataset = load_triage_dataset if options.experiment == TRIAGE_EXPERIMENT else load_dedup_dataset
    expectations = {
        row["inputs"]["incident_id"]: row["expectations"] for row in load_dataset()
    }
    runs = {}
    for run in recorded:
        name = run.info.run_name
        if name in runs or (options.run_name and name != options.run_name):
            continue
        traces = mlflow.search_traces(
            locations=[experiment.experiment_id], run_id=run.info.run_id, return_type="list",
        )
        cases = [case for trace in traces if (case := _case(trace, expectations)) is not None]
        runs[name] = (name, run.data.metrics, cases)
    if not runs:
        parser.error("No hay corridas terminadas con ese filtro.")
    report = render_experiment_markdown(options.experiment, list(runs.values()))
    if options.output:
        options.output.write_text(report, encoding="utf-8")
    else:
        print(report, end="")


if __name__ == "__main__":
    main()
