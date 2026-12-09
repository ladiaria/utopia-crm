# Pestaña «Tareas» de la ficha: cada pausa en una fila, cambios de dirección con dirección y rutas

- **Fecha:** 2026-12-08
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-4 (Plane)
- **Tipo:** Mejora de UX
- **Componente:** Support (ficha del contacto)
- **Impacto:** Experiencia de usuario

## 🎯 Resumen

La pestaña «Tareas» de la ficha mostraba cada `ScheduledTask` como una fila: categoría, fecha de emisión, fecha de
ejecución, `True`/`False` en completado, un botón «Tarea vinculada» y un botón «Ver», los dos al admin. No decía qué
hace la tarea, y una pausa aparecía como dos filas sin relación (comienzo y fin), ordenadas por una fecha de emisión que
es la misma en las dos. Ahora cada pausa es una fila con sus dos fechas, qué frena y su estado; una mitad suelta queda
marcada; los cambios de dirección muestran la dirección nueva y la ruta que va a tener cada producto. Es sólo
presentación: no cambia cómo se ejecutan las tareas. Cancelar una pausa entera, evitar mitades sueltas y el corrimiento
de la facturación de las pausas totales pasaron a CRM-20.

## ✨ Cambios

### 1. Filas armadas a partir de las tareas

**Archivo:** `support/services/scheduled_task_rows.py`

`scheduled_task_rows(contact)` devuelve una lista de `ScheduledTaskRow`:

- **Pausas** (`PD`/`PA` total, `PS`/`PE` parcial): el fin apunta al comienzo por `ScheduledTask.ends`, así que cada
  comienzo se empareja con el fin cuyo `ends_id` es su id. Un fin cuyo comienzo se borró (o que apunta a una tarea de
  otro contacto) queda como fila propia. `missing_start` / `missing_end` las marcan.
- **Estado:** `done` cuando el fin se ejecutó, `ongoing` cuando sólo se ejecutó el comienzo, `pending` si no. Los
  cambios de dirección son `pending` o `done`.
- **Qué frena:** `product_names` son todos los productos de la suscripción en una pausa total, y los elegidos en una
  parcial, ordenados por día de la semana.
- **Cambios de dirección:** `products_by_route` agrupa los productos por la ruta asignada de antemano (CRM-3), las rutas
  por número y «sin ruta» al final.
- **Orden:** primero las en curso, después las pendientes (la más próxima primero), después las terminadas (la más
  reciente primero).

Todo se trae en una cantidad fija de consultas: `select_related` para la dirección (con departamento, país y ciudad) y
la suscripción, y `Prefetch` para las filas de productos y los productos de la suscripción.

### 2. La pestaña

**Archivos:** `support/templates/contact_detail/tabs/_tasks.html`, `support/views/contacts.py`,
`support/templates/contact_detail/detail.html`

Columnas: Tipo (con «Cargada el …»), Fechas, Detalles, Estado y los botones al admin («Ver» en un cambio de dirección,
«Comienzo» / «Fin» en una pausa).

- Las fechas de una pausa dicen «Deja de recibir el 10/12/2026 / Vuelve a recibir el 20/12/2026». Las tareas se
  ejecutan la noche anterior a su fecha (`run_scheduled_tasks` toma `execution_date <= mañana`), así que las dos fechas
  son días con el estado nuevo: el primero sin el diario y el primero con el diario de nuevo.
- Si falta una mitad, en lugar de la fecha aparece una etiqueta: «Sin fin programado» (en rojo, con un tooltip que dice
  que nada la va a reactivar) o «Sin comienzo».
- El estado es una etiqueta: Programada / En curso / Terminada en las pausas, Pendiente / Ejecutada en los cambios de
  dirección. Usan `context` en `{% trans %}` porque en español hace falta el femenino y los msgid que ya existían están
  en masculino.
- La vista pasa `scheduled_task_rows` en lugar de `all_scheduled_tasks`. El número de la solapa cuenta filas
  (`scheduled_task_rows|length`) en vez de `contact.get_total_scheduledtask_count`, para que coincida con la tabla.

## 📁 Archivos modificados

- **`support/views/contacts.py`** — `scheduled_task_rows` en el contexto en lugar de `all_scheduled_tasks`
- **`support/templates/contact_detail/tabs/_tasks.html`** — reescrita sobre las filas
- **`support/templates/contact_detail/detail.html`** — el número de la solapa cuenta filas
- **`locale/es/LC_MESSAGES/django.po`** — los textos nuevos
- **`CHANGELOG.md`**

## 📁 Archivos creados

- **`support/services/scheduled_task_rows.py`** — empareja las pausas y arma las filas
- **`tests/test_scheduled_task_rows.py`** — emparejamiento, estados, mitades sueltas, rutas de los cambios de
  dirección, orden, cantidad fija de consultas y la pestaña renderizada

## 📚 Detalles técnicos

- La plantilla ya no usa `Contact.get_total_scheduledtask_count`; el método queda, porque borrarlo está fuera del
  alcance.
- Sobre una copia de producción, la ficha hace un poco menos de consultas que antes (592 contra 605 en un contacto con
  79 filas): la plantilla vieja leía `task.ends` en cada fila y contaba las tareas en una consulta aparte.
- Los datos existentes tienen mitades sueltas (en el dump del 17/11: 18 comienzos de pausa total y 10 de parcial sin su
  fin, y 11 fines de total y 4 de parcial sin su comienzo). Se muestran marcadas, no se arreglan: eso es CRM-20.

## 🧪 Pruebas manuales

1. **Pausa total:** en un contacto, «Pausa total» del 10 al 20. **Verificar:** una fila «Pausa total», «Deja de recibir
   el 10/…», «Vuelve a recibir el 20/…», la suscripción y sus productos, estado «Programada», y que el número de la
   solapa la cuente una sola vez.
2. **Cambio de dirección con rutas:** programar un cambio de dirección y asignarle ruta a uno de sus productos en
   Logística › «Rutear cambios de dirección». **Verificar:** la fila muestra la dirección nueva, ese producto bajo su
   ruta y el resto bajo «Sin ruta».
3. **Mitad suelta:** borrar en el admin el fin de una pausa. **Verificar:** la fila sigue, con «Sin fin programado» en
   rojo en lugar de la segunda fecha. Borrar en cambio el comienzo de otra: **verificar** «Sin comienzo».

## 📝 Notas de despliegue

- No requiere migraciones.
- Compilar las traducciones.

## 🚀 Mejoras futuras

- CRM-20: cancelar una pausa entera desde la ficha (deshaciendo el corrimiento de la facturación), impedir que se borre
  una sola mitad y arreglar las mitades sueltas en producción.

---

- **Fecha:** 2026-12-08
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Rama:** crm-4-tareas-programadas-ficha
- **Tipo:** Mejora de UX
- **Módulos afectados:** Support
