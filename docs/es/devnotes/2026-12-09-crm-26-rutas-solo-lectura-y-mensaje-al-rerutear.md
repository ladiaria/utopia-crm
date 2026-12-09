# Rutas: sólo Logística reasigna, ordena e imprime; Administradores GDC listan en sólo lectura; «Rerutear» guarda el mensaje

- **Fecha:** 2026-12-09
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-26 (Plane)
- **Tipo:** Mejora y corrección
- **Componente:** Logística
- **Impacto:** Logística, Gestión de comunidad, Seguridad

## 🎯 Resumen

Pedido de Martín sobre la página **Rutas** (`/logistics/routes/`) y la pantalla **Rerutear** (`change_route`):

1. La alerta «Rutas especiales» tiene dos comportamientos: Logística y Admins ven **Rerutear** y la pantalla editable;
   los Administradores GDC ven **Listar** y la misma pantalla en sólo lectura (nombre, producto, dirección, complemento,
   mensaje, instrucciones y ruta), con un botón para agendar un cambio de dirección.
2. En la página Rutas, quien no es de Logística ni Admin no ve Imprimir, Orden ni Rerutear: ve **Listar**, que abre el
   listado de la ruta sin el botón de imprimir.
3. En «Rerutear», la columna **Mensaje** «no guardaba nada»: `change_route` sólo guardaba el mensaje y las instrucciones
   de las filas a las que se les cambiaba la ruta. Si se editaba el mensaje dejando la ruta igual, el cambio se perdía
   sin avisar. Ahora se guarda cada fila en la que cambió la ruta, el mensaje o las instrucciones.

Además, `change_route`, `order_route` y `order_route_list` sólo pedían estar logueado: cualquiera con la URL podía
reasignar u ordenar rutas. Ahora lo chequea el servidor, no sólo la plantilla.

## ✨ Cambios

### 1. Quién puede qué

**Archivo:** `logistics/views.py`

- `_can_reroute(user)`: `in_group(user, "Logistics")`, que también es verdadero para Admins y superusuarios.
- `_can_list_route(user)`: `_can_reroute` o `in_group(user, "Administradores GDC")`.
- `change_route`: 403 si no `_can_list_route`; un POST de quien no `_can_reroute` también da 403. Pasa `can_reroute` a la
  plantilla, y la miga de pan del medio apunta a «Todas las rutas» en sólo lectura.
- `order_route` y `order_route_list`: 403 si no `_can_reroute`.
- `list_routes` pasa `can_reroute` y `can_list_route`; `list_routes_detailed` pasa `can_reroute`; `print_routes_simple`
  pasa `can_print` (= `_can_reroute`).

### 2. Guardado de «Rerutear»

**Archivo:** `logistics/views.py`

- El bucle del POST pasa a `_save_changed_routes(request, route_object)`. Por cada `sp-<id>`:
  - un valor que no es un entero da el error de CRM-2, y una ruta que no existe da su error; en los dos casos la fila no
    se toca;
  - se compara `message-<id>` con `label_message` e `instructions-<id>` con `special_instructions` (`None` y `""` son lo
    mismo; se guardan sin espacios a los costados y vacíos como `None`);
  - si cambió la ruta, el mensaje o las instrucciones, se guarda. Sólo un cambio de ruta borra el orden y crea la
    incidencia de ruta especial, como antes.
- La redirección después de guardar vuelve a la misma URL, con el filtro de producto (`request.get_full_path()`).
- El mensaje de «Route does not exist» se traducía con `_("...".format(...))`, que nunca encuentra la traducción; ahora
  es `_("...").format(...)`.
- La consulta de la lista agrega `product` y `route` al `select_related` (la plantilla mostraba los dos por fila).

### 3. Plantillas

**Archivos:** `logistics/templates/change_route.html`, `list_routes.html`, `list_routes_detailed.html`,
`print_routes_simple.html`

- `change_route.html` en sólo lectura: título «Ruta N», el mensaje, las instrucciones y la ruta como texto (agregados
  el mismo día, a pedido de Martín), sin la columna Notas de la incidencia, una columna Acciones con **Cambio de dirección** (`new_scheduled_task_address_change`) y sin el
  botón Enviar. El nombre sigue llevando a la ficha.
- `list_routes.html`: en la alerta, «Rerutear» para `can_reroute` y «Listar» para el resto de `can_list_route`; en la
  tabla, Imprimir, Orden y Rerutear para `can_reroute` y sólo «Listar» (a `print_routes_simple`) para el resto. Antes
  Support también veía Imprimir.
- `list_routes_detailed.html`: los enlaces Orden y Rerutear, sólo para `can_reroute`.
- `print_routes_simple.html`: el botón Imprimir, sólo para `can_print`.

### 4. Traducciones y tests

**Archivos:** `locale/es/LC_MESSAGES/django.po`, `tests/test_routes_access.py`

- `List` → «Listar», `Subscription products in route` y el texto que manda a agendar el cambio de dirección.
- 13 tests: guardado del mensaje y las instrucciones sin cambiar la ruta, vaciarlos, cambio de ruta con orden borrado,
  ruta inexistente, redirección con filtro, sólo lectura para Administradores GDC (GET y POST 403), 403 de Support en
  rerutear y ordenar, y los botones de Rutas y del listado para cada grupo. Los tests de CRM-2 y CRM-10 siguen pasando.

## 🧪 Pruebas Manuales

1. **Como alguien de Logística:** en Rutas, la alerta dice «Rerutear» y la tabla muestra Imprimir, Orden y Rerutear.
   En «Rerutear» de una ruta, cambiar sólo el mensaje de una fila y Enviar. **Verificar:** al volver, el mensaje quedó.
2. **Como Administrador GDC que no está en Admins ni Logistics:** la alerta dice «Listar»; la pantalla no tiene campos
   ni botón Enviar, y **Cambio de dirección** abre el formulario para ese contacto.
3. **Como Support (sin Logística):** la tabla sólo muestra «Listar»; el listado no tiene el botón Imprimir. Abrir a mano
   `/logistics/change_route/<n>/` o `/logistics/order_route/<n>/`. **Verificar:** 403.

## 📝 Notas de Despliegue

- No requiere migraciones. Compilar las traducciones (`python manage.py compilemessages`).
- Quien hoy reasigne u ordene rutas sin estar en Logistics ni Admins deja de poder hacerlo: revisar los grupos antes.

## 🎓 Decisiones de Diseño

- **Por grupo y no por permiso:** la página ya decidía los botones con `in_group:"Logistics"`, y en producción
  `logistics.change_route` lo tienen sólo Logistics y Admins; los Administradores GDC no tienen ningún permiso de rutas. Usar los
  mismos grupos deja la plantilla y el servidor de acuerdo.
- **Listar sin imprimir no impide imprimir con el navegador:** se saca el botón, como pidió Martín, pero Ctrl+P sigue
  andando. No se bloquea porque el listado es información que esa persona ya puede ver.

---

- **Fecha:** 2026-12-09
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-26-rutas-especiales-solo-lectura
- **Tipo de cambio:** Mejora y corrección
- **Módulos afectados:** Logística
