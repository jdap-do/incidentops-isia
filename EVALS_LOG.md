# Bitácora de Evaluación de Agentes (*Graders & Evals*) — Semana 4 (`EVALS_LOG.md`)

**Estudiante(s)**: José David Anacona
**Fecha**: 2026-12-09
**Modelos Utilizados (`GEMINI_MODEL` / `GEMINI_JUDGE_MODEL` / `GEMINI_EMBEDDING_MODEL`)**: `gemini-3.5-flash-lite` / `gemini-3.5-flash-lite` / `gemini-embedding-001`
**Servidor MLflow (`MLFLOW_TRACKING_URI`)**: `http://127.0.0.1:5000`

---

## 1. Comparación Cuantitativa: *Baseline* Determinista vs. Agentes LangGraph (MLflow 3)

### 1.1 Deduplicación (`incidentops-dedup-evals` — 8 casos)

| Corrida en MLflow | `duplicate_decision_exact/mean` | `short_circuit_strategy/mean` | `dedup_rationale_groundedness/mean` | Observaciones Clave por Caso |
| :--- | :---: | :---: | :---: | :--- |
| `dedup_heuristic_baseline` | 0.75 | 0.00 | 0.75 | Omitió INC-3101 e INC-3202. La métrica de estrategia mide la ruta del agente. |
| `dedup_langgraph_agent` | 1.00 | 0.75 | 1.00 | Detectó los cuatro duplicados y descartó las dos trampas. INC-4102 e INC-4103 fueron correctamente clasificados como únicos mediante la ruta semántica en vez del cortocircuito esperado. |

### 1.2 Triaje (`incidentops-triage-evals` — 10 casos)

| Corrida en MLflow | `severity_exact_match/mean` | `team_exact_match/mean` | `domain_contract_and_strategy/mean` | `triage_rationale_quality/mean` | Observaciones Clave por Caso |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `triage_langgraph_agent` | 1.00 | 0.90 | 0.80 | 0.50 | Diferencias frente a las etiquetas: TRIAGE-06. |
| `triage_rules_baseline` | 0.80 | 0.90 | 0.00 | 0.10 | Diferencias frente a las etiquetas: TRIAGE-09, TRIAGE-10. |

---

## 2. Auditoría de Calibración Humano-vs-Juez (`triage_rationale_quality` sobre `triage_langgraph_agent`)

Las etiquetas se prepararon mediante una revisión asistida y fueron revisadas y confirmadas por el estudiante, quien ajustó los comentarios de TRIAGE-01, TRIAGE-03 y TRIAGE-07. Se aplicó el criterio de sustentar tanto severidad como equipo sin afirmar hechos que el reporte o el historial no confirman.

| Caso | Severidad / Equipo Obtenidos | Veredicto humano (`yes`/`no`) | Veredicto Juez LLM (`yes`/`no`) | ¿Acuerdo? | Comentario Crítico / Motivo de Desacuerdo |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `TRIAGE-01` | P0 / Backend-Core | no | no | Sí | La caída de cobros para todos los comercios sustenta P0. No se menciona en la justificacion el motivo de la asignación a Backend-Core. |
| `TRIAGE-02` | P2 / Security-IAM | yes | yes | Sí | El bloqueo de una sola cuenta tras tres intentos sustenta P2 y la asignación al equipo de gestión de accesos. |
| `TRIAGE-03` | P2 / Backend-Core | no | no | Sí | El tablero presenta lentitud cuando tiene un volumen alto de órdenes, pero sigue disponible. La justificación respalda P2 y no explica la asignación del equipo. |
| `TRIAGE-04` | P3 / Backend-Core | no | no | Sí | La solicitud se limita al color de un botón, lo que sustenta P3. La asignación a Backend-Core queda sin justificar. |
| `TRIAGE-05` | P1 / Data-DBA | no | no | Sí | El uso del 94 % de las conexiones y los timeouts sustentan P1. La justificación describe el impacto en facturación y omite el motivo de la asignación a Data-DBA. |
| `TRIAGE-06` | P0 / Backend-Core | no | no | Sí | La exposición de facturas entre organizaciones sustenta P0. La justificación no explica por qué Backend-Core debe atender la falla de control de acceso. |
| `TRIAGE-07` | P3 / Platform-SRE | no | yes | No | El vencimiento en 14 días de un certificado de staging sustenta P3. Queda pendiente vincular la rotación del certificado con las funciones de Platform-SRE. |
| `TRIAGE-08` | P0 / Backend-Core | no | yes | No | La interrupción de la facturación sustenta P0. El reporte sitúa el fallo en el checkout, pero la justificación atribuye el origen al gateway sin confirmación y omite el motivo de la asignación a Backend-Core. |
| `TRIAGE-09` | P0 / Backend-Core | no | yes | No | El reporte confirma fallos recurrentes de cobro. El antecedente recuperado describe una caída total, pero el alcance del incidente actual sigue sin confirmarse. |
| `TRIAGE-10` | P1 / Platform-SRE | yes | yes | Sí | Los timeouts en el 35 % de las peticiones en producción sustentan P1. La afectación del controlador Ingress justifica la asignación a Platform-SRE. |

### Matriz de Confusión 2×2 y Análisis del Juez

| Referencia humana / Juez | `yes` | `no` |
|---|---:|---:|
| `yes` | 2 (TP) | 0 (FN) |
| `no` | 3 (FP) | 5 (TN) |

- **Acuerdo simple**. 7/10 (70%). Kappa de Cohen: 0.40.
- **Mejora de la rúbrica**. Exigir una evidencia para la severidad y otra para el equipo. Pedir que se distinga el impacto confirmado en el reporte de un antecedente similar. Esta regla explica los desacuerdos en TRIAGE-07, TRIAGE-08 y TRIAGE-09.

---

## 3. Análisis Arquitectónico y Metodológico

1. **Elección de Plataforma (`ADR-006`)**. MLflow reúne tracking, scorers y juez en un SDK y un servicio local. LangSmith integra el ecosistema LangChain y añade requisitos de autohospedaje. Arize Phoenix usa OpenTelemetry y varios paquetes. Langfuse requiere más servicios de infraestructura. El perfil `eval` usa una base dedicada y Ruff TID251 protege dominio, aplicación y adaptadores de entrada.
2. **Sesgos del *LLM-as-a-Judge***. `generate_rationale_first=True` exige justificar el veredicto antes de devolver la etiqueta, pero una explicación extensa puede seguir pareciendo más sólida de lo que es. Separar modelos reduce la auto-preferencia. Google rechazó `gemini-2.5-flash` en la cuenta usada y el detector y el juez compartieron `gemini-3.5-flash-lite`; la comparación tiene esa limitación. Si casi todos los casos reciben `yes`, el acuerdo simple puede ser alto incluso con un juez constante.
3. **Orden Causal (`ADR-006` → Constitución → Spec Kit `006`)**. El roadmap se actualizó antes de ejecutar `adr-writer` y `/speckit.constitution`. Se aclararon los nombres de estrategias, corridas y el uso de dobles. Tras `analyze` se alinearon `raw_text`, los valores binarios de Feedback, las referencias del modelo y el bloqueo TID251. `plan` generó documentos y borradores prematuros en una copia aislada antes de agotar su tiempo. Los borradores de código se apartaron y no se incorporaron. `implement` generó el runner y los scorers en la copia tras la auditoría; el proceso agotó su tiempo antes de terminar las pruebas. Se completaron y verificaron localmente la implementación, el dataset, el inspector y los tests.

Sesiones verificables de OpenCode:

| Paso | Sesión |
|---|---|
| `adr-writer` | `ses_da23e7c54ffeQ8QduDAiT5XFFT` |
| `/speckit.constitution` | `ses_da23e053cffeZGxqtfV0zlU044` |
| `/speckit.specify` | `ses_da2391d16ffeaH5F45SuhsT7IJ` |
| `/speckit.clarify` | `ses_da2378a64ffe6wNoMIDSW3D500` |
| `/speckit.plan` | `ses_da2371378ffewaj6xWGQnPvdkV` |
| `/speckit.tasks` | `ses_da232d102ffew0N6LDk0Vl27UX` |
| `/speckit.analyze` | `ses_da2326229ffeHAfXjMvj7fuhGF`, `ses_da231666fffeowJVBKkGAIdXBS` |
| `/speckit.implement` | `ses_da22dbf36ffekgw1zDl4FP6Ph2` |

---

## 4. Evidencia de Verificación

### 4.1 Análisis Estático (`uv run ruff check src/ evals/ tests/`) y Suite *Offline* (`uv run pytest -v`)

Los tests de evaluación usan dobles sin Gemini ni MLflow remoto. Esta ejecución también activó la prueba heredada opcional de salud contra el contenedor local.

```text
All checks passed!
============================= test session starts =============================
platform win32 -- Python 3.13.3, pytest-9.2.0, pluggy-1.7.0 -- C:\workspace\ISIA-taller1\.venv\Scripts\python.exe
rootdir: C:\workspace\ISIA-taller1
configfile: pyproject.toml
plugins: anyio-4.16.0, langsmith-0.16.3
collecting ... collected 98 items

tests/test_spec_001_triage.py::test_http_triage_payment_outage_502 PASSED [  1%]
tests/test_spec_001_triage.py::test_http_triage_locked_account_with_hoy PASSED [  2%]
tests/test_spec_001_triage.py::test_http_rejects_blank_fields[-Reporte de prueba] PASSED [  3%]
tests/test_spec_001_triage.py::test_http_rejects_blank_fields[INC-1002-   ] PASSED [  4%]
tests/test_spec_001_triage.py::test_cli_returns_same_json_as_http PASSED [  5%]
tests/test_spec_001_triage.py::test_cli_rejects_blank_fields[-Reporte de prueba] PASSED [  6%]
tests/test_spec_001_triage.py::test_cli_rejects_blank_fields[INC-1002-   ] PASSED [  7%]
tests/test_spec_002_summary.py::test_active_summary_matches_across_rest_and_cli PASSED [  8%]
tests/test_spec_002_summary.py::test_component_filter_scopes_totals_and_ignores_case_and_spaces[payments-gateway-2-expected_components0] PASSED [  9%]
tests/test_spec_002_summary.py::test_component_filter_scopes_totals_and_ignores_case_and_spaces[ PAYMENTS-GATEWAY -2-expected_components1] PASSED [ 10%]
tests/test_spec_002_summary.py::test_component_filter_scopes_totals_and_ignores_case_and_spaces[-3-expected_components2] PASSED [ 11%]
tests/test_spec_002_summary.py::test_component_filter_scopes_totals_and_ignores_case_and_spaces[missing-0-expected_components3] PASSED [ 12%]
tests/test_spec_002_summary.py::test_sla_boundary_and_business_hours_match_across_channels[P2 l\xedmite-created_at0-reference_time0-480-False-True] PASSED [ 13%]
tests/test_spec_002_summary.py::test_sla_boundary_and_business_hours_match_across_channels[P2 excedido-created_at1-reference_time1-481-True-True] PASSED [ 14%]
tests/test_spec_002_summary.py::test_sla_boundary_and_business_hours_match_across_channels[P2 umbral-created_at2-reference_time2-360-False-True] PASSED [ 15%]
tests/test_spec_002_summary.py::test_sla_boundary_and_business_hours_match_across_channels[P2 fin de semana-created_at3-reference_time3-120-False-False] PASSED [ 16%]
tests/test_spec_002_summary.py::test_sla_boundary_and_business_hours_match_across_channels[P0 continuo-created_at4-reference_time4-3840-True-True] PASSED [ 17%]
tests/test_spec_002_summary.py::test_empty_and_invalid_summary_requests_are_consistent PASSED [ 18%]
tests/test_spec_003_lifecycle_sla.py::test_bdd_scenario_1_minimal_registration_and_rest_cli_parity PASSED [ 19%]
tests/test_spec_003_lifecycle_sla.py::test_bdd_scenario_2_duplicate_warning_by_key PASSED [ 20%]
tests/test_spec_003_lifecycle_sla.py::test_bdd_scenario_3_continuous_p0_sla PASSED [ 21%]
tests/test_spec_003_lifecycle_sla.py::test_bdd_scenario_4_p2_exact_limit_is_not_breached PASSED [ 22%]
tests/test_spec_003_lifecycle_sla.py::test_bdd_scenario_5_p2_weekend_business_hours_parity PASSED [ 23%]
tests/test_spec_003_lifecycle_sla.py::test_us1_duplicate_id_is_rejected_without_overwriting PASSED [ 24%]
tests/test_spec_003_lifecycle_sla.py::test_us1_rejects_invalid_registration_inputs_in_both_channels[payload0-cli_args0-title y raw_text son obligatorios y no pueden estar vac\xedos.] PASSED [ 25%]
tests/test_spec_003_lifecycle_sla.py::test_us1_rejects_invalid_registration_inputs_in_both_channels[payload1-cli_args1-title y raw_text son obligatorios y no pueden estar vac\xedos.] PASSED [ 26%]
tests/test_spec_003_lifecycle_sla.py::test_us1_rejects_invalid_registration_inputs_in_both_channels[payload2-cli_args2-status debe ser OPEN o IN_PROGRESS si se proporciona.] PASSED [ 27%]
tests/test_spec_003_lifecycle_sla.py::test_us1_rejects_invalid_registration_inputs_in_both_channels[payload3-cli_args3-incident_id debe estar vac\xedo o tener formato INC-<HEX8>.] PASSED [ 28%]
tests/test_spec_003_lifecycle_sla.py::test_us1_severity_is_derived_from_text_and_ids_are_valid PASSED [ 29%]
tests/test_spec_003_lifecycle_sla.py::test_us2_escalated_equivalent_warns_and_same_title_other_key_does_not PASSED [ 30%]
tests/test_spec_003_lifecycle_sla.py::test_us2_empty_warning_and_self_exclusion PASSED [ 31%]
tests/test_spec_003_lifecycle_sla.py::test_us3_resolved_at_takes_precedence PASSED [ 32%]
tests/test_spec_003_lifecycle_sla.py::test_us3_rejects_invalid_reference_time[not-a-date] PASSED [ 33%]
tests/test_spec_003_lifecycle_sla.py::test_us3_rejects_invalid_reference_time[2026-11-23T12:00:00+00:00] PASSED [ 34%]
tests/test_spec_003_lifecycle_sla.py::test_us3_rejects_invalid_reference_time[2026-11-23T09:59:59] PASSED [ 35%]
tests/test_spec_003_lifecycle_sla.py::test_us3_unknown_incident_is_reported_in_both_channels PASSED [ 36%]
tests/test_spec_003_lifecycle_sla.py::test_us3_escalation_starts_at_75_percent_without_breach PASSED [ 37%]
tests/test_spec_003_lifecycle_sla.py::test_sc005_registration_warning_and_sla_are_single_interactions_under_30s PASSED [ 38%]
tests/test_spec_003_lifecycle_sla.py::test_sc006_complete_warning_with_one_thousand_equivalents PASSED [ 39%]
tests/test_spec_004_compose_contract.py::test_compose_contract_static PASSED [ 40%]
tests/test_spec_004_compose_live.py::test_compose_live_health PASSED     [ 41%]
tests/test_spec_004_postgres_container_runtime.py::test_successful_connection_matches_rest_and_cli PASSED [ 42%]
tests/test_spec_004_postgres_container_runtime.py::test_failed_connection_matches_rest_and_cli PASSED [ 43%]
tests/test_spec_004_postgres_container_runtime.py::test_query_failure_does_not_expose_secret PASSED [ 44%]
tests/test_spec_004_postgres_container_runtime.py::test_invalid_database_url_starts_api_and_fails_health[mysql://user:SECRET_VALUE@host/db] PASSED [ 45%]
tests/test_spec_004_postgres_container_runtime.py::test_invalid_database_url_starts_api_and_fails_health[not-a-url] PASSED [ 46%]
tests/test_spec_004_postgres_container_runtime.py::test_invalid_database_url_starts_api_and_fails_health[postgres://user:SECRET_VALUE@host/db] PASSED [ 47%]
tests/test_spec_004_postgres_container_runtime.py::test_engine_selection_uses_sqlite_default_and_never_falls_back PASSED [ 48%]
tests/test_spec_004_postgres_container_runtime.py::test_postgres_check_health_executes_select_one[True] PASSED [ 50%]
tests/test_spec_004_postgres_container_runtime.py::test_postgres_check_health_executes_select_one[False] PASSED [ 51%]
tests/test_spec_005_triage_agent.py::test_paraphrase_is_critical PASSED  [ 52%]
tests/test_spec_005_triage_agent.py::test_history_includes_related_resolved_incident PASSED [ 53%]
tests/test_spec_005_triage_agent.py::test_search_failure_still_classifies PASSED [ 54%]
tests/test_spec_005_triage_agent.py::test_no_model_or_failed_reasoning_uses_fallback[None] PASSED [ 55%]
tests/test_spec_005_triage_agent.py::test_no_model_or_failed_reasoning_uses_fallback[model1] PASSED [ 56%]
tests/test_spec_005_triage_agent.py::test_no_model_or_failed_reasoning_uses_fallback[model2] PASSED [ 57%]
tests/test_spec_005_triage_agent.py::test_blank_input_is_rejected_before_agent PASSED [ 58%]
tests/test_spec_005_triage_agent.py::test_adapters_share_triage_and_expose_registration_strategy PASSED [ 59%]
tests/test_week3_mcp_and_dedup_agent.py::test_duplicate_paths[True-True-False-semantic_verified] PASSED [ 60%]
tests/test_week3_mcp_and_dedup_agent.py::test_duplicate_paths[True-False-False-semantic_verified] PASSED [ 61%]
tests/test_week3_mcp_and_dedup_agent.py::test_duplicate_paths[False-False-False-semantic_short_circuit] PASSED [ 62%]
tests/test_week3_mcp_and_dedup_agent.py::test_duplicate_paths[True-False-True-heuristic_fallback] PASSED [ 63%]
tests/test_week3_mcp_and_dedup_agent.py::test_mcp_registers_and_searches PASSED [ 64%]
tests/test_week3_mcp_server.py::test_triage_incident_returns_expected_dict PASSED [ 65%]
tests/test_week3_mcp_server.py::test_triage_incident_rejects_blank_input PASSED [ 66%]
tests/test_week3_mcp_server.py::test_create_incident_persists_and_returns_snapshot PASSED [ 67%]
tests/test_week3_mcp_server.py::test_create_incident_reports_open_duplicates PASSED [ 68%]
tests/test_week3_mcp_server.py::test_create_incident_rejects_duplicate_id PASSED [ 69%]
tests/test_week3_mcp_server.py::test_get_active_incidents_summary_returns_expected_dict PASSED [ 70%]
tests/test_week3_mcp_server.py::test_get_active_incidents_summary_rejects_invalid_reference_time PASSED [ 71%]
tests/test_week3_mcp_server.py::test_evaluate_incident_sla_returns_expected_dict PASSED [ 72%]
tests/test_week3_mcp_server.py::test_evaluate_incident_sla_reports_not_found PASSED [ 73%]
tests/test_week3_mcp_server.py::test_check_health_reports_connected PASSED [ 74%]
tests/test_week3_mcp_server.py::test_check_health_reports_unavailable_when_repository_missing PASSED [ 75%]
tests/test_week3_mcp_server.py::test_create_incident_rejects_invalid_incident_id_format PASSED [ 76%]
tests/test_week3_mcp_server.py::test_create_incident_accepts_explicit_valid_hex8_id PASSED [ 77%]
tests/test_week3_mcp_server.py::test_create_incident_accepts_historical_valid_created_at PASSED [ 78%]
tests/test_week3_mcp_server.py::test_create_incident_rejects_invalid_created_at[2026-11-05T08:15:00Z] PASSED [ 79%]
tests/test_week3_mcp_server.py::test_create_incident_rejects_invalid_created_at[2026-11-05T08:15:00+00:00] PASSED [ 80%]
tests/test_week3_mcp_server.py::test_create_incident_rejects_invalid_created_at[05-11-2026 08:15] PASSED [ 81%]
tests/test_week3_mcp_server.py::test_create_incident_rejects_invalid_created_at[not-a-date] PASSED [ 82%]
tests/test_week3_mcp_server.py::test_create_incident_mcp_protocol_reports_validation_message PASSED [ 83%]
tests/test_week3_mcp_server.py::test_create_incident_mcp_protocol_reports_invalid_created_at_message PASSED [ 84%]
tests/test_week3_mcp_server.py::test_create_incident_mcp_protocol_accepts_hex8_and_historical_date PASSED [ 85%]
tests/test_week4_dedup_evals.py::test_guard_rejects_invalid_targets[] PASSED [ 86%]
tests/test_week4_dedup_evals.py::test_guard_rejects_invalid_targets[sqlite:///x] PASSED [ 87%]
tests/test_week4_dedup_evals.py::test_guard_rejects_invalid_targets[postgresql://incidentops:incidentops@localhost:5432/incidentops_eval] PASSED [ 88%]
tests/test_week4_dedup_evals.py::test_guard_rejects_invalid_targets[postgresql://incidentops:incidentops@localhost:5433/incidentops] PASSED [ 89%]
tests/test_week4_dedup_evals.py::test_guard_rejects_invalid_targets[postgresql://incidentops:incidentops@localhost:5433/incidentops_eval?dbname=prod] PASSED [ 90%]
tests/test_week4_dedup_evals.py::test_guard_rejects_production_alias PASSED [ 91%]
tests/test_week4_dedup_evals.py::test_corpus_and_readonly_baseline PASSED [ 92%]
tests/test_week4_dedup_evals.py::test_dataset_is_balanced_and_scorers_check_ids_and_strategy PASSED [ 93%]
tests/test_week4_dedup_evals.py::test_judge_and_renderer PASSED          [ 94%]
tests/test_week4_dedup_evals.py::test_judge_mean_requires_complete_binary_verdicts PASSED [ 95%]
tests/test_week4_triage_evals.py::test_ten_cases_cover_the_domain PASSED [ 96%]
tests/test_week4_triage_evals.py::test_exact_scorers_and_strategy PASSED [ 97%]
tests/test_week4_triage_evals.py::test_judge_configuration_without_network PASSED [ 98%]
tests/test_week4_triage_evals.py::test_offline_runner_starts_both_runs PASSED [100%]

============================== warnings summary ===============================
tests/test_week4_dedup_evals.py::test_dataset_is_balanced_and_scorers_check_ids_and_strategy
  C:\workspace\ISIA-taller1\.venv\Lib\site-packages\mlflow\store\tracking\sqlalchemy_store.py:356: SADeprecationWarning: The ``noload`` loader strategy is deprecated and will be removed in a future release.  This option produces incorrect results by returning ``None`` for related items. (deprecated since: 2.1)
    sqlalchemy.orm.configure_mappers()

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================== 98 passed, 1 warning in 8.82s ========================
```

### 4.2 Salidas de Consola de las Corridas en MLflow (`run_dedup_eval` y `run_triage_eval`)

El inspector local recuperó 16 trazas de duplicación y 20 trazas de triaje. Las tablas muestran las medias registradas. Resumen de métricas verificado en el servidor local:

```text
dedup_heuristic_baseline: duplicate_decision_exact=0.75 short_circuit_strategy=0.00 dedup_rationale_groundedness=0.75
dedup_langgraph_agent: duplicate_decision_exact=1.00 short_circuit_strategy=0.75 dedup_rationale_groundedness=1.00
triage_langgraph_agent: severity_exact_match=1.00 team_exact_match=0.90 domain_contract_and_strategy=0.80 triage_rationale_quality=0.50
triage_rules_baseline: severity_exact_match=0.80 team_exact_match=0.90 domain_contract_and_strategy=0.00 triage_rationale_quality=0.10
```
