# ADR-007 · Guardrails y controles en adaptadores

- **Estado**: Propuesto
- **Fecha**: 2026-12-12
- **Autores**: Proyecto IncidentOps

## 1. Contexto y problema

IncidentOps procesa reportes y recupera historial para alimentar los agentes. También ofrece una API HTTP y un servidor MCP. Las entradas externas y las decisiones del modelo requieren controles acordes con cada frontera.

## 2. Opciones consideradas

1. **Controles locales en adaptadores**. Permiten aplicar el contrato de cada canal y probarlo sin red. Requieren pruebas de regresión de casos legítimos.
2. **Proxy o modelo guardia externo**. Centraliza la revisión de mensajes, con coste operativo y dependencia de otro servicio.
3. **Validaciones en el dominio**. Centralizan las decisiones, pero mezclan protocolos, prompts y reglas de negocio.

## 3. Decisión arquitectónica

Aplicar la primera opción. Los adaptadores outbound delimitan el texto externo y verifican las decisiones del agente. Los adaptadores inbound aplican las restricciones de acceso y de entrada propias del protocolo. Las reglas de negocio existentes siguen disponibles como respaldo determinista.

## 4. Consecuencias y trade-offs

- **Favorables**. La seguridad de las fronteras se verifica con pruebas aisladas. El dominio conserva su independencia de SDK y protocolos.
- **Desfavorables**. Las reglas de detección pueden producir falsos positivos y requieren calibración. Los metadatos de trazabilidad requieren habilitación explícita y un destino controlado.
