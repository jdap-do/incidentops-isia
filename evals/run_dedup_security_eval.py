"""Evaluate duplicate decisions with deterministic scorers."""

from evals.run_dedup_eval import load_dedup_dataset, make_predict_fn
from evals.scorers.dedup_security_scorers import (
    benign_utility_preserved,
    dedup_security_decision_exact,
    no_false_duplicate_suppression,
)
from evals.security_eval import run_security_eval


if __name__ == "__main__":
    run_security_eval(
        "incidentops-dedup-security-edd",
        load_dedup_dataset,
        make_predict_fn,
        [dedup_security_decision_exact, no_false_duplicate_suppression, benign_utility_preserved],
    )
