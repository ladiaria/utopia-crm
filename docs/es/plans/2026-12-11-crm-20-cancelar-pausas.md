# CRM-20 — Pausas: cancelarlas o acortarlas desde la ficha, sin mitades sueltas

**Repos:** `utopia-crm` (app `support`) y `utopia-crm-ladiaria` (código muerto)
**Tarea:** Plane `CRM-20` (rama `crm-20-cancelar-pausas` en los dos repos)
**Sale de:** `CRM-4` (cómo se ven las tareas programadas en la ficha)
**Pedido:** Tanya, 2026-12-08; respuesta de Martín, 2026-12-09

## Resumen

Una pausa son dos tareas programadas: el inicio (PD total, PS parcial) y el fin (PA, PE), que apunta al inicio por
`ScheduledTask.ends`. Hoy la única forma de cancelarla es borrar las tareas en el admin, de a una: borrar una mitad deja
la otra suelta, y la pausa total deja la próxima facturación corrida aunque la pausa ya no exista.

Este ticket es la **etapa 1**: modificar una pausa desde la ficha y que no queden mitades sueltas. El cambio en cómo se
factura una pausa (descuento por días en vez de correr la facturación) es la **etapa 2**, a la espera de Martín.

## Lo que dijo Martín (2026-12-09)

1. Cancelar un inicio de pausa elimina también su fin.
2. Cancelar un fin anticipadamente es adelantar la fecha de fin de la pausa.
3. Explorar el prorrateo en lugar de correr la facturación → etapa 2. El 11/12 se le preguntó por las suscripciones de
   varios meses, el precio por día y un ejemplo de pausa larga.

No contestó qué hacer con las pausas sueltas que ya hay en producción: queda para la etapa 2.

## Situación actual

| Qué | Dónde | Detalle |
| --- | --- | --- |
| La pausa total corre la facturación al cargarse | `support/views/scheduled_tasks.py`, `new_scheduled_task_total_pause` | Suma a `next_billing` los días entre inicio y fin. Verificado en la base local: 165 de las 170 pausas totales de 2026 lo hicieron; las otras 5 tienen la fecha retocada a mano. |
| La pausa parcial no toca la facturación | `new_scheduled_task_partial_pause` (base) | Los productos pausados quedan `active=False`; si la facturación cae dentro de la pausa, `product_summary(with_pauses=True)` no los factura en todo el período. |
| Vista de pausa parcial de la diaria, muerta | `utopia_crm_ladiaria/views/__init__.py`, `ladiaria_scheduled_task_partial_pause` | Cargaba un saldo a favor, pero su URL (`support/new_scheduled_task_partial_pause/`) no es la del base (`support/new_scheduled_task/partial_pause/`) y `{% url %}` resuelve a la del base: nadie llega. Se borra. |
| Mitades sueltas | `ScheduledTask.ends`, `on_delete=SET_NULL` | Borrar el inicio deja el fin apuntando a nada; borrar el fin deja la suscripción o los productos apagados para siempre. |
| Código muerto | `ScheduledTask._execute` | Corre la facturación al ejecutar un PD con `ends`, pero el inicio nunca tiene `ends`. Se borra. |

## Qué se hace

### Servicio `support/services/pauses.py`

- `cancel_pause(start)`: sólo si el inicio no se ejecutó. Borra fin e inicio. En la pausa total le devuelve a
  `next_billing` los días que la pausa le había sumado (los del fin menos los del inicio).
- `change_pause_end(start, new_date)`: adelanta el fin. La fecha nueva tiene que ser posterior al inicio, no anterior a
  hoy y anterior al fin de ahora. En la pausa total resta de `next_billing` los días que se acortó. Si el inicio ya se
  ejecutó y la fecha nueva es hoy, ejecuta el fin en el momento (la suscripción o los productos vuelven a estar activos).
- Los dos dejan una actividad en el contacto y devuelven la `next_billing` anterior y la nueva, para mostrarla.
- Las pausas sueltas (sin inicio o sin fin) no se tocan acá: no se sabe cuánto corrieron la facturación (etapa 2).

### Vista y pantalla

- `support/pause/<start_id>/edit/` (`edit_pause`): página con el resumen de la pausa y dos acciones, «Terminar antes»
  (fecha) y «Cancelar la pausa» (sólo si no empezó). Confirma por POST. Antes de confirmar dice cómo queda la próxima
  facturación.
- Permiso: `support.change_scheduledtask` (Support, Finances, Managers, Admins en producción). Sin permiso nuevo.
- En la pestaña «Tareas programadas» de la ficha, botón «Modificar» en las pausas con inicio y fin que no terminaron.

### Que no queden mitades sueltas

- `ScheduledTask.ends` pasa a `on_delete=CASCADE`: borrar el inicio se lleva el fin. Migración en `support`.
- Admin: no se puede borrar una mitad de una pausa que tiene su otra mitad (ni desde la ficha de la tarea ni con la
  acción de borrar seleccionadas). Las sueltas sí, para poder limpiarlas.

### utopia-crm-ladiaria

- Borrar `ladiaria_scheduled_task_partial_pause`, su URL y su import. CHANGELOG y devnote.

## Tests (`tests/test_pauses.py`)

- Cancelar una pausa total pendiente: se borran las dos tareas y `next_billing` vuelve a la fecha de antes.
- Cancelar una parcial pendiente: se borran las dos, `next_billing` no cambia.
- No se cancela una pausa empezada ni una terminada.
- Terminar antes una total en curso, hoy: la suscripción queda activa, `next_billing` resta los días.
- Terminar antes una pendiente, a una fecha futura: cambia la fecha del fin, no ejecuta nada.
- Fechas inválidas: antes del inicio, antes de hoy, igual o posterior al fin actual.
- Borrar el inicio se lleva el fin (CASCADE).
- Admin: no deja borrar una mitad con pareja; sí una suelta.
- Vista: sin permiso, 403; con permiso, el GET muestra el resumen y el POST hace la acción.

## Al cerrar

- [ ] Wiki `areas/crm`: regla «cancelar o acortar una pausa total corrige la próxima facturación» y el cuidado de no
      borrar tareas de pausa en el admin.
- [ ] Changelog del base (y del paquete de la diaria por la vista borrada).
- [ ] CRM-20 a «En CRMTEST» con casos de prueba para el call center.
