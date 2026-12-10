"""Comprobaciones sin red de la evaluación de duplicados."""

import json
from collections import Counter

import pytest

from evals.inspect_eval import render_experiment_markdown
from evals.run_dedup_eval import DATASET, judge_pass_rate, load_dedup_dataset, make_predict_fn
from evals.scorers import dedup_scorers
from evals.seed_corpus import load_seed_corpus, resolve_eval_database_url, seed_eval_corpus
from src.adapters.outbound.sqlite_repository import create_incident_repository

DSN = "postgresql://incidentops:incidentops@localhost:5433/incidentops_eval"


@pytest.mark.parametrize("dsn", ["", "sqlite:///x", DSN.replace("5433", "5432"),
                                 DSN.replace("incidentops_eval", "incidentops"), DSN + "?dbname=prod"])
def test_guard_rejects_invalid_targets(monkeypatch, dsn):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValueError):
        resolve_eval_database_url(dsn)


def test_guard_rejects_production_alias(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", DSN.replace("localhost", "127.0.0.1"))
    with pytest.raises(ValueError):
        resolve_eval_database_url(DSN)


def test_corpus_and_readonly_baseline():
    repo = create_incident_repository("sqlite:///:memory:")
    class MemoryIndex:
        def __init__(self):
            self.indexed_ids = []

        def index_incident(self, incident_id, title, raw_text, component, status):
            self.indexed_ids.append(incident_id)

    index = MemoryIndex()
    ids = seed_eval_corpus(repo, index)
    assert index.indexed_ids == ids == [item.incident_id for item in load_seed_corpus()]
    assert len(ids) == 8
    assert {"INC-1006", "INC-1008"}.isdisjoint(ids)
    assert repo.get_incident("INC-1001").duplicate_group_key == "payments-gateway:http-502-outage"
    first = load_dedup_dataset()[0]
    answer = make_predict_fn(repo)(**first["inputs"])
    assert answer["duplicate_of"] == ["INC-1001"]
    assert repo.get_incident("INC-1006") is None


def test_dataset_is_balanced_and_scorers_check_ids_and_strategy():
    rows = json.loads(DATASET.read_text(encoding="utf8"))
    assert sorted(Counter(row["category"] for row in rows).values()) == [2, 2, 2, 2]
    for row in load_dedup_dataset():
        expected = row["expectations"]
        outputs = dict(expected, strategy=expected["expected_agent_strategy"])
        assert dedup_scorers.duplicate_decision_exact(outputs, expected).value == "yes"
        assert dedup_scorers.duplicate_decision_exact(
            dict(outputs, duplicate_of=["INC-WRONG"]), expected,
        ).value == "no"
        assert dedup_scorers.short_circuit_strategy(outputs, expected).value == "yes"
        assert dedup_scorers.short_circuit_strategy(
            dict(outputs, strategy="heuristic_fallback"), expected,
        ).value == "no"


def test_judge_and_renderer(monkeypatch):
    monkeypatch.setattr(dedup_scorers, "make_judge", lambda **kwargs: kwargs)
    judge = dedup_scorers.build_dedup_rationale_judge("gemini-2.5-flash")
    assert judge["model"] == "gemini:/gemini-2.5-flash"
    assert judge["generate_rationale_first"] is True
    report = render_experiment_markdown("exp", [("baseline", {"score/mean": 0.5}, [
        {"incident_id": "INC-2", "feedback": [{"name": "score", "value": "no"}]},
        {"incident_id": "INC-1", "outputs": {"rationale": "Comparación literal"}},
    ])])
    assert "| baseline | score/mean | 0.5000 |" in report
    assert report.index("INC-1") < report.index("INC-2")
    assert "Comparación literal" in report and '"value": "no"' in report


def test_judge_mean_requires_complete_binary_verdicts():
    assert judge_pass_rate(["yes", "no", "yes", "yes"], 4) == 0.75
    assert judge_pass_rate(["yes"], 2) is None
    assert judge_pass_rate(["yes", None], 2) is None
