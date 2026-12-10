# Modelo de datos 006

- **CasoEvaluacion**. `case_id` identifica TRIAGE-01 a TRIAGE-10. `inputs.incident_id` y `inputs.raw_text` identifican y describen el reporte. `expectations` incluye `severity`, `recommended_team` y `expected_agent_strategy`.
- **ResultadoTriaje**. Contiene `incident_id`, `severity`, `recommended_team`, `strategy`, `rationale` y `similar_incident_ids`. La evidencia recuperada se adjunta desde el corpus autorizado para permitir la evaluación de la justificación.
- **Feedback**. `value` es `yes` o `no` y `rationale` explica el veredicto. Su promedio representa la proporción de `yes` cuando hay veredicto para todos los casos.
- **CorridaMLflow**. Cada corrida almacena parámetros, métricas y trazas con entradas, salidas, expectativas y feedback por caso.
- **Calibración**. Los diez veredictos humanos independientes se comparan con los del juez mediante `TP`, `TN`, `FP`, `FN` y `acuerdo` simple.
