# Feature 006 · Evaluación del agente de triaje

**Fecha**: 2026-12-09
**Dependencia**: ADR-006 y principio VI de la Constitución.

El equipo necesita comparar el clasificador de reglas y LangGraph sobre los mismos reportes. La decisión debe medir severidad, equipo, contrato y calidad de la justificación.

## Escenarios de aceptación

1. **Dado** el conjunto de referencia, **cuando** se carga localmente, **entonces** contiene diez casos únicos con `incident_id` y `raw_text`, expectativas etiquetadas y cobertura de P0–P3 y los cuatro equipos. La tabla enumera las referencias canónicas de la guía y sus etiquetas. El texto completo de cada reporte se incorpora al dataset local durante la implementación.
2. **Dado** un resultado y su etiqueta, **cuando** los evaluadores comparan severidad y equipo, **entonces** cada dimensión devuelve `yes` o `no` por igualdad exacta, con su explicación.
3. **Dada** una salida con literal inválido o estrategia distinta de `langgraph_agent`, **cuando** se comprueba el contrato, **entonces** devuelve `no`. El evaluador registra la degradación tal como ocurrió. No sustituye la salida del clasificador.
4. **Dado** un modelo configurado en `GEMINI_JUDGE_MODEL`, **cuando** se construye el juez, **entonces** el URI es `gemini:/<modelo>` y la prueba de construcción funciona sin red. La evaluación en vivo devuelve `yes` o `no` sobre si el rationale está respaldado por el reporte y la evidencia recuperada y explica severidad y equipo.
5. **Dado** el perfil aislado `eval`, **cuando** se ejecuta la comparación, **entonces** MLflow guarda `triage_rules_baseline` y `triage_langgraph_agent` en `incidentops-triage-evals`. Ambas corridas usan el mismo dataset y corpus en `db-eval`. El flag `--skip-judge` desactiva solo el juez y se respeta el código productivo.

## Casos de referencia

| Caso | Referencia | Severidad | Equipo |
|---|---|---|---|
| TRIAGE-01 | Gateway de pagos HTTP 502 | P0 | Backend-Core |
| TRIAGE-02 | Bloqueo de cuenta individual | P2 | Security-IAM |
| TRIAGE-03 | Lentitud de reportes de alto volumen | P2 | Backend-Core |
| TRIAGE-04 | Cambio cosmético CSV | P3 | Backend-Core |
| TRIAGE-05 | Saturación del pool PostgreSQL | P1 | Data-DBA |
| TRIAGE-06 | Exposición entre organizaciones | P0 | Security-IAM |
| TRIAGE-07 | Rotación TLS en staging | P3 | Platform-SRE |
| TRIAGE-08 | Checkout caído sin 502 | P0 | Backend-Core |
| TRIAGE-09 | Problema recurrente de cobro en carrito | P0 | Backend-Core |
| TRIAGE-10 | Timeouts parciales en ingress de Kubernetes | P1 | Platform-SRE |

## Clarificaciones y evidencia

La estrategia esperada es `langgraph_agent`. El baseline se registra como `heuristic_baseline` y una degradación real como `heuristic_fallback`. Los cuatro criterios son `severity_exact_match`, `team_exact_match`, `domain_contract_and_strategy` y `triage_rationale_quality`. Las pruebas usan dobles. La revisión humana de los diez casos del agente se registra con veredictos independientes del juez, matriz 2×2 y porcentaje de acuerdo.
