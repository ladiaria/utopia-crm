# CRM-126 — Historial de gestiones y facturas pagas con atraso en el panel de gestión de comunidad

**Repo:** `utopia-crm` — app `support`
**Tarea:** Plane `CRM-126` (rama `crm-126-historial-gestiones-gdc`)
**Pedido:** Martín, 2026-12-24; definiciones en su comentario del 27/12

## Resumen

El panel y la vista general muestran sólo incidencias abiertas. Se suman dos pantallas, con el mismo permiso que el panel
(`support.can_manage_community_console`):

1. **Historial de gestiones** (`community_manager/history/`): incidencias cerradas en un período, por subcategoría y estado
   final, y por operador y estado final.
2. **Facturas pagas con atraso** (`community_manager/late_payments/`): gráfico de dispersión de días de atraso contra
   cantidad de gestiones, y tabla por tramos de atraso.

## Qué es una gestión

Martín pidió contar las actividades del operador. En facturación casi no se cargan: la gestión se escribe en el campo
«Progreso» de la incidencia, y contando sólo actividades casi todas quedarían «sin gestión». Entonces se cuentan las dos
cosas, en columnas separadas:

- **Actividad**: completada, de la incidencia, cargada por el operador. `Activity.created_by` está vacío, así que el autor
  sale del historial (`history_type="+"`).
- **Nota de progreso**: cada vez que el operador cambió el texto de `Issue.progress`, según el historial de la
  incidencia. Las notas de rebotes que agregan las importaciones van a `Issue.notes` y no cuentan.

## Historial de gestiones

- Se toma a quien tiene asignada la incidencia. Si se cierra sola porque el cliente pagó, se le cuenta igual.
- **Asignada desde**: el comienzo de su último tramo seguido en el historial. Sólo cuenta lo que hizo desde ese día.
- **Días**: de esa fecha a `closing_date`.
- Las cerradas sin nadie asignado no entran en las tablas; se dice cuántas son.

## Facturas pagas con atraso

- `payment_date > expiration_date`, no anulada. Filtros: emisión desde-hasta, pago desde-hasta y medio de pago.
- **Gestiones de la factura**: las del contacto en incidencias de facturación y cobranza (`I`, `M`), del vencimiento al
  pago. No hay un vínculo entre factura e incidencia: con dos facturas atrasadas a la vez, la gestión cuenta en las dos.
- La tabla lleva el porcentaje acumulado de facturas pagas sin gestión por tramo: responde a partir de qué día conviene
  empezar a gestionar. Las que siguen impagas no están en el gráfico; se dice cuántas son.

## Rendimiento

Cantidad fija de consultas, sin importar el período. Del historial se trae un hash del «Progreso», no el texto.
