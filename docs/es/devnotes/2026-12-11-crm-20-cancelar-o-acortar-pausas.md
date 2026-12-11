# Pausas: cancelarlas o terminarlas antes desde la ficha, sin dejar mitades sueltas

- **Fecha:** 2026-12-11
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-20 (Plane)
- **Tipo:** Mejora y corrección
- **Componente:** Support (tareas programadas)
- **Impacto:** Call center, Facturación

## 🎯 Resumen

Una pausa son dos tareas programadas: el inicio (`PD` total, `PS` parcial) y el fin (`PA`, `PE`), que apunta al inicio
por `ScheduledTask.ends`. Al cargar una pausa total, `new_scheduled_task_total_pause` corre la `next_billing` de la
suscripción los días que dura la pausa; la parcial no toca la facturación.

Hasta ahora la única forma de cancelar una pausa era borrar sus tareas en el admin, de a una. Borrar una mitad dejaba la
otra suelta (`ends` era `SET_NULL`): un inicio sin fin deja la suscripción o sus productos apagados para siempre. Y una
pausa total cancelada dejaba la facturación corrida igual.

Martín contestó el 2026-12-09: cancelar el inicio de una pausa borra también su fin, y cancelar un fin antes de tiempo
es adelantar la fecha de fin. Facturar con un descuento por días en vez de correr la facturación queda para una segunda
etapa, a la espera de sus respuestas.

## ✨ Cambios

### 1. Servicio

**Archivo nuevo:** `support/services/pauses.py`

- `get_pause(start)`: la `Pause` (inicio y fin) que empieza con `start`. `PauseError` si no es un inicio de pausa o no
  tiene un único fin: las mitades sueltas no se tocan acá, porque no se sabe cuánto corrieron la facturación.
- `cancel_pause(pause, user)`: sólo si el inicio no se ejecutó. Borra el inicio, que se lleva el fin. En la pausa total
  le resta a `next_billing` los días entre inicio y fin.
- `change_pause_end(pause, new_date, user)`: el fin nuevo tiene que ser posterior al inicio, de hoy en adelante y
  anterior al de ahora. En la pausa total le resta a `next_billing` los días que la pausa deja de durar. Si la pausa ya
  empezó y el fin nuevo es hoy, el fin se ejecuta en el momento (vuelven a estar activos la suscripción o sus
  productos). El fin se recarga antes de ejecutarlo, para que `execute()` no guarde la suscripción como estaba antes de
  mover la facturación.
- `preview_cancel` / `preview_change_end`: lo que haría cada uno con `next_billing`, sin hacerlo.
- Las dos acciones dejan una actividad interna en el contacto, con las fechas y el cambio de facturación.
- `is_paired_pause_half(task)`: verdadero para un inicio o un fin que tiene su otra mitad.

### 2. Pantalla

**Archivos:** `support/views/scheduled_tasks.py` (`edit_pause`), `support/urls.py`, `support/templates/edit_pause.html`,
`support/templates/contact_detail/tabs/_tasks.html`

- `support/pause/<start_id>/edit/`: resumen de la pausa y la próxima facturación de su suscripción, «Terminar la pausa
  antes» (una fecha entre el primer día posible y el día anterior al fin de ahora) y, si no empezó, «Cancelar la pausa»
  con la fecha a la que vuelve la próxima facturación. Las dos confirman por POST.
- Pide `support.change_scheduledtask`: en producción, Support, Finances, Managers y Admins. Sin permiso nuevo.
- En la pestaña «Tareas programadas» de la ficha aparece **Modificar** en las pausas con sus dos mitades que no
  terminaron.

### 3. Sin mitades sueltas

**Archivos:** `support/models.py`, `support/migrations/0050_scheduledtask_ends_cascade.py`, `support/admin.py`

- `ScheduledTask.ends` pasa a `CASCADE`: borrar el inicio se lleva el fin.
- Admin: una mitad que tiene su otra mitad no se puede borrar, ni desde su página (`has_delete_permission`) ni con
  «borrar seleccionados» (`get_deleted_objects` la agrega a los permisos que faltan, y eso frena el borrado). Las mitades
  sueltas se pueden seguir borrando, para limpiarlas.
- Se sacó código muerto de `ScheduledTask._execute`: corría la facturación al ejecutar un `PD` con `ends`, pero un inicio
  nunca tiene `ends`.

### 4. Traducciones y tests

- `locale/es/LC_MESSAGES/django.po`: las cadenas nuevas, en voseo.
- `tests/test_pauses.py`: cancelar una pausa total pendiente (la facturación vuelve) y una parcial (no cambia); una
  pausa empezada no se cancela; un inicio suelto no es una pausa; terminar hoy una total en curso (reactivada, la
  facturación vuelve) y una parcial (productos reactivados); acortar una pendiente; fechas inválidas; una pausa
  terminada; el borrado en cascada; el admin con mitades con pareja y sueltas; la vista (403 sin permiso, GET, POST de
  cancelar, fecha inválida, enlace desde la ficha).
- `tests/test_scheduled_task_rows.py`: el fin suelto ahora se arma como los que quedaron antes de este cambio (`ends` en
  null). La suscripción se crea normal: la factory sorteaba el tipo, y una afiliada sin principal rompía la ficha una de
  cada tantas corridas.

## 📁 Archivos

- `support/services/pauses.py` (nuevo)
- `support/views/scheduled_tasks.py`, `support/views/__init__.py`, `support/urls.py`
- `support/templates/edit_pause.html` (nuevo), `support/templates/contact_detail/tabs/_tasks.html`
- `support/models.py`, `support/migrations/0050_scheduledtask_ends_cascade.py`, `support/admin.py`
- `support/services/scheduled_task_rows.py` (docstring)
- `locale/es/LC_MESSAGES/django.po`
- `tests/test_pauses.py` (nuevo), `tests/test_scheduled_task_rows.py`
- `docs/es/plans/2026-12-11-crm-20-cancelar-pausas.md`

## 🧪 Prueba manual

En un contacto con una suscripción activa, cargá una pausa total que empiece en unos días. En la pestaña «Tareas
programadas», tocá **Modificar**: cancelala y fijate que se borraron las dos tareas y que la próxima facturación volvió.
Cargá otra que empiece hoy, ejecutala y terminala antes, hoy: la suscripción vuelve a estar activa y la próxima
facturación se adelantó.

## 📝 Despliegue

- Requiere migración (`support.0050`, sólo cambia el `on_delete`: no toca datos).
- Compilar las traducciones.
- Las mitades sueltas que ya hay en producción no se tocan: qué hacer con ellas queda pendiente (etapa 2).
