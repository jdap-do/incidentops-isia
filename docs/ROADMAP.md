# Hoja de ruta IncidentOps

| Hito | Nombre | Objetivo de negocio | Alcance previsto |
| :--- | :--- | :--- | :--- |
| H001 | Triaje multiinterfaz | Ofrecer una primera lectura operativa de cada reporte antes de registrar incidentes. | Clasificar y enrutar reportes recibidos desde web y terminal, mostrando el resultado sin guardarlos. |
| H002 | Resumen de incidentes activos | Dar visibilidad precisa de la operación en curso para priorizar la atención. | Consultar incidentes en curso y sus incumplimientos de SLA, con filtro por componente desde web y terminal. |
| H003 | Ciclo de vida, duplicados y SLA | Formalizar la gestión del incidente desde su registro hasta la evaluación de compromisos. | Registrar incidentes, alertar sobre posibles duplicados abiertos y evaluar el SLA en un instante de referencia. |
| H004 | Persistencia relacional y contenedores | Garantizar una ejecución reproducible y confiable del servicio. | Operar con una base de datos dedicada y verificar su conectividad como parte de la puesta en marcha. |
| H005 | Triaje Agéntico con Respaldo Determinista | Entender reportes parafraseados sin perder disponibilidad. | Clasificar severidad, componente, equipo y correlación con contexto histórico y respaldo automático en REST, CLI y MCP. |
| H006 | Evaluación Sistemática de Agentes (Graders & Evals) | Comparar clasificadores por reglas y agentes LangGraph de forma reproducible. | Medir exactitud, contrato y calidad de justificación en MLflow autohospedado, con evaluación aislada y auditoría humana del juez. |
| H007 | Endurecimiento de seguridad en adaptadores y quality gates | Proteger las decisiones agénticas y las fronteras de acceso. | Controles V1–V4 en adaptadores, trazabilidad opt-in y comprobaciones de seguridad y calidad. |
