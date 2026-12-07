# Rutear cambios de dirección: cada producto con su ruta

- **Fecha:** 2026-12-07
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-3 (Plane)
- **Tipo:** Mejora
- **Componente:** Logística, Tareas programadas
- **Impacto:** Flujo de trabajo de logística
- **Sigue a:** [2026-12-04-crm-3-rutear-cambios-de-direccion-antes.md](2026-12-04-crm-3-rutear-cambios-de-direccion-antes.md)

## 🎯 Resumen

«Rutear cambios de dirección» asignaba una ruta por cambio de dirección (`ScheduledTask.route`) para todos sus
productos, porque la dirección nueva es una sola. Logística lo devolvió el mismo día que llegó a producción: productos
en la misma dirección pueden ir a rutas distintas (en prod, uno de los 13 cambios pendientes ya tenía sus productos en
dos rutas). La ruta pasa a cada producto del cambio, en la tabla intermedia del M2M, y la pantalla muestra una fila por
producto en papel, como «Asignar suscripciones a rutas».

## ✨ Cambios

### 1. `ScheduledTaskProduct`: el modelo intermedio, con la ruta

**Archivos:** `support/models.py`, `support/migrations/0048_scheduledtaskproduct_route.py`

`ScheduledTask.subscription_products` pasa a tener un modelo intermedio explícito, `ScheduledTaskProduct`, sobre la
tabla que Django ya había creado (`support_scheduledtask_subscription_products`). La migración sigue la documentación
de Django para «changing a ManyToManyField to use a through model»: un `SeparateDatabaseAndState` que sólo cambia el
estado, así que la tabla y sus filas no se tocan. Después:

- Se agrega `ScheduledTaskProduct.route` (FK a `logistics.Route`, `SET_NULL`, `related_name="+"`).
- Un `RunPython` copia cada `ScheduledTask.route` a los productos en papel de su cambio (`type="S"`, no digitales): las
  rutas ya asignadas en prod se conservan. Hacia atrás, el cambio se queda con la ruta de su primer producto.
- Se saca `ScheduledTask.route`, también del modelo histórico.

El FK a la tarea tiene `related_name="product_rows"`. `subscription_products.add()` sigue andando: la ruta admite nulos.
Las demás filas (pausas, productos digitales) quedan sin ruta.

### 2. La ejecución del cambio

**Archivo:** `support/models.py`

`_execute` para `AC` recorre las `product_rows`: cada producto toma la ruta de su fila o, si no tiene, la que tenía en
esa dirección (`previous_routes`, sólo para los productos sin ruta). En un mismo cambio puede haber un producto con ruta
escrita y otro que vuelve. `_issue_to_not_delivered` recibe las rutas escritas y pasa la incidencia a «No entregado»
si alguna es especial.

Antes, los productos digitales también tomaban `ScheduledTask.route` cuando el cambio tenía una; ahora no toman ninguna
(nadie los rutea en esta pantalla, y la señal `pre_save` de la diaria sigue forzando su ruta).

### 3. La pantalla

**Archivos:** `logistics/utils.py`, `logistics/views.py`, `logistics/templates/assign_routes_address_changes.html`

- `with_paper_products` trae las `product_rows` de los productos en papel (una consulta) y deja en cada producto
  `task_row` (su fila, con la ruta escrita) y `back_route`. `routed` ahora es: todos los productos en papel tienen ruta
  escrita o de vuelta. `unrouted_address_changes` ya no filtra por `route__isnull` en SQL: es todo en Python, para un
  puñado de cambios pendientes.
- Una fila por producto en papel. Las celdas del cambio (nombre, dirección, ciudad, departamento, inicio, próximo
  cambio, incidencia) tienen `rowspan` sobre sus productos. El listado sigue filtrando por cambio: un cambio sin rutear
  muestra todos sus productos.
- Los campos son `route-<id de tarea>-<id de producto>` y `original-<id de tarea>-<id de producto>`; el motivo sigue
  siendo uno por cambio, `reason-<id de tarea>`, en la columna de la incidencia, y aparece mientras algún producto del
  cambio tenga una ruta especial.
- El `tabindex` va producto por producto, calculado en la vista.

### 4. El guardado y la incidencia de ruta especial

**Archivo:** `logistics/views.py`

`_save_address_change_routes` guarda `ScheduledTaskProduct.route` fila por fila, todo o nada como antes. Sólo encuentra
filas de cambios pendientes y productos en papel: cualquier otra es «ya se ejecutó o no existe». Los mensajes de error
nombran el contacto y el producto.

La incidencia sigue siendo una por cambio: las filas especiales de un cambio se agrupan y `create_issue_for_special_route`
recibe sus `route_numbers`. La descripción automática lista producto y ruta («Diario martes 51»). Un cambio con la
incidencia abierta no recibe otra.

### 5. Admin

**Archivo:** `support/admin.py`

`ScheduledTaskAdmin` saca `route` de `raw_id_fields` y el `subscription_products` de sólo lectura, y suma un
`ScheduledTaskProductInline` con `raw_id_fields` en el producto y la ruta.

### 6. Traducciones

**Archivo:** `locale/es/LC_MESSAGES/django.po`

Los textos nuevos y cambiados, editados a mano (`makemessages` reescribe miles de referencias). También se saca una
entrada duplicada («Reason for the special route (optional)») que quedó al mergear CRM-1 y CRM-3 y hacía fallar
`msgfmt`.

## 📁 Archivos modificados

- **`support/models.py`** — `ScheduledTaskProduct`; se saca `ScheduledTask.route`; `_execute` y
  `_issue_to_not_delivered` por producto
- **`support/admin.py`** — el inline de productos
- **`logistics/utils.py`** — `with_paper_products`, `unrouted_address_changes`
- **`logistics/views.py`** — `_special_route_reason`, `_save_address_change_routes`, `assign_routes_address_changes`
- **`logistics/templates/assign_routes_address_changes.html`** — una fila por producto
- **`tests/test_address_change_routes.py`** — adaptados a la ruta por producto, y además: productos de un cambio en rutas
  distintas, una fila por producto en papel, un cambio con un producto sin ruta no está ruteado, un producto que vuelve
  al lado de uno con ruta escrita, un producto digital no se rutea acá, una incidencia para varias rutas especiales, una
  ruta especial en un producto pasa la incidencia a «No entregado»
- **`locale/es/LC_MESSAGES/django.po`**, **`CHANGELOG.md`**

## 📁 Archivos creados

- **`support/migrations/0048_scheduledtaskproduct_route.py`**

## 🧪 Pruebas manuales

1. **Rutas distintas:** un cambio de dirección con dos productos en papel. En la pantalla, escribir una ruta distinta en
   cada uno y enviar. **Verificar:** «Rutas actualizadas: 2»; con «Todos», cada producto muestra su ruta. Ejecutarlo:
   cada producto tiene la dirección nueva, su ruta y el orden vacío.
2. **A medias:** escribir la ruta de un solo producto. **Verificar:** el cambio sigue en «Sin ruta».
3. **Ruta especial en un producto:** **verificar** que aparece el motivo, que se crea una sola incidencia «Cambio de
   dirección con error» que nombra ese producto y que pasa a «No entregado» al ejecutarse el cambio.
4. **Migración:** antes de migrar, un cambio pendiente con ruta y productos en papel y digitales. **Verificar:** después
   de `migrate`, sus productos en papel tienen esa ruta y el digital ninguna.

## 📝 Notas de despliegue

- **Requiere migración** (`support.0048`): correr `migrate` enseguida después del merge. Hasta entonces la pantalla y
  el `run_scheduled_tasks` de la noche fallan, porque el código busca una columna que todavía no existe.
- Compilar las traducciones.

## 🎓 Decisiones de diseño

- **La ruta en la tabla intermedia, no en un modelo aparte.** Una ruta es de un producto *de un cambio*: si el producto
  sale del cambio, su ruta se va con él. Una tabla aparte podría quedarse con rutas de productos que ya no están en el
  cambio.
- **Siempre una fila por producto,** y no una fila por cambio que se pueda abrir: logística pidió lo más sencillo, y es
  la misma disposición que «Asignar suscripciones a rutas».
- **Una incidencia por cambio,** como antes: la incidencia es sobre la dirección nueva, que sigue siendo una.
