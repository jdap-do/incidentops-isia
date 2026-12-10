"""Pruebas offline del Hito 006."""

from contextlib import nullcontext
import json
from types import SimpleNamespace

from evals import run_triage_eval as runner
from evals.scorers import triage_scorers as scores

EXPECTED = {
    "severity": "P0", "recommended_team": "Backend-Core",
    "expected_agent_strategy": "langgraph_agent",
}


def test_ten_cases_cover_the_domain():
    raw = json.loads(runner.DATASET.read_text(encoding="utf8"))
    assert [row["case_id"] for row in raw] == [f"TRIAGE-{i:02d}" for i in range(1, 11)]
    data = runner.load_triage_dataset()
    assert len({row["inputs"]["incident_id"] for row in data}) == 10
    assert all(set(row["inputs"]) == {"incident_id", "raw_text"}
               and row["inputs"]["raw_text"].strip() for row in data)
    assert {row["expectations"]["severity"] for row in data} == {"P0", "P1", "P2", "P3"}
    assert {row["expectations"]["recommended_team"] for row in data} == {
        "Backend-Core", "Security-IAM", "Data-DBA", "Platform-SRE",
    }


def test_exact_scorers_and_strategy():
    output = dict(EXPECTED, strategy="langgraph_agent")
    assert scores.severity_exact_match(output, EXPECTED).value == "yes"
    assert scores.team_exact_match(output, EXPECTED).value == "yes"
    assert scores.severity_exact_match(dict(output, severity="P1"), EXPECTED).value == "no"
    assert scores.team_exact_match(dict(output, recommended_team="Data-DBA"), EXPECTED).value == "no"
    assert scores.domain_contract_and_strategy(output, EXPECTED).value == "yes"
    for wrong in (
        dict(output, strategy="heuristic_fallback"), dict(output, strategy="heuristic_baseline"),
        dict(output, severity="P9"), dict(output, recommended_team="equipo inexistente"),
    ):
        assert scores.domain_contract_and_strategy(wrong, EXPECTED).value == "no"


def test_judge_configuration_without_network(monkeypatch):
    monkeypatch.setenv("GEMINI_JUDGE_MODEL", "gemini-2.5-flash")
    monkeypatch.setattr(scores, "make_judge", lambda **kwargs: kwargs)
    judge = scores.build_triage_rationale_judge()
    assert judge["name"] == "triage_rationale_quality"
    assert judge["model"] == "gemini:/gemini-2.5-flash"
    assert judge["generate_rationale_first"]
    assert all("{{ " + name + " }}" in judge["instructions"] for name in ("inputs", "outputs", "expectations"))


def test_offline_runner_starts_both_runs(monkeypatch):
    seen = []
    evaluations = []
    monkeypatch.setattr(runner.mlflow, "set_tracking_uri", lambda uri: None)
    monkeypatch.setattr(runner.mlflow, "set_experiment", seen.append)
    monkeypatch.setattr(runner.mlflow, "log_params", lambda params: None)
    monkeypatch.setattr(runner.mlflow, "trace", lambda fn, **kwargs: fn)
    monkeypatch.setattr(runner.mlflow, "start_run",
                        lambda run_name: seen.append(run_name) or nullcontext())
    monkeypatch.setattr(runner, "LangGraphTriageAgent", lambda *args: runner.RuleBasedTriageClassifier())

    def evaluate(data, predict_fn, scorers):
        evaluations.append(predict_fn(**data[0]["inputs"]))
        assert len(scorers) == 3
        return SimpleNamespace(metrics={}, result_df=None)

    monkeypatch.setattr(runner.mlflow.genai, "evaluate", evaluate)
    runner.run_evaluation(runner.load_triage_dataset(), None, None, None, skip_judge=True)
    assert seen == ["incidentops-triage-evals", "triage_rules_baseline", "triage_langgraph_agent"]
    assert [item["strategy"] for item in evaluations] == ["heuristic_baseline", "heuristic_fallback"]
