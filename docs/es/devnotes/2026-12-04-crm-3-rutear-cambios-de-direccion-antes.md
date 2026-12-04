# Los cambios de dirección se pueden rutear antes de que se ejecuten

- **Fecha:** 2026-12-04
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-3 (Plane)
- **Tipo:** Funcionalidad
- **Componente:** Logística, Tareas programadas
- **Impacto:** Flujo de trabajo de logística

## 🎯 Resumen

Un cambio de dirección (`ScheduledTask`, categoría `AC`) dejaba sus productos con la dirección nueva **sin ruta y sin
orden** al ejecutarse, así que logística los ruteaba después en «Asignar suscripciones a rutas». Para la temporada de
playa (desde el 14/12/2026) logística quiere rutearlos con tiempo. `ScheduledTask` tiene ahora una `route` opcional; al
ejecutarse el cambio, sus productos quedan con esa ruta y el orden vacío (el orden no se puede saber antes). Una pantalla
nueva, Logística › «Rutear cambios de dirección», muestra los cambios pendientes con su fecha de inicio y la del próximo
cambio de esos mismos productos (la vuelta), y guarda las rutas que se escriben.

## ✨ Cambios

### 1. `ScheduledTask.route`

**Archivos:** `support/models.py`, `support/migrations/0046_scheduledtask_route.py`, `support/admin.py`

Un FK opcional a `logistics.Route`, `on_delete=SET_NULL`, también en el modelo histórico. Sólo lo usan los cambios de
dirección. `_execute` para `AC` ahora hace:

```python
sp.address = self.address
sp.route = self.route  # None salvo que se haya asignado antes
sp.order = None
```

Sin ruta no cambia nada: `self.route` es `None`, como era `sp.route` antes. El `RouteChange` con la ruta vieja se sigue
registrando. El admin suma `route` a `raw_id_fields`.

### 2. Qué cambios se pueden rutear

**Archivo:** `logistics/utils.py`

`pending_address_changes()` devuelve los cambios de dirección sin completar, con dirección (uno cuya dirección se borró
no se puede ejecutar) y con al menos un producto en papel (`type="S"`, no digital), con un `Exists` sobre la tabla
intermedia del M2M. Lo usan la pantalla y el contador de la diaria.

### 3. La pantalla

**Archivos:** `logistics/views.py`, `logistics/urls.py`, `logistics/templates/assign_routes_address_changes.html`,
`templates/components/sidebar_items/_logistics.html`

`assign_routes_address_changes` (`/logistics/assign_routes_address_changes/`, `login_required` como `assign_routes`):

- Por defecto muestra los cambios sin ruta; `?show=all` muestra también los que tienen, para corregirlos.
- Columnas: nombre, dirección nueva, ciudad, departamento, productos en papel, fecha de inicio (`execution_date`),
  próximo cambio y ruta.
- **Próximo cambio** (`_next_address_changes`): el primer `AC` pendiente del mismo contacto, en una fecha posterior,
  que comparte al menos un producto de suscripción. Una consulta para todos los contactos de la página, y el cruce en
  Python.
- Una ruta por cambio de dirección, para todos sus productos: la dirección nueva es una sola.

`_save_address_change_routes` guarda todo o nada:

- Cada fila manda `task-<id>` (la ruta) y `original-<id>` (la ruta al cargar la página). Sólo se guardan las filas cuyo
  valor cambió, así una pantalla abierta hace rato no deshace una ruta que otra persona asignó mientras tanto. Una fila
  vaciada saca la ruta.
- Errores: no es un número entero, una ruta que no existe, una ruta especial (`SPECIAL_ROUTES_FOR_SELLERS_LIST`) o un
  cambio que ya se ejecutó. Las rutas especiales se rechazan porque su incidencia de «no entregado» (CRM-1) corresponde
  al momento en que los productos se mudan: se asignan en «Asignar rutas» una vez ejecutado el cambio.
- Con cualquier error no se guarda nada y la pantalla vuelve con lo que se escribió.

El campo de ruta reutiliza el input `digits-only` y `digits_only.js` de CRM-2.

## 📁 Archivos modificados

- **`support/models.py`** — `ScheduledTask.route`; `_execute` la usa
- **`support/admin.py`** — `route` en `raw_id_fields`
- **`logistics/utils.py`** — `pending_address_changes`
- **`logistics/views.py`** — la vista, `_save_address_change_routes`, `_next_address_changes`
- **`logistics/urls.py`** — la URL
- **`templates/components/sidebar_items/_logistics.html`** — la entrada del menú
- **`locale/es/LC_MESSAGES/django.po`** — 15 entradas, agregadas a mano
- **`CHANGELOG.md`** — la entrada

## 📁 Archivos creados

- **`support/migrations/0046_scheduledtask_route.py`**
- **`logistics/templates/assign_routes_address_changes.html`**
- **`tests/test_address_change_routes.py`** — ejecución con y sin ruta, qué cambios se muestran, el próximo cambio,
  guardar, sacar, filas sin tocar, valores mal escritos y un cambio que ya se ejecutó

## 🧪 Pruebas manuales

1. **Camino feliz:**
   - Crear un cambio de dirección para la semana que viene en un contacto con productos en papel, y otro más adelante
     (la vuelta).
   - Abrir Logística › «Rutear cambios de dirección», escribir una ruta en el primero y apretar «Enviar».
   - **Verificar:** «Rutas actualizadas: 1»; la fila sale de la lista; con «Todos» muestra la ruta. La columna del
     próximo cambio muestra la fecha y la dirección de la vuelta.
   - Ejecutarlo desde el admin o con `run_scheduled_tasks` en su fecha. **Verificar:** los productos tienen la dirección
     nueva, esa ruta y el orden vacío.
2. **Ruta especial (caso borde):**
   - Escribir una ruta de `SPECIAL_ROUTES_FOR_SELLERS_LIST` en una fila y una válida en otra, y enviar.
   - **Verificar:** un error por la ruta especial y nada guardado, ni siquiera la fila válida.
3. **Sin ruta:**
   - Dejar que se ejecute un cambio sin ruta. **Verificar:** los productos quedan sin ruta, como antes.

## 📝 Notas de despliegue

- **Requiere migración** (`support.0046`, agrega una columna que admite nulos). Compilar las traducciones.
- Los cambios se ejecutan la noche anterior a su fecha de inicio (`run_scheduled_tasks` toma
  `execution_date <= hoy + 1`): las rutas de un cambio que empieza el 14 tienen que estar el 13.
- La rama está apilada sobre CRM-2 (que contiene a CRM-1): las tres salen juntas.

## 🎓 Decisiones de diseño

- **Una ruta por cambio, no por producto.** La ruta es geográfica y el cambio tiene una sola dirección. Por producto
  habría hecho falta un modelo intermedio en `subscription_products`.
- **Rutas especiales rechazadas, en vez de crear la incidencia al ejecutarse el cambio.** El motivo esperaría semanas
  en la tarea, y la incidencia la crearía un cron en vez de una persona.
- **`original-<id>` en vez de bloquear.** Logística puede tener la pantalla abierta un buen rato; sólo se guardan las
  filas que se tocaron.

---

- **Fecha:** 2026-12-04
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Rama:** crm-3-rutas-cambios-direccion
- **Tipo:** Funcionalidad
- **Módulos afectados:** support, logistics, templates, locale
