# ADR-006: Plataforma autohospedada para evaluación de agentes

- **Estado**: Aceptado
- **Fecha**: 2026-12-09
- **Autores**: José David Anacona

## 1. Contexto y problema

IncidentOps necesita comparar de forma reproducible las reglas y los agentes de LangGraph. La plataforma debe guardar decisiones, estrategias y justificaciones, permitir inspeccionar cada caso y mantener aislados el núcleo hexagonal y la base operativa. El almacenamiento de resultados debe funcionar localmente sin una cuenta externa de tracking. La inferencia con Gemini es una integración externa configurable.

## 2. Opciones consideradas

1. **MLflow 3 autohospedado**. Plataforma Apache 2.0 con la imagen `ghcr.io/mlflow/mlflow:v3.18.0`, un servicio con volumen SQLite junto a `db-eval`, y SDK unificado con `mlflow.genai.evaluate()`, `@scorer` y `make_judge` con `gemini:/`.
2. **LangSmith con openevals y agentevals**. Integración directa con LangChain. La guía distingue sus librerías locales de la plataforma gratuita en la nube y del autohospedaje Enterprise en Kubernetes.
3. **Arize Phoenix**. Plataforma de trazas y evaluación basada en OpenTelemetry. Según la guía, admite un contenedor y distribuye sus capacidades entre varios paquetes Python bajo Elastic License 2.0.
4. **Langfuse autohospedado**. Alternativa con núcleo MIT e interfaz completa. El despliegue Compose descrito en la guía incluye más servicios, entre ellos ClickHouse, Redis y almacenamiento de objetos.

- **MLflow 3 autohospedado**. Integra trazas, comparación y evaluación en un SDK. Requiere mantener un servicio local y su volumen.
- **LangSmith con openevals y agentevals**. Facilita evaluar agentes del ecosistema LangChain. El autohospedaje de la plataforma agrega costos y requisitos de infraestructura.
- **Arize Phoenix**. Ofrece trazas interoperables con poca infraestructura. Requiere integrar varios paquetes y revisar las condiciones de licencia.
- **Langfuse autohospedado**. Ofrece una interfaz completa y control local de los datos. Su despliegue consume más memoria y agrega más servicios que operar.

## 3. Decisión arquitectónica

Se adopta MLflow 3 local porque reúne evaluación y comparación en un único SDK y requiere menos servicios de tracking para este entorno de trabajo. El código en `evals/` usa los detectores y clasificadores existentes contra PostgreSQL de evaluación y registra resultados en MLflow. Los módulos de producción conservan sus dependencias y su configuración de base operativa. Ruff impide importar MLflow en dominio, aplicación y adaptadores de entrada.

```mermaid
flowchart LR
    subgraph Eval["Evaluación aislada"]
        Suite["evals/"]
        subgraph Profile["Compose · perfil eval"]
            EvalDB[("db-eval · PostgreSQL + pgvector")]
            Tracking["MLflow 3"]
            SQLite[("Volumen local SQLite y artefactos")]
            Tracking --> SQLite
        end
        Suite --> EvalDB
        Suite --> Tracking
    end
    subgraph Core["Aplicación hexagonal · src/"]
        In["REST / CLI / MCP"] --> App["Aplicación y puertos"]
        App --> Domain["Dominio"]
        Out["Adaptadores de salida"] --> App
    end
    IOB[("db · PostgreSQL operativo")]
    Suite --> Out
    In --> Runtime["Composición operativa"]
    Runtime --> IOB
    Suite --> Gemini["API externa de Gemini"]
```

## 4. Consecuencias y trade-offs

- **Favorables**. Los experimentos, métricas y trazas se pueden comparar localmente. El corpus de evaluación tiene su propia base y las pruebas offline usan dobles. El juez queda parametrizado.
- **Desfavorables**. Hay que mantener servicios y volúmenes locales. Las corridas en vivo dependen de la disponibilidad y cuota del proveedor Gemini. La calidad del juez puede variar por modelo y requiere contraste humano.
