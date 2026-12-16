# AGENTS.md más liviano: el detalle de tests y de UI pasa a docs

- **Fecha:** 2026-12-14
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-51 (Plane)
- **Tipo de cambio:** Refactor
- **Componente:** Documentación para agentes de código
- **Impacto:** Consumo de tokens de las sesiones de agentes; no cambia la aplicación

## 🎯 Resumen

`AGENTS.md` se envía con cada pedido de cada sesión de un agente de código, así que su tamaño se paga en cada mensaje.
Con 11,7 KB (unos 2.900 tokens) incluía detalle que sólo importa para algunas tareas: qué arma cada factory de tests,
las convenciones de AdminLTE y los bloques de templates para paquetes de customización. Ese detalle pasa a `docs/en/` y
`AGENTS.md` conserva todas las reglas en forma breve, indicando qué documento leer antes de la tarea que lo necesita.
Baja a 6,3 KB. Sigue a CRM-50, que hizo lo mismo en `utopia-crm-ladiaria`.

## ✨ Cambios

### 1. El detalle de tests pasa al documento de testing

**Archivo:** `docs/en/testing.md`

Nueva sección «Writing tests» con «Fixtures first», la regla de fixtures y factories, la tabla de factories y
`TEST_CONTACT_ID_SECURE_LIMIT`, movidas tal cual. `AGENTS.md` conserva las reglas y los nombres de las factories.

### 2. Guía de UI en su propio documento

**Archivo:** `docs/en/ui.md`

Las convenciones de AdminLTE, el orden de bloques de los templates, la regla de breadcrumbs y los bloques de templates
que completa un paquete de customización (pestañas y acciones de la ficha de contacto, secciones de la tarjeta de
suscripción, acciones de la consola de vendedores), movidos tal cual.

### 3. AGENTS.md compacto

**Archivo:** `AGENTS.md`

Las mismas secciones y reglas, más cortas, con una lista «Detail on demand». No se eliminó nada.

## 📁 Archivos Modificados

- **`AGENTS.md`** — Reglas en forma breve, con referencias a los documentos de detalle
- **`docs/en/testing.md`** — Nueva sección «Writing tests»

## 📁 Archivos Creados

- **`docs/en/ui.md`** — Guía de UI y templates para agentes y desarrolladores

## 🧪 Pruebas Manuales

1. **Un agente escribe un test:**
   - Iniciar una sesión en `utopia-crm` y pedir un test nuevo
   - **Verificar:** el agente lee `docs/en/testing.md` y usa fixtures para el catálogo y factories para el caso

2. **Un agente extiende un template del base desde un paquete:**
   - Pedir un botón nuevo en la ficha de contacto desde un paquete de customización
   - **Verificar:** el agente lee `docs/en/ui.md` y completa `extra_actions` en lugar de copiar el bloque `content`

## 📝 Notas de Despliegue

- No se requieren migraciones de base de datos
- Sólo documentación

---

- **Fecha:** 2026-12-14
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-51-agents-md-liviano
- **Tipo de cambio:** Refactor
- **Módulos afectados:** Documentación
