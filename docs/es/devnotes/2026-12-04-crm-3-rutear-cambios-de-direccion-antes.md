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

Después de la prueba de Martín en CRMTEST (07/12) se sumaron dos cosas:

- **Ruta especial:** en esta pantalla crea una incidencia de Servicio «Cambio de dirección con error» (no «No
  entregado», porque el contacto todavía no recibe en esa dirección), con motivo opcional. Si sigue abierta cuando el
  cambio se ejecuta, pasa a «No entregado»; si ya la resolvieron, queda como está.
- **Vueltas:** un cambio sin ruta devuelve cada producto a la ruta que tenía en esa dirección. Esos cambios ya cuentan
  como ruteados.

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

El `RouteChange` con la ruta vieja se sigue registrando. El admin suma `route` a `raw_id_fields`. Sin ruta, el producto
vuelve a la ruta que tenía en esa dirección (punto 5), o queda sin ruta como antes.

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
- Errores: no es un número entero, una ruta que no existe o un cambio que ya se ejecutó.
- Con cualquier error no se guarda nada y la pantalla vuelve con lo que se escribió.

El campo de ruta reutiliza el input `digits-only` y `digits_only.js` de CRM-2.

### 4. Ruta especial: «Cambio de dirección con error»

**Archivos:** `settings.py`, `support/models.py`, `support/migrations/0047_scheduledtask_issue.py`, `logistics/utils.py`,
`logistics/views.py`

- Setting nuevo, `ISSUE_SUBCATEGORY_ADDRESS_CHANGE_ERROR` (por defecto `address-change-error`): la subcategoría de
  Servicio de la incidencia.
- `create_issue_for_special_route` acepta `subcategory_slug` y `address`; sin ellos hace lo de siempre (CRM-1).
- Al guardar una ruta especial, `_save_address_change_routes` crea la incidencia con `address` = la dirección nueva y la
  guarda en `ScheduledTask.issue` (FK nuevo, `SET_NULL`, `related_name="+"`). Las notas empiezan con una descripción
  automática (dirección nueva, fecha de inicio, ruta) y, si se escribió un motivo (`reason-<id>`), lo agregan abajo. El
  campo del motivo aparece sólo cuando la ruta escrita es especial.
- Un cambio que ya tiene su incidencia abierta no recibe otra. Si la incidencia no se puede crear (falta la subcategoría
  o el estado), no se guarda ninguna fila.
- Al ejecutarse el cambio (`ScheduledTask._issue_to_not_delivered`): si la ruta sigue siendo especial y la incidencia
  no tiene un estado terminal, pasa a `ISSUE_SUBCATEGORY_NOT_DELIVERED` con una nota de la fecha. Una resuelta, o la de
  un cambio al que después le cambiaron la ruta a una común, queda como está.
- No interfiere con «No entregado»: `ISSUE_BLOCK_LOGISTICS_IF_NOT_DELIVERED_OPEN` mira sólo esa subcategoría, y «Asignar
  rutas» sigue creando «No entregado» para las direcciones donde el contacto ya recibe.

### 5. Vueltas: la ruta que el producto tenía en esa dirección

**Archivos:** `logistics/models.py`, `logistics/migrations/0016_routechange_address.py`, `logistics/utils.py`,
`logistics/admin.py`, `core/models.py`

- `RouteChange.address` (FK nuevo a `core.Address`, `SET_NULL`): la dirección que tenía el producto con la ruta vieja.
  La llena la ejecución del cambio de dirección. Antes sólo quedaba como texto (`old_address`, `old_city`).
- `previous_routes(products_by_task, tasks)`: para cada producto de un cambio, la ruta que tenía en la dirección del
  cambio. Si el producto todavía está en esa dirección, la actual; si no, la `old_route` del último `RouteChange` de ese
  contacto y producto desde esa dirección. Los `RouteChange` anteriores al FK se buscan por el texto de la dirección. Las
  rutas especiales e inactivas no se devuelven: esas pasan por «Asignar rutas», que crea su incidencia. Una consulta
  para toda la página.
- `_execute` la usa cuando el cambio no tiene ruta propia: la ruta escrita gana. El orden queda vacío igual.
- `with_paper_products(tasks)` arma los cambios con sus productos en papel, sus rutas de vuelta y `routed` (tiene ruta,
  o todos sus productos tienen ruta de vuelta). La pantalla muestra «ruta anterior N» al lado de cada producto, y por
  defecto lista sólo los no ruteados. `unrouted_address_changes()` es lo mismo para el contador de la diaria.
- Fusionar direcciones (`Address.merge_other_address_into_this`) mueve también `RouteChange.address`; si no, la vuelta a
  la dirección que queda no encontraría la ruta.

## 📁 Archivos modificados

- **`settings.py`** — `ISSUE_SUBCATEGORY_ADDRESS_CHANGE_ERROR`
- **`support/models.py`** — `ScheduledTask.route` e `issue`; `_execute` las usa, `_issue_to_not_delivered`
- **`support/admin.py`** — `route` e `issue` en `raw_id_fields`
- **`logistics/models.py`** — `RouteChange.address`
- **`logistics/admin.py`** — `address` en `raw_id_fields`
- **`logistics/utils.py`** — `pending_address_changes`, `previous_routes`, `with_paper_products`,
  `unrouted_address_changes`; `create_issue_for_special_route` acepta subcategoría y dirección
- **`logistics/views.py`** — la vista, `_save_address_change_routes`, `_next_address_changes`
- **`logistics/urls.py`** — la URL
- **`core/models.py`** — la fusión de direcciones mueve `RouteChange.address`
- **`templates/components/sidebar_items/_logistics.html`** — la entrada del menú
- **`locale/es/LC_MESSAGES/django.po`** — las entradas, agregadas a mano
- **`CHANGELOG.md`** — la entrada

## 📁 Archivos creados

- **`support/migrations/0046_scheduledtask_route.py`**
- **`support/migrations/0047_scheduledtask_issue.py`**
- **`logistics/migrations/0016_routechange_address.py`**
- **`logistics/templates/assign_routes_address_changes.html`**
- **`tests/test_address_change_routes.py`** — ejecución con y sin ruta, qué cambios se muestran, el próximo cambio,
  guardar, sacar, filas sin tocar, valores mal escritos, un cambio que ya se ejecutó, la incidencia de ruta especial
  (creación, motivo, sin duplicar, sin subcategoría, pasaje a «No entregado», resuelta, ruta que dejó de ser especial) y
  las vueltas (antes y después de la ida, ruta escrita, ruta especial, `RouteChange` viejos por texto, dirección nueva,
  fusión de direcciones)

## 🧪 Pruebas manuales

1. **Camino feliz:**
   - Crear un cambio de dirección para la semana que viene en un contacto con productos en papel, y otro más adelante
     (la vuelta).
   - Abrir Logística › «Rutear cambios de dirección», escribir una ruta en el primero y apretar «Enviar».
   - **Verificar:** «Rutas actualizadas: 1»; la fila sale de la lista; con «Todos» muestra la ruta. La columna del
     próximo cambio muestra la fecha y la dirección de la vuelta.
   - Ejecutarlo desde el admin o con `run_scheduled_tasks` en su fecha. **Verificar:** los productos tienen la dirección
     nueva, esa ruta y el orden vacío.
2. **Ruta especial:**
   - Escribir una ruta de `SPECIAL_ROUTES_FOR_SELLERS_LIST` en una fila. **Verificar:** aparece el campo del motivo.
   - Enviar sin motivo. **Verificar:** el aviso dice cuántas incidencias se crearon; la ficha tiene una incidencia de
     Servicio «Cambio de dirección con error», con la dirección nueva y la descripción automática; con «Todos», la fila
     tiene el link a la incidencia.
   - Ejecutar el cambio. **Verificar:** la incidencia pasó a «No entregado». Repetir cerrándola antes: queda como está.
3. **Vuelta:**
   - Contacto con productos en ruta en su casa, ida a la playa con ruta y vuelta a la casa sin ruta.
   - **Verificar:** la vuelta no aparece en «Sin ruta»; en «Todos» muestra «ruta anterior N» por producto.
   - Ejecutar la ida y después la vuelta. **Verificar:** cada producto vuelve a la ruta que tenía en la casa.
4. **Sin ruta, a una dirección nueva:**
   - Dejar que se ejecute un cambio sin ruta. **Verificar:** los productos quedan sin ruta, como antes.

## 📝 Notas de despliegue

- **Requiere migraciones** (`support.0046` y `0047`, `logistics.0016`: tres columnas que admiten nulos). Compilar las
  traducciones.
- **Configurar `ISSUE_SUBCATEGORY_ADDRESS_CHANGE_ERROR`** con el slug de una subcategoría de Servicio que exista. Sin
  ella, guardar una ruta especial en esta pantalla da error y no guarda nada.
- Los cambios se ejecutan la noche anterior a su fecha de inicio (`run_scheduled_tasks` toma
  `execution_date <= hoy + 1`): las rutas de un cambio que empieza el 14 tienen que estar el 13.
- La rama está apilada sobre CRM-2 (que contiene a CRM-1): las tres salen juntas.

## 🎓 Decisiones de diseño

- **Una ruta por cambio, no por producto.** La ruta es geográfica y el cambio tiene una sola dirección. Por producto
  habría hecho falta un modelo intermedio en `subscription_products`.
- **Ruta especial: incidencia al rutear, no al ejecutarse.** Logística quiere enterarse antes de mandar el diario a una
  dirección con problemas; el caso feliz es que se resuelva antes de la fecha. Es otra subcategoría y no «No entregado»
  porque el contacto todavía no recibe ahí: las dos pueden convivir, una urgente (la dirección actual) y otra a futuro.
- **La ruta de vuelta se calcula, no se guarda en el cambio.** Puede ser distinta por producto (en prod, unas 500 de
  13.000 direcciones tienen productos en más de una ruta), y `ScheduledTask.route` es una sola. Se calcula de
  `RouteChange`, que ya registra la ruta vieja de cada producto; el FK a la dirección evita comparar textos.
- **`original-<id>` en vez de bloquear.** Logística puede tener la pantalla abierta un buen rato; sólo se guardan las
  filas que se tocaron.

---

- **Fecha:** 2026-12-04
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Rama:** crm-3-rutas-cambios-direccion
- **Tipo:** Funcionalidad
- **Módulos afectados:** support, logistics, core, templates, locale
