# Tareas 006

- [x] T001 Preparar el dataset de diez reportes y validar cobertura y estructura (BDD 1). data-model.md: `CasoEvaluacion.case_id`, `CasoEvaluacion.inputs.incident_id`, `CasoEvaluacion.inputs.raw_text`, `CasoEvaluacion.expectations`.
- [x] T002 Implementar igualdad exacta de severidad y equipo y comprobar respuestas positivas y negativas (BDD 2). data-model.md: `ResultadoTriaje.severity`, `ResultadoTriaje.recommended_team`, `Feedback.value`, `Feedback.rationale`.
- [x] T003 Validar literales de dominio y estrategia, incluidas degradación y baseline (BDD 3). data-model.md: `ResultadoTriaje.strategy`, `ResultadoTriaje.severity`, `ResultadoTriaje.recommended_team`, `Feedback.value`.
- [x] T004 Construir y probar el juez parametrizado con dobles sin red (BDD 4). Usar solo {{ inputs }}, {{ outputs }} y {{ expectations }}. La prueba reemplaza make_judge con un doble local y comprueba GEMINI_JUDGE_MODEL, URI, variables y salida binaria sin invocar Gemini. data-model.md: `ResultadoTriaje.rationale`, `ResultadoTriaje.similar_incident_ids`, `Feedback.value`, `Feedback.rationale`.
- [x] T005 Crear el runner, ambas corridas y la opción `--skip-judge` sobre el perfil aislado (BDD 5). data-model.md: `ResultadoTriaje.incident_id`, `CorridaMLflow.parameters`, `CorridaMLflow.metrics`, `CorridaMLflow.traces`.
- [x] T006 Adaptar el inspector para exportar las trazas de los dos experimentos. data-model.md: `CorridaMLflow.traces`, `Feedback.rationale`.
- [x] T007 Verificar los tres bloqueos TID251 de `mlflow`, ejecutar Ruff y pytest offline y confirmar que `src/` y la base operativa conservan su comportamiento.
- [x] T008 Ejecutar las corridas reales de triaje y revisar sus cuatro métricas por corrida.
- [x] T009 Reunir diez etiquetas humanas y calcular matriz y acuerdo contra el juez. data-model.md: `Calibración.TP`, `Calibración.TN`, `Calibración.FP`, `Calibración.FN`, `Calibración.acuerdo`.
- [x] T010 Consolidar la evidencia de duplicación, triaje y calibración en `EVALS_LOG.md`.
