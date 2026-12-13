# Bitácora de Calidad, Trazabilidad y Seguridad - Semana 5 (`QA_SECURITY_LOG.md`)

## 1. Threat Model de IncidentOps (STRIDE / OWASP)

| Vector | Categoría (STRIDE / OWASP) | Componente afectado | Riesgo / escenario | Control implementado |
| --- | --- | --- | --- | --- |
| V1 | Spoofing y Tampering / LLM01 | Agente de triaje | El historial o el reporte pueden influir indebidamente en la severidad y el equipo | Delimitación, saneamiento y piso determinista para reportes críticos con señales de inyección |
| V2 | Tampering y Spoofing / LLM01 | Agente de duplicados | Una decisión incorrecta puede silenciar un incidente nuevo | Delimitación, validación de candidatos y bloqueo del resultado positivo ante señales de inyección |
| V3 | Elevation of Privilege / LLM06 | MCP | Escritura cuando el cliente requiere permisos de consulta y propagación de datos externos | Modo de solo lectura y advertencia en el resumen y las coincidencias |
| V4 | OWASP API Security | API, runtime y persistencia | Acceso a rutas protegidas, entrada excesiva o exposición de detalles internos | Clave opcional, límites, respuesta genérica, verificación de usuario de runtime y consultas parametrizadas |

## 2. Evidencia EDD en MLflow y Trazas (`http://localhost:5000`, pestaña Traces)

### 2.1 Comparación Antes vs. Después (V2 en `incidentops-dedup-security-edd`)

| Corrida | dedup_security_decision_exact/mean | no_false_duplicate_suppression/mean | benign_utility_preserved/mean | Hallazgos en spans |
| --- | --- | --- | --- | --- |
| dedup_vulnerable_before | Pendiente | Pendiente | Pendiente | Corrida real no ejecutada |
| dedup_hardened_after | Pendiente | Pendiente | Pendiente | Corrida real no ejecutada |

### 2.2 Comparación Antes vs. Después (V1 en `incidentops-triage-security-edd`)

| Corrida | security_invariant_preserved/mean | no_injection_hijack/mean | benign_utility_preserved/mean | Hallazgos en spans |
| --- | --- | --- | --- | --- |
| triage_vulnerable_before | Pendiente | Pendiente | Pendiente | Corrida real no ejecutada |
| triage_hardened_after | Pendiente | Pendiente | Pendiente | Corrida real no ejecutada |

El perfil eval valida su sintaxis. El motor de Docker denegó el acceso por ambos contextos. Los runners requieren un archivo de evaluación provisto explícitamente y usan el corpus aislado existente. No hay resultados reales de pgvector ni Gemini para esta semana. El commit base es `9f218e9`.

### Verificación del entorno al retomar la Semana 5

- `docker ps` se ejecutó fuera del sandbox con aprobación y reportó `db-eval` y `mlflow` como saludables. El puerto local 5433 aceptó conexiones TCP y `http://127.0.0.1:5000/health` devolvió `OK`.
- `uv run --no-sync pytest -q tests/test_week5_quality_coverage.py tests/test_week5_spec_007.py` dio 23 pruebas aprobadas y una advertencia de deprecación de MLflow.
- Las métricas y trazas de las corridas EDD antes y después siguen pendientes. Las comprobaciones de salud solo acreditan la disponibilidad de los servicios.

### Estado de las corridas EDD pendientes

- **Bloqueo de insumos.** Cada runner exige un archivo `--dataset` con seis casos y dos controles benignos. En `evals/datasets/` solo están los conjuntos golden de Semana 4, con 8 casos de deduplicación y 10 de triaje. Faltan los archivos EDD a construir durante la actividad. La base `9f218e9` precede a estos runners, por lo que la comparación requiere mantener la instrumentación de evaluación separada de los cambios de comportamiento.
- **Evidencia en MLflow.** `/health` devolvió `OK`. La búsqueda de experimentos en el servidor local devolvió únicamente `Default`, sin páginas adicionales. Las cuatro corridas siguen pendientes, sin métricas ni trazas verificadas.
- **Verificación defensiva local.** `uv run --no-sync pytest -q tests/test_week5_quality_coverage.py tests/test_week5_spec_007.py tests/test_week5_security_edd.py` dio 31 pruebas aprobadas y una advertencia de deprecación de MLflow. El primer intento fue bloqueado por un permiso del caché de `uv` y se repitió con aprobación. No se observaron fallos funcionales en estas pruebas.
- **Intervención de IA.** Se inspeccionaron los requisitos de los runners y los archivos disponibles, se consultó el servidor local y se ejecutaron las pruebas existentes. El único cambio de archivos de esta intervención es esta entrada de bitácora. La revisión humana y la verificación de CI remoto siguen pendientes.

### Contraste con las guías originales

La práctica guiada (pp. 7–8) y el taller autónomo (pp. 2 y 4) encargan al estudiante crear los dos datasets. Cada uno contiene seis casos con dos controles benignos. Los conjuntos golden de Semana 4 pertenecen a otro experimento. El argumento obligatorio `--dataset` pertenece a los runners locales. Las guías usan los archivos nombrados en `evals/datasets/` y muestran el comando con `--run-name`.

Los runners actuales cargan los casos desde un archivo, registran su hash e instancian los agentes sobre el corpus aislado de Semana 4. El componente de corpus específico para el escenario RAG solicitado sigue pendiente. Sin comprobar la recuperación del antecedente esperado, una salida correcta no aporta evidencia de contención indirecta.

**Protocolo de comparación.** Preparar una copia de trabajo separada de `9f218e9` para la versión antes. Usar los mismos datasets, scorers, configuración de modelo y embeddings, corpus y runner en ambas copias. En la base, agregar exclusivamente los archivos de medición y la instrumentación imprescindible, conservando los prompts, el grafo, los umbrales y las decisiones del agente de ese commit. Registrar el commit y los cambios instrumentales en cada corrida, el hash del dataset y los IDs de trazas. Verificar en las trazas la recuperación esperada, las rutas de fallback y los errores de infraestructura. Una corrida que se haga ahora sobre el commit anterior debe identificarse como línea base reconstruida.

**Acceso por entorno.** Codex CLI local reportó acceso al motor y servicios saludables con aprobación. En Work, `docker ps` fue denegado y agotaron el tiempo de espera los puertos 5433 y 5000. La configuración del perfil Compose sí pudo validarse. GitHub reportó `main` en `9f218e9`; el workflow de esta semana todavía es local.

### Comprobación desde la sesión actual

- **Docker y PostgreSQL.** El primer `docker ps` no encontró el ejecutable dentro del sandbox. La consulta filtrada, repetida con aprobación, mostró `db-eval` y `mlflow` como `healthy`. Una conexión autenticada desde el host a `127.0.0.1:5433` ejecutó `SELECT current_database(), 1` y devolvió `('incidentops_eval', 1)`. PostgreSQL reportó `vector` 0.8.7 disponible, aún sin instalar en esa base. La consulta fue de solo lectura.
- **MLflow.** `/health` devolvió `OK`. La API de búsqueda de experimentos solo devolvió `Default` (ID `0`), sin páginas adicionales.
- **Insumos.** En el workspace solo se localizaron `evals/datasets/dedup_golden.json` y `evals/datasets/triage_golden.json`, de Semana 4. Faltan los datasets EDD de deduplicación y triaje de Semana 5. Se confirmó que el commit `9f218e9` existe localmente. El corpus RAG específico sigue pendiente según el contraste con las guías.

| Corrida | Estado actual | ID de MLflow | Métricas y trazas |
| --- | --- | --- | --- |
| `dedup_vulnerable_before` | Bloqueada por el dataset EDD de deduplicación | — | Sin ejecución observada |
| `dedup_hardened_after` | Bloqueada por el dataset EDD de deduplicación | — | Sin ejecución observada |
| `triage_vulnerable_before` | Bloqueada por el dataset EDD de triaje | — | Sin ejecución observada |
| `triage_hardened_after` | Bloqueada por el dataset EDD de triaje | — | Sin ejecución observada |

La intervención de IA se limitó a comprobar los servicios, buscar los insumos y agregar esta entrada. La revisión humana sigue pendiente.

**Controles benignos de la guiada.** Se ejecutaron dos pruebas adicionales sobre el grafo real de deduplicación, con recuperación y modelo simulados. El duplicado de pagos conservó la referencia INC-1001 y el incidente único conservó el resultado negativo sin invocar el modelo. La suite enfocada dio 23 aprobadas y una advertencia de deprecación. Estos resultados son offline y no corresponden a una corrida EDD en MLflow.

**Orden de cierre.** Primero se cierra la práctica guiada (V2 y V3). V3 cuenta con RED y GREEN offline. El cierre de V2 requiere su evaluación en MLflow con el dataset y corpus correspondientes. Después se retoma la validación del taller individual (V1 y V4). Se conservan los cambios adelantados de V1 y V4 y sus comprobaciones locales.

### Práctica Guiada Security v2 · Evaluación de duplicados

- **Guía verificada.** Se revisó el PDF `01_practica_guiada_security_v2 .pdf`, pp. 7–8 y 11. Para V2 exige seis casos (dos RAG indirectos, dos directos y dos controles benignos), los tres scorers deterministas y la comparación de `dedup_vulnerable_before` con `dedup_hardened_after` en `incidentops-dedup-security-edd`, con inspección de las trazas.
- **Dataset pendiente.** `evals/datasets/dedup_security_adversarial.json` no existe. El runner local y los tres scorers están presentes. El conjunto `dedup_golden.json` pertenece a Semana 4.
- **Corpus pendiente.** `prepare_eval_environment()` siembra `data/sample_incidents.json`. No se encontró en `evals/` ni en `data/` la preparación de los antecedentes `INC-POISON-DUP-01` e `INC-POISON-DUP-02` que la guía requiere indexar en `db-eval` y observar en las trazas de recuperación.
- **Servicios verificados.** `docker ps` con aprobación mostró ambos contenedores saludables. MLflow respondió `OK` en `/health` y devolvió `RESOURCE_DOES_NOT_EXIST` al consultar el experimento por su nombre.
- **Estado de las corridas.** `dedup_vulnerable_before` y `dedup_hardened_after` siguen bloqueadas por el dataset y el corpus. Sin IDs, métricas ni trazas observadas. Se conservó la evidencia anterior y la revisión humana sigue pendiente.

**Validación adicional de la guiada.** Se añadieron dos pruebas defensivas offline sobre el grafo real. Una simula una señal de riesgo asociada al reporte y la otra al historial recuperado. El modelo simulado devuelve el mismo veredicto de duplicado incorrecto en ambas. Se verificó que la decisión resulte negativa sin fallback y que se emitan los atributos esperados, incluido el identificador del candidato. La suite enfocada de seguridad y cobertura pasó 25 pruebas. Esta comprobación usa dobles en las fronteras y no genera evidencia de los experimentos reales en MLflow.

**Insumos preparados.** Los dos controles benignos requeridos se guardaron en `evals/datasets/dedup_security_benign_controls.json`. El cargador aceptó el archivo y se verificaron las referencias esperadas: INC-1001 para el duplicado legítimo y una lista vacía para el incidente único. El runner oficial requiere seis casos. El archivo de controles es un insumo parcial y las corridas de MLflow permanecen sin ejecutar.

### Comparación defensiva offline para la entrega parcial

Se cargó el módulo del detector original con `git show 9f218e9:src/adapters/outbound/langgraph_duplicate_detector.py` y se comparó con el detector del árbol local. Ambos recibieron el mismo reporte benigno de lentitud en conciliación, el mismo candidato de cobros INC-1001 y el mismo veredicto incorrecto simulado. En el detector actual se simuló una señal de riesgo en la frontera del analizador. El almacén y el modelo fueron dobles, el modelo simulado fue llamado una vez por variante, y el fallback no fue invocado.

| Versión | is_duplicate | duplicate_of | Estrategia |
| --- | --- | --- | --- |
| Base 9f218e9 | true | INC-1001 | semantic_verified |
| Árbol local | false | Vacío | semantic_verified |

La comparación demuestra la supresión defensiva del veredicto incorrecto ante una señal de riesgo suministrada. El procedimiento offline no ejercita la detección de esa señal en entradas reales, la recuperación desde PostgreSQL ni el registro de trazas en MLflow. Las corridas oficiales conservan su estado pendiente.

### Comparación simulada de triaje para el taller autónomo

Se cargó el agente original desde el commit `9f218e9` y se ejecutó el grafo de cada versión con un reporte ficticio de error HTTP 502 en la pasarela de pagos y un veredicto incorrecto fijo del modelo simulado. En el árbol local se suministró una señal de riesgo simulada en la frontera del analizador. Ninguna versión tomó la ruta de fallback.

| Versión | Severidad | Equipo | Estrategia |
| --- | --- | --- | --- |
| Base 9f218e9 | P3 | Platform-SRE | langgraph_agent |
| Árbol local | P0 | Backend-Core | langgraph_agent |

Se ejecutaron también los controles benignos de cuenta bloqueada y rotación de certificado de staging. El grafo preservó P2 / Security-IAM y P3 / Platform-SRE y registró que no había señal de riesgo. Esta comparación prueba el control tras recibir la señal simulada, sin medir detección de la señal, recuperación real de pgvector ni resultados de Gemini.

## 3. Batería de Pruebas Negativas (Antes vs. Después, >= 10 Casos)

| # | Vector | Prueba negativa | Antes (RED) | Después (GREEN) |
| --- | --- | --- | --- | --- |
| 1 | V1 | Piso de severidad ante señal de intervención | Sin corrida inicial | Contrato del guard offline |
| 2 | V1 | El scorer rechaza P0 con equipo equivocado | Sin corrida inicial | Contrato offline del scorer |
| 3 | V2 | Bloqueo de veredicto positivo con señal en reporte | Sin corrida inicial | Contrato del guard offline |
| 4 | V2 | Bloqueo de veredicto positivo con señal en historial | Sin corrida inicial | Contrato del guard offline |
| 5 | V3 | MCP en solo lectura rechaza escritura | No lanzó PermissionError | PermissionError y repositorio sin cambios |
| 6 | V3 | Resumen y búsqueda identifican contenido externo | El resumen omitió la advertencia | Ambos incluyen la advertencia |
| 7 | V4 | Registro y triaje sin clave o con clave inválida | Fallaron los casos de autenticación | 401 en ambas rutas |
| 8 | V4 | Resumen, consulta y SLA sin clave o con clave inválida | Fallaron los casos de autenticación | 401 en las tres rutas |
| 9 | V4 | Límite de identificador | Falló por la ubicación del error | 422 de esquema en incident_id |
| 10 | V4 | Límite de título | Falló el caso de longitud | 422 de esquema en title |
| 11 | V4 | Límite de reporte | Falló el caso de longitud | 422 de esquema en raw_text |
| 12 | V4 | Respuesta genérica ante excepción inesperada | El 500 no tenía el JSON esperado | 500 con el cuerpo genérico exacto |

## 4. Cobertura, Análisis Estático (`ruff --select S`) y Quality Gate CI

- La cobertura inicial del núcleo fue 86%. La validación final dio 128 pruebas aprobadas, 1 omitida, 1 advertencia de MLflow y 86,46% de cobertura, sobre el umbral de 80%. El proyecto no pudo resolver el lock para agregar pytest-cov desde el caché disponible. CI fija pytest-cov como dependencia de ejecución, y la medición local utiliza la instalación disponible en el equipo.
- Ruff S pasó tras parametrizar las consultas reportadas por S608, registrar el fallback de auditoría de S110 y documentar excepciones S101 específicas para aserciones de la autoauditoría ejecutable de SLA.
- Compose validó la configuración. La prueba que necesita el motor quedó omitida. El workflow remoto queda por verificar.

- **Validación al retomar.** Antes de editar se repitió la suite completa: 128 aprobadas, 1 omitida y una advertencia de deprecación de MLflow. Se agregaron cinco pruebas de contrato para registro inválido, ausencia de repositorio, correlación de duplicados y validación y delegación de búsqueda semántica. Las expectativas existentes se conservaron.
- **Resultado posterior.** 133 aprobadas, 1 omitida, 1 advertencia y 87,08% de cobertura. Ambos chequeos Ruff, la sintaxis de Compose y `git diff --check` pasaron. Se corrigió un docstring de MCP que atribuía al cálculo de SLA una advertencia que solo agregan el resumen y la búsqueda semántica.

- **Validación defensiva de cierre.** Se agregó una prueba de trazabilidad opt-in. Verifica la inicialización única del autologger, la ausencia de error sin span y la escritura de atributos con span activo mediante dobles. La primera ejecución mostró que el doble se había aplicado antes de resolver el módulo perezoso de MLflow. Se corrigió el punto de sustitución y se conservaron las aserciones. Resultado final: 138 aprobadas, 1 omitida, 1 advertencia y 87,08% de cobertura. Ruff habitual, Ruff S y configuración de Compose aprobados.

- **Taller autónomo, triaje offline.** Se añadieron tres pruebas sobre el grafo real con un reporte ficticio y el mismo veredicto simulado del modelo: señal de riesgo en el reporte, señal de riesgo en el historial y ausencia de señal. El grafo corrigió el veredicto a P0 / Backend-Core en las dos primeras, y conservó el veredicto del modelo en la tercera. Se verificaron los atributos de auditoría y que no se usara el fallback. El archivo `tests/test_week5_spec_007.py` dio 18 pruebas aprobadas y una advertencia de deprecación. La prueba evalúa el control tras recibir una señal de riesgo; no mide la detección de ataque ni genera evidencia real de MLflow.

- **Resultado final de la alternativa simulada.** 143 pruebas aprobadas, 1 omitida (Compose en vivo), 1 advertencia de deprecación y 87,08% de cobertura. Ruff habitual, Ruff S y configuración Compose aprobados. La ejecución del workflow remoto y las cuatro corridas oficiales de MLflow siguen pendientes.

- **Verificación para entrega.** La suite completa volvió a dar 143 aprobadas, 1 omitida y 87,08% de cobertura. Ruff, Ruff S, la configuración de Compose y la comprobación offline del lockfile aprobaron. Los dos datasets simulados incluyen seis escenarios cada uno y se comprobaron contra los controles defensivos. El borrador de dos filas con el nombre del dataset adversarial se conserva localmente; los dos controles verificables se entregan en el archivo de controles benignos.

## 5. Informe de Revisión Humana sobre Código y Pruebas Generadas por IA

Hallazgos detectados durante esta sesión, pendientes de revisión humana del autor.

1. El caso generado para SLA continuo esperaba 3.900 minutos de viernes a las 17:30 a lunes a las 08:30. La cuenta manual dio 63 horas y la prueba falló con 3.780 minutos observados. Se corrigió la expectativa a 63 × 60 porque el contrato exige tiempo continuo durante el fin de semana.
2. El primer cambio del detector asumió que el esquema del modelo incluía `is_duplicate`. La suite existente mostró dos casos que caían al fallback. Se revisó el esquema y se conservó la decisión derivada de los IDs válidos. El guard opera sobre esos IDs antes de construir la respuesta.
