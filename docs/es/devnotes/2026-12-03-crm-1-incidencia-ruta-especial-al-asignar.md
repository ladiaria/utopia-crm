# Asignar una ruta especial crea la incidencia «No entregado», con su motivo o con quién la asignó

- **Fecha:** 2026-12-03
- **Autora:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-1 (Plane)
- **Tipo:** Feature
- **Componente:** Logística (asignar rutas)
- **Impacto:** Experiencia de uso, integridad de datos

## 🎯 Resumen

Rerutear una suscripción a una ruta especial (`SPECIAL_ROUTES_FOR_SELLERS_LIST`) ya creaba una incidencia de servicio
«No entregado»: mientras está abierta, el diario no se entrega a propósito y no se puede cargar una incidencia de
logística «No llegó». Las dos pantallas que asignan una ruta por primera vez, `assign_routes` y `assign_routes_future`,
sólo guardaban la ruta, así que una suscripción podía ir a una ruta especial sin incidencia. Ahora también la crean, una
por suscripción, con el motivo que se escriba. El motivo es opcional: si queda vacío, la nota automática dice quién
asignó la ruta (decisión de logística, 07/12). Esa nota automática cambia también para el reruteo, que usa la misma
función.

El motivo se pide en un modal de confirmación que es parte del mismo formulario. Pedirlo en una segunda pantalla,
después de guardar, dejaba un agujero en cualquier orden: si las rutas se guardan primero, cerrar la segunda pantalla
deja las incidencias sin motivo; si las incidencias se crean en la segunda pantalla, cerrarla deja la ruta especial sin
incidencia. Con el modal, rutas, motivos e incidencias van en un solo envío, dentro de una transacción: todo o nada.

## ✨ Cambios

### 1. Un solo guardado para las dos vistas, todo o nada

**Archivo:** `logistics/views.py`

`assign_routes` y `assign_routes_future` tenían el mismo cuerpo copiado. Ahora cada una sólo arma su queryset y llama
a `_assign_routes_page`, que se ocupa del POST, del filtro por producto y del render. El POST va a
`_save_assigned_routes`:

1. Lee cada `sp-<id>` con valor, y trae los productos de suscripción y las rutas en una consulta cada uno.
2. Valida antes de escribir: una ruta que no existe es un error.
3. Sin errores, guarda las rutas y llama a `create_issue_for_special_route` una vez por suscripción con todos sus
   números de ruta especial y su `issue-notes-<id de suscripción>`, dentro de `transaction.atomic()`. Si la función devuelve `None` (no existe el estado o la
   subcategoría de incidencia de los settings), levanta `_SpecialRouteIssueNotCreated` y se deshace todo: esta pantalla
   no puede dejar una ruta especial sin su incidencia.

Con un error no se guarda nada y la pantalla vuelve con lo que se había escrito (`form_route`, `form_message`,
`form_instructions` en cada fila, y los motivos en `issue_notes`), y el modal se vuelve a abrir. Si guarda, redirige a
`request.get_full_path()`, lo que arregla `assign_routes_future` (redirigía a `assign_routes`) y mantiene el filtro por
producto.

El mensaje «La ruta no existe» envolvía en `_()` un texto ya formateado, así que nunca se traducía; ahora formatea el
texto traducido.

### 2. La nota automática dice quién asignó la ruta

**Archivo:** `logistics/utils.py`

Sin motivo, `create_issue_for_special_route` ya escribía «Generado automáticamente por cambio de ruta a una ruta
especial (ruta N)». Ahora, si recibe el usuario, le agrega «. Cambio hecho por <nombre completo o usuario>». El usuario
ya quedaba como `manager` de la incidencia, pero no se veía en la nota. Lo usan las tres pantallas: asignar rutas y las
dos de reruteo.

### 3. El modal de motivos

**Archivo:** `logistics/templates/assign_routes.html`

- Cada fila lleva `data-subscription-id`, `data-contact-name` y `data-product-name`; el campo de la ruta tiene la clase
  `route-input`.
- Al enviar, si alguna fila tiene una ruta especial, el JS agrupa esas filas por suscripción, arma un textarea
  opcional por suscripción (`issue-notes-<id>`) dentro del formulario y abre el modal en vez de enviar. «Confirmar y
  guardar» envía el formulario; «Volver» o cerrar el modal no guarda nada.
- La lista se rearma en cada envío, conservando lo escrito, para no mandar el motivo de una fila que ya no va a una
  ruta especial.
- Para listas largas: el modal es `modal-dialog-scrollable` (el cabezal y los botones quedan a la vista), su título
  muestra cuántas suscripciones son, y un campo «Mismo motivo para todas» copia su texto en los motivos vacíos.
- Un aviso arriba de la tabla dice que una ruta especial crea la incidencia y que se puede escribir el motivo.

### 4. Traducciones

**Archivo:** `locale/es/LC_MESSAGES/django.po`

Diez entradas nuevas, agregadas a mano (`makemessages -l es` reescribe miles de líneas). Se reusan tres textos que ya
existían: los mensajes de éxito y «La ruta no existe».

## 📁 Archivos modificados

- **`logistics/views.py`** — `_save_assigned_routes`, `_assign_routes_page`; las dos vistas las usan
- **`logistics/utils.py`** — la nota automática nombra al usuario
- **`logistics/templates/assign_routes.html`** — datos de las filas, el modal y su JS, el aviso
- **`locale/es/LC_MESSAGES/django.po`** — las traducciones
- **`CHANGELOG.md`** — la entrada

## 📁 Archivos creados

- **`tests/test_assign_routes_special_routes.py`** — nueve tests: ruta normal, una incidencia por suscripción, sin
  motivo la nota nombra al usuario (por usuario y por nombre completo), ruta que no existe, subcategoría faltante, la vista de futuras, el filtro por producto, los datos de las
  filas

## 🧪 Pruebas manuales

1. **Camino feliz:**
   - En «Asignar suscripciones a rutas», escribir una ruta especial en las dos filas de una suscripción y una ruta normal
     en otra. Apretar «Enviar».
   - **Verificar:** el modal muestra esa suscripción una sola vez, con los dos productos. Escribir un motivo y
     confirmar. Las rutas se guardan, el mensaje lista las rutas especiales y el contacto tiene una incidencia «No
     entregado», no asignada, con el motivo como nota.
2. **Cerrar el modal (caso borde):**
   - Escribir una ruta especial, apretar «Enviar» y cerrar el modal.
   - **Verificar:** no se guarda nada; la pantalla conserva lo escrito.
3. **Motivo vacío:**
   - Confirmar con un motivo vacío.
   - **Verificar:** se guarda, y la nota de la incidencia es la automática y termina con «Cambio hecho por» y el nombre
     de quien la asignó. Lo mismo al rerutear a una ruta especial sin motivo.
4. **Muchas filas:**
   - Escribir una ruta especial en 50 filas, apretar «Enviar», escribir en «Mismo motivo para todas» y copiarlo.
   - **Verificar:** los botones quedan a la vista, el título muestra 50 y sólo se llenan los motivos vacíos.
5. **Suscripciones futuras:**
   - Hacer el camino feliz en «Rutear suscripciones futuras».
   - **Verificar:** después de guardar vuelve a la misma pantalla.

## 📝 Notas de despliegue

- Sin migraciones. Compilar las traducciones.
- La incidencia usa `ISSUE_SUBCATEGORY_NOT_DELIVERED` e `ISSUE_STATUS_UNASSIGNED`. Si a una instalación le falta alguno
  de los dos slugs, asignar una ruta especial ahora falla con un error y no guarda nada, en vez de guardar la ruta sin
  incidencia. El reruteo (`change_route`, `change_subscription_routes`) en ese caso sigue salteando la incidencia sin
  avisar.

## 🎓 Decisiones de diseño

- **Preguntar antes de guardar, en el mismo envío.** Cualquier flujo de dos pasos se puede abandonar entre uno y otro.
  Un modal dentro del formulario más una validación en el servidor da un solo guardado atómico, sin estado intermedio.
- **Motivo opcional, pero siempre se sabe quién fue.** Se pensó obligatorio; logística prefirió no trabar el ruteo y que,
  sin motivo, quede registrado el usuario. Con la nota automática nueva, asignar y rerutear se comportan igual.
- **Una incidencia por suscripción.** Cada día de la semana es una fila, así que una incidencia por fila le daría cinco
  a una suscripción de cinco días; esto coincide con `change_subscription_routes`.

---

- **Fecha:** 2026-12-03
- **Autora:** Tanya Tree + Claude Opus 5.5
- **Rama:** crm-1-incidencia-rutas-especiales-al-asignar
- **Tipo:** Feature
- **Módulos afectados:** logistics, locale, tests
