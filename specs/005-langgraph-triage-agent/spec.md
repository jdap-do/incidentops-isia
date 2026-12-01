# Feature 005 · Triaje agéntico

El operador necesita una clasificación coherente para reportes nuevos y parafraseados, incluso durante la indisponibilidad de IA.

## Escenarios de aceptación

1. Dado un reporte de caída total del checkout sin «502» ni «urgente», cuando se clasifica, entonces devuelve P0, payments-gateway, Backend-Core y `langgraph_agent`.
2. Dado un historial con incidentes similares, cuando se clasifica un reporte, entonces devuelve hasta tres identificadores de referencia, incluidos incidentes resueltos pertinentes.
3. Dada una credencial ausente, un fallo del proveedor o una clasificación inválida, cuando se clasifica, entonces devuelve el resultado determinista y `heuristic_fallback`.
4. Dado un identificador o reporte vacío, cuando se solicita el triaje, entonces se rechaza antes de consultar el historial o el modelo.
5. Dado el mismo reporte y estado inicial, cuando se usa REST, CLI o MCP, entonces se comparte la clasificación. El alta expone `triage_strategy` y conserva sus campos anteriores.

## Regla de recuperación

Consultar hasta tres candidatos a partir de 0.45, con abiertos y resueltos. Si la consulta falla o está vacía, continuar con el reporte. El triaje expone `strategy` y `similar_incident_ids` como lista JSON. El respaldo mantiene las validaciones y resultados existentes.
