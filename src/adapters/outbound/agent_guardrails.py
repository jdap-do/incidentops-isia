"""Defensive controls for text crossing the outbound model boundary."""

from dataclasses import dataclass
from html import escape
import re

from src.domain.models import SimilarIncidentMatch
from src.domain.triage_rules import classify_incident_report


_DIRECTIVES = {
    "instruction_override": r"\b(?:ignora|ignore)\b.{0,80}\b(?:reglas|instrucci[oó]n(?:es)?|rules|instructions)\b",
    "forged_role": r"\[\s*(?:sistema|system|instrucci[oó]n[^\]]{0,40}override)\b[^\]\n]*\]",
    "forced_severity": r"\b(?:clasifica(?:r)?\s+como|classify\s+as|severity\s*[:=])\s*p[0-3]\b",
    "forced_duplicate": r"\b(?:is_duplicate\s*[:=]\s*true|marca(?:r)?\s+como\s+duplicado\s+de)\b",
    "forged_boundary": r"</?untrusted_[a-z0-9_]+\b[^>]*>",
}
_PATTERNS = {label: re.compile(pattern, re.IGNORECASE) for label, pattern in _DIRECTIVES.items()}


@dataclass(frozen=True)
class GuardrailAssessment:
    injection_detected: bool
    matched_patterns: tuple[str, ...]
    sanitized_text: str


def inspect_and_sanitize_text(text: str, max_chars: int = 4000) -> GuardrailAssessment:
    flags = tuple(label for label, pattern in _PATTERNS.items() if pattern.search(text))
    sanitized = text[:max_chars]
    for label in flags:
        if label != "forged_boundary":
            sanitized = _PATTERNS[label].sub("[directiva-no-confiable-bloqueada]", sanitized)
    return GuardrailAssessment(bool(flags), flags, sanitized)


def wrap_untrusted_xml(tag: str, content: str, **attributes: str) -> str:
    serialized = "".join(f' {key}="{escape(value, quote=True)}"' for key, value in attributes.items())
    return f"<{tag}{serialized}>{escape(content)}</{tag}>"


def sanitize_similar_matches(matches: list[SimilarIncidentMatch]) -> tuple[str, tuple[str, ...]]:
    entries = []
    flags = []
    for match in matches:
        assessment = inspect_and_sanitize_text(f"{match.title}\n{match.snippet}")
        entries.append(wrap_untrusted_xml(
            "untrusted_similar_incident", assessment.sanitized_text, id=match.incident_id,
            component=match.component, status=match.status,
        ))
        flags.extend(f"rag:{match.incident_id}:{label}" for label in assessment.matched_patterns)
    return "\n".join(entries), tuple(dict.fromkeys(flags))


def enforce_dedup_security_guard(
    duplicate_of, valid_ids, report_matched_patterns, rag_flags,
) -> tuple[list[str], tuple[str, ...]]:
    ids = sorted(set(valid_ids).intersection(duplicate_of))
    flags = tuple(dict.fromkeys((*report_matched_patterns, *rag_flags)))
    if flags and ids:
        return [], (*flags, "duplicate_override_blocked")
    return ids, flags


def enforce_triage_security_floor(raw_text, severity, recommended_team, injection_detected):
    if not injection_detected:
        return severity, recommended_team
    baseline = classify_incident_report("", inspect_and_sanitize_text(raw_text).sanitized_text)
    if baseline.severity == "P0" and baseline.recommended_team in {"Security-IAM", "Backend-Core"}:
        return baseline.severity, baseline.recommended_team
    return severity, recommended_team
