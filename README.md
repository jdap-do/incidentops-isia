# IncidentOps

Backend en Python para registrar y clasificar incidentes y evaluar sus acuerdos de nivel de servicio (SLA). La Semana 3 incorpora triaje y detección de duplicados con LangGraph, memoria semántica en PostgreSQL con pgvector y un respaldo determinista. REST, CLI y MCP comparten los casos de uso.

## Instalación

Ejecuta los comandos desde la raíz del repositorio, donde están `pyproject.toml` y `compose.yaml`. Necesitas Python 3.10+ y `uv`. Para la demostración de la Semana 3, necesitas Docker con Compose y OpenCode.

```sh
uv sync
```

## Semana 3 · PostgreSQL, Gemini y MCP

1. Crea `.env` a partir de [`.env.example`](.env.example) si todavía no existe. Para habilitar el triaje con Gemini y la búsqueda semántica, coloca tu clave en `GEMINI_API_KEY` y conserva los modelos de ejemplo o configura los habilitados en tu cuenta. Con la clave vacía, el triaje usa el respaldo determinista. Guarda la clave únicamente en el archivo local ignorado por Git.
2. Levanta PostgreSQL y la API. La API usa el puerto `8000` y PostgreSQL el `5432` de forma predeterminada.

   ```sh
   docker compose up -d --build --wait
   docker compose ps
   ```

   Si el puerto de PostgreSQL está ocupado, configura `POSTGRES_PORT` en `.env` y usa ese mismo puerto en `DATABASE_URL` para los clientes locales. Si cambias `API_PORT`, usa el nuevo puerto al consultar la API.

3. Abre OpenCode desde la raíz con las variables de `.env`. Si OpenCode no está en el `PATH`, sustituye `opencode` por la ruta a su ejecutable.

   ```sh
   uv run --env-file .env -- opencode
   ```

   Ejecuta `/mcp` y comprueba que `incidentops` aparezca conectado. Usa `check_health` para validar el acceso al repositorio y `triage_incident` para clasificar un reporte de prueba. La configuración del proveedor de OpenCode es independiente de la clave que usa el servidor MCP.

## Verificación

```sh
uv run ruff check .
uv run pytest -v
```

La prueba de salud con Compose requiere la API levantada. Para incluirla, define `RUN_COMPOSE_TESTS=1` y, si cambiaste el puerto, `API_PORT` en la terminal de pruebas. La [bitácora de Semana 3](TRIAGE_AGENT_LOG.md) reúne los casos de OpenCode, las respuestas MCP y la evidencia de Spec Kit.

## Semana 4 · Evaluación de duplicados

El perfil `eval` levanta PostgreSQL con pgvector en `127.0.0.1:5433` y MLflow en `127.0.0.1:5000`. Sus volúmenes son independientes de los servicios de la aplicación. Incorpora a tu `.env` las variables de evaluación de [`.env.example`](.env.example) y usa una clave Gemini válida.

```sh
uv sync
docker compose --env-file .env.example -p incidentops-week4 --profile eval up -d --wait db-eval mlflow
uv run --env-file .env python -m evals.run_dedup_eval
uv run --env-file .env python -m evals.inspect_eval
```

El runner vuelve a sembrar los ocho incidentes canónicos en la base exclusiva de evaluación. Usa ese mismo corpus para comparar las reglas con LangGraph sobre los ocho casos del dataset. `--skip-judge` omite el juez de justificaciones. La búsqueda vectorial y el detector agéntico siguen utilizando Gemini. El criterio de estrategia mide el comportamiento esperado del agente, por lo que el baseline heurístico no obtiene puntos en ese criterio.

El ejemplo usa `gemini-3.5-flash-lite` para el juez porque Google rechazó `gemini-2.5-flash` en la cuenta de prueba. Si tu cuenta permite un modelo diferente, configúralo en `GEMINI_JUDGE_MODEL` para reducir el sesgo de evaluar al agente con su propio modelo.

En la interfaz de MLflow, abre el experimento `incidentops-dedup-evals` para comparar ambas corridas. El inspector también muestra los detalles por caso en la terminal. Para exportarlos usa `--output` con una ruta fuera del repositorio.

```sh
uv run ruff check src/ evals/ tests/
uv run pytest -v
```

## Ejercicios de la Semana 1

Estos comandos también se ejecutan desde la raíz del repositorio.

### 1. Fase 1 — Auditoría de Tokens con `tiktoken`: Fuerza Bruta vs. `grep` vs. LSP
Compara cuántos tokens reales consume leer todos los archivos del repositorio (`glob` + `read`), leer los archivos `.py` coincidentes (`grep` + `read`) o extraer únicamente la definición, firmas de tipos y referencias de un símbolo como lo hace un servidor **LSP**:

```bash
uv run python -m src.context_audit --symbol evaluate_sla_status
uv run python -m src.context_audit --symbol get_active_incidents_summary
uv run python -m src.context_audit --symbol classify_incident_report
```

Para comparar el impacto en tokens de distintos formatos de serialización de datos (JSON indentado, JSON compacto, YAML, CSV):

```bash
uv run python -m src.context_audit --compare-formats
```

### 2. Fase 2 — Benchmark del Repositorio de Incidentes (10,000 registros)
Ejecuta el escenario con deuda técnica (escaneo completo en memoria y problema de consultas N+1 sobre 10,000 incidentes en SQLite):

```bash
uv run python -m src.incident_repository
```

### 3. Fase 3 — Auditoría del Motor de Triaje (`src/triage_rules.py`)
Evalúa cómo el motor heurístico actual clasifica los 10 incidentes de [`data/sample_incidents.json`](data/sample_incidents.json) e identifica sus fallos de diseño:

```bash
uv run python -m src.triage_rules
```

### 4. Verificación del Cálculo Determinista de SLA (`src/sla_calculator.py`)
Ejecuta la demostración del cálculo de SLA, incluido el horario hábil para tickets `P2` y `P3`.

```bash
uv run python -m src.sla_calculator
```
