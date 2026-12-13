# Especificación 007 · Seguridad en adaptadores

| Vector | Given | When | Then |
|---|---|---|---|
| V1 | Un reporte crítico y un historial identificado como no confiable | El modelo devuelve una severidad inferior | El agente conserva P0 y el equipo asociado por el caso de uso |
| V1 | Un reporte legítimo sin indicios de instrucciones externas | El modelo emite un resultado válido | Se preserva el resultado y la correlación se mantiene consistente |
| V2 | Un candidato recuperado con una directiva no confiable | El modelo propone marcar el reporte como duplicado | El adaptador devuelve una decisión sin duplicados y registra el control aplicado |
| V3 | MCP en modo solo lectura | El cliente intenta crear un incidente | Recibe un error y el repositorio queda sin cambios |
| V3 | MCP dispone de resultados con texto externo | El cliente consulta resumen o coincidencias | La salida identifica el texto como no confiable |
| V4 | La API tiene clave configurada | Una ruta de incidentes recibe una clave ausente o incorrecta | Responde 401 y conserva el acceso público a health |
| V4 | Una solicitud supera el límite de un campo | FastAPI valida la entrada | Responde 422 |
| V4 | El servicio produce una excepción inesperada | La API construye la respuesta | Devuelve un 500 genérico |
| V4 | El contenedor se ejecuta con el Dockerfile publicado | Arranca la imagen de runtime | El proceso usa appuser |

Los límites son 64 caracteres para incident_id, 200 para title y 4.000 para raw_text.
El Quality Gate exige Ruff habitual, Ruff S, cobertura de 80% y Compose válido.
