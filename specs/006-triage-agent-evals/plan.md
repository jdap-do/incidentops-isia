# Plan de implementación 006

**Especificación**: [spec.md](spec.md)
**Gobernanza**: ADR-006 y Constitución 2.1.0.

1. Crear el dataset local en `evals/datasets/triage_golden.json` con los diez IDs y etiquetas del enunciado y expectativas de estrategia.
2. Implementar tres scorers deterministas y un juez configurable en `evals/scorers/triage_scorers.py`. Mantener la construcción offline, utilizar solo variables reservadas del juez y guardar el feedback por caso.
3. Construir `evals/run_triage_eval.py` sobre `prepare_eval_environment()`. El baseline usa `RuleBasedTriageClassifier` y se etiqueta en evals. El agente usa `LangGraphTriageAgent` con el índice de evaluación real. Registrar como trazas principales las entradas, salidas y razones de cada caso. Loguear el promedio del juez sobre veredictos completos.
4. Reutilizar `evals.inspect_eval` para ambos experimentos y comprobar que exporta los diez casos de cada corrida de triaje con sus expectativas y feedback.
5. Ejecutar pruebas offline en `tests/test_week4_triage_evals.py` y verificar Ruff y la suite heredada. Ejecutar luego ambas corridas reales y revisar el juez con las etiquetas humanas.
6. Consolidar métricas de duplicación y triaje, calibración y evidencia en `EVALS_LOG.md`.

El código de evaluación permanece en `evals/`, PostgreSQL de evaluación en `db-eval` y tracking en MLflow 3 local. Se preservan la base operativa y todo módulo productivo en `src/`. Los casos reales solo se envían al proveedor en una corrida autorizada.
