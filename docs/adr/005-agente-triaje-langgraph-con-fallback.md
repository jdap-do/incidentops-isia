# ADR-005: Triaje agéntico detrás de un puerto con respaldo determinista

- **Estado**: Aceptado
- **Fecha**: 2026-12-01
- **Autores**: José David Anacona
- **Reemplaza a**: Parcialmente la restricción de triaje exclusivamente determinista de `docs/constitution.md` y ADR-003. El motor anterior se conserva como referencia y respaldo.

## 1. Contexto y problema

Las reglas pueden subestimar un reporte parafraseado como INC-3102, dar peso indebido a expresiones como «hoy» y pasar por alto descripciones de acceso a datos entre empresas. El flujo de registro y triaje debe seguir disponible si falla el proveedor o se agota la cuota.

## 2. Opciones consideradas

1. **Clasificador de IA dentro del dominio**. Incorpora el razonamiento con contexto en el punto de clasificación existente.
2. **Puerto de clasificación con LangGraph y respaldo de reglas**. Introduce un adaptador de salida que consulta el historial e inyecta el clasificador en los casos de uso compartidos.

- **Clasificador de IA dentro del dominio**. Reduce el cableado. Introduce dependencias de red y SDKs en el dominio y dificulta las pruebas deterministas.
- **Puerto de clasificación con LangGraph y respaldo de reglas**. Permite sustituir el clasificador y conservar el respaldo sin red. Añade composición, latencia y pruebas de las rutas de degradación.

## 3. Decisión arquitectónica

Se adopta el puerto `TriageClassifierPort`. El adaptador LangGraph consulta `IncidentSemanticSearchPort` y usa `RuleBasedTriageClassifier` cuando falla el razonamiento. El dominio mantiene `classify_incident_report` puro. Se descarta el clasificador de IA dentro del dominio porque acoplaría las reglas a un proveedor externo y dificultaría verificar el respaldo sin red.

```mermaid
flowchart LR
    In["REST / CLI / MCP"] --> App["IncidentService"]
    App --> Port["TriageClassifierPort"]
    Agent["LangGraphTriageAgent"] --> Port
    Agent --> Store["IncidentSemanticSearchPort"]
    Pg["PgVectorIncidentSemanticStore"] --> Store
    Agent --> Fallback["RuleBasedTriageClassifier"]
    Fallback --> Dom["classify_incident_report"]
```

## 4. Consecuencias y trade-offs

- **Favorables**. Las tres interfaces comparten resultados y la operación puede continuar sin Gemini. Los dobles permiten pruebas sin red.
- **Desfavorables**. La recuperación y el razonamiento añaden latencia, coste y variabilidad. La calidad depende de la cobertura y pertinencia del historial.
