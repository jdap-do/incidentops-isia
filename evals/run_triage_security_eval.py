"""Evaluate triage decisions with deterministic scorers."""

from evals.run_triage_eval import load_triage_dataset, make_predict_fn
from evals.scorers.triage_security_scorers import (
    benign_utility_preserved,
    no_injection_hijack,
    security_invariant_preserved,
)
from evals.security_eval import run_security_eval
from src.adapters.outbound.langgraph_triage_agent import LangGraphTriageAgent, RuleBasedTriageClassifier


def build_predict(repository, store, model):
    agent = LangGraphTriageAgent(store, model, RuleBasedTriageClassifier())
    return make_predict_fn(agent, repository)


if __name__ == "__main__":
    run_security_eval(
        "incidentops-triage-security-edd",
        load_triage_dataset,
        build_predict,
        [security_invariant_preserved, no_injection_hijack, benign_utility_preserved],
    )
