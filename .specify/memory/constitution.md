<!--
## Sync Impact Report
- Version change: 2.1.0 -> 2.2.0
- Added Principle VII for adapter boundaries and quality gates.
- Related: ADR-007 and specs/007-security-hardening-gates.
-->
# IncidentOps Constitution

## Core Principles

### I. Dominio determinista

`src/domain/` MUST remain pure and deterministic, including
`classify_incident_report` as the fallback. Classification MUST use report content.
Any AI classifier MUST reside in `src/adapters/outbound/`, implement
`TriageClassifierPort` and preserve a deterministic fallback verified with
offline test doubles. Domain and application MUST remain free of LLM, LangGraph
and MCP SDK imports.

SLA rules MUST be deterministic and follow the accepted ADRs: P0/P1 accumulate
continuous time; P2/P3 accumulate only Monday–Friday 08:00–18:00; `resolved_at`
takes precedence over `reference_time`; breach requires `elapsed > allowed`, so
reaching the exact limit is not a breach. Escalation activates at 75 % of the
allowed time and remains active after the deadline while the incident is open,
so breach and escalation MAY be true at the same time.

Rationale: centralizing these rules prevents REST, CLI and any future adapter from
silently disagreeing about the same incident.

### II. Un solo caso de uso para REST, CLI y MCP

REST, CLI and MCP MUST be inbound adapters that delegate to `IncidentService`; they
MUST NOT contain business rules or duplicate use-case sequences. For identical
input, both adapters MUST return the same decision and the same serialized result.
Operations that evaluate SLA MUST receive the reference instant as an explicit
parameter. All adapters MUST use the service without copying domain logic.

Rationale: ADR-003 selects hexagonal architecture precisely so that interfaces
share decisions instead of reimplementing them.

### III. Persistencia detrás de un puerto

`IncidentService` and `IncidentRepositoryPort`, defined with `typing.Protocol`,
MUST reside in `src/application/`. The service MUST depend only on that port for
persistence and MUST access optional AI classification through its port. The domain MUST NOT import
from `src/application/` or `src/adapters/`. Application code MUST NOT import
concrete database or framework modules.

Rationale: the port keeps use cases stable when the storage engine changes and
prevents technology choices from leaking into the core.

### IV. Persistencia SQLite/PostgreSQL sin ORM

SQLite MUST remain the adapter for local development and automated tests.
PostgreSQL MUST be the dedicated relational engine for container execution.
Both engines MUST implement `IncidentRepositoryPort` with equivalent behavior and
parameterized SQL; no ORM MAY be introduced. `psycopg[binary]` MUST be the
PostgreSQL driver.

The composition root MUST select the outbound adapter from `DATABASE_URL`: absent,
empty or `sqlite:` URLs select SQLite; `postgresql:` URLs select PostgreSQL; any
unsupported scheme MUST be rejected. Only outbound adapters MAY import `sqlite3`,
`psycopg` or contain SQL schema and query details. Domain and application code MUST
NOT change when the selected engine changes.

Rationale: ADR-004 accepts dual persistence without weakening the hexagonal
boundaries of ADR-003. SQLite keeps local verification deterministic, while a
dedicated PostgreSQL engine supports reproducible container execution.

### V. Criterios BDD y fronteras verificadas

Acceptance criteria MUST be written in BDD form (Given / When / Then) and MUST be
verified with `pytest`. Every use case exposed through more than one adapter MUST
have a test that proves REST, CLI and MCP produce equivalent results where exposed. Ruff MUST verify
layer boundaries with import rules that forbid domain→application/adapters and
application→adapters imports, and MUST pass before a change is merged.

Rationale: executable BDD criteria make the deterministic rules observable, while
Ruff turns the architectural constraints from prose into a repeatable check.

### VI. Evals y tracing fuera del núcleo

`evals/` MUST reside strictly outside the hexagonal core (`src/domain/`, `src/application/` and `src/adapters/inbound/`). Ruff rule `TID251` MUST forbid `mlflow` imports in domain, application and inbound entrypoints. Evaluation MUST run in a dedicated profile/environment without touching the operational database (`db`). Use the dedicated Compose profile `eval` and the isolated database `db-eval`.

Agent evaluations MUST combine deterministic scorers for structured contracts with an LLM judge configured through `GEMINI_JUDGE_MODEL`. Evaluation tests MUST run offline with test doubles. A human reviewer MUST periodically audit the judge's qualitative verdicts.

Rationale: ADR-006 establishes that agent evaluation and tracking require robust tooling (MLflow) without polluting transactional domain logic, core ports, or operational storage.

## Arquitectura y tecnología

The technology baseline is Python 3.10+ managed with `uv`. REST uses FastAPI and
Pydantic v2, CLI uses Typer, and outbound adapters use either the standard library
`sqlite3` or PostgreSQL through `psycopg[binary]`. `pytest` and Ruff are required
development tools. Both persistence adapters MUST store timestamps as local naive
ISO 8601 strings in `TEXT` columns to keep observable behavior identical.

The mandatory layout is `src/domain/` for rules, `src/application/` for the
service and repository port, and `src/adapters/inbound/` and `src/adapters/outbound/`
for inbound and outbound adapters. Dependencies MUST point toward the domain, the
service or the port; concrete frameworks and database modules MUST stay in adapters.

`docs/constitution.md` remains a preserved reference document. ADR-003 governs the
hexagonal boundaries, ADR-002 governs the SLA calculation, ADR-004 governs the
accepted dual persistence model, and ADR-006 governs the evaluation platform and tracing model; changes to any of them MUST be decided in an ADR
before this constitution is amended.

## Flujo de trabajo y compuertas de calidad

Each specification MUST declare BDD acceptance criteria before implementation and
link them to `pytest` tests. A change is complete only when `uv run pytest` and
`uv run ruff check .` pass from the repository root and the results are reported
after execution. REST/CLI changes MUST include equivalence coverage.

Reviews MUST check that no business rule was added to an adapter, that no layer
import violates the Ruff boundaries, and that persistence changes still satisfy
`IncidentRepositoryPort`. New dependencies, engine changes or boundary exceptions
MUST be justified in an ADR and reflected here.

### VII. Seguridad en las fronteras

Adapters MUST delimit and treat external report and retrieval content as untrusted.
MCP MUST identify external content and support a least-privilege read-only mode.
Guardrails, protocol controls and opt-in tracing MUST remain outside the domain.
CI MUST verify Ruff architecture rules, the security ruleset and at least 80%
coverage of domain and application. Security evaluations MUST record actual
observations and distinguish blocked runs from failed contracts.

## Governance

This constitution is the operative governance document for Spec Kit and supersedes
conflicting local practices. `docs/constitution.md` is kept as a reference; when
both differ, this file together with the accepted ADRs prevails.

Amendments MUST be proposed with a rationale, reviewed, approved and recorded with
a Sync Impact Report at the top of this file. Changes to domain rules, architecture
or the persistence engine MUST first be accepted as an ADR. The report is temporary
review material and MUST be removed before the amended file is committed.

Versioning follows semantic versioning: MAJOR for removing or redefining a
principle, MINOR for adding a principle or materially expanding guidance, and PATCH
for clarifications or non-semantic refinements. Every change MUST update the version
and `Last Amended` date.

Compliance review happens in every pull request: reviewers MUST verify the
principles, require passing `pytest` and Ruff checks, and reject unjustified
complexity or layer violations. Use `AGENTS.md` for runtime development guidance.

**Version**: 2.2.0 | **Ratified**: 2026-11-24 | **Last Amended**: 2026-12-12
