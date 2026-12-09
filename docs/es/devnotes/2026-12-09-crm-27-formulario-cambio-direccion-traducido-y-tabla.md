# Cambio de dirección: formulario traducido, productos en una tabla y «Estado» pasa a «Departamento»

- **Fecha:** 2026-12-09
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-27 (Plane)
- **Tipo:** Mejora de UX
- **Componente:** Support (tareas programadas), Traducciones
- **Impacto:** Experiencia de usuario

## 🎯 Resumen

La pantalla **Nueva incidencia → Cambio de dirección** (`new_scheduled_task_address_change`) mostraba casi todas sus
etiquetas en inglés («Activity type», «Contact address», «New address 1», «New label message»…), porque los campos de
`NewAddressChangeScheduledTaskForm` no tenían `label` y Django armaba una a partir del nombre del campo. La lista de
productos de abajo era una línea de texto por producto y no mostraba el mensaje de etiqueta ni las instrucciones
especiales que tiene hoy cada uno, que son justamente lo que el operador puede querer cambiar. Este cambio le pone a
cada campo una etiqueta traducible, convierte la lista de productos en una tabla con esas columnas y, como decidió
Tanya, traduce «State» como «Departamento» en todo el CRM en lugar de «Estado».

## ✨ Cambios

### 1. Etiquetas traducibles en el formulario

**Archivo:** `support/forms.py`

Todos los campos de `NewAddressChangeScheduledTaskForm` tienen ahora `label=_(...)`. Reusan msgids que ya tenían
traducción (`Date`, `Activity type`, `Address 1`, `Address 2`, `City`, `State`, `Notes`, `Address type`,
`Label message`, `Special instructions`). El único nuevo es `Existing address` para `contact_address`, que es la
alternativa a marcar «Nueva dirección».

### 2. Productos en una tabla

**Archivo:** `support/templates/new_scheduled_task_address_change.html`

Cada tarjeta de suscripción tiene una `table table-sm table-hover` con las columnas: casilla, Producto (con el contacto
de la etiqueta abajo en gris), Copias, Dirección actual, Ruta (con el orden entre paréntesis), Mensaje de etiqueta e
Instrucciones especiales. Los valores vacíos muestran «—»; las instrucciones especiales conservan los saltos de línea
(`linebreaksbr`). La casilla mantiene su clase `sp-checkbox`, su `name` y su `id`, así que la vista y el JavaScript que
habilita el botón Enviar no cambian; el nombre del producto es un `<label for>` de la casilla, así que al hacerle clic
se marca la fila.

### 3. Dos etiquetas que apuntaban al campo equivocado

**Archivo:** `support/templates/new_scheduled_task_address_change.html`

El `<label for>` de «Mensaje de etiqueta» apuntaba a `id_new_address_city` y el de «Instrucciones especiales» a
`id_new_address_state`. Ahora apuntan a `id_new_label_message` y a `id_new_special_instructions`.

### 4. «Estado» → «Departamento»

**Archivo:** `locale/es/LC_MESSAGES/django.po`

- `State` → «Departamento», `state` → «departamento», `states` → «departamentos».
- Se revisaron todos los usos y son todos geográficos: `Address.state_fk` (`core.State`), el modelo `core.State` en el
  admin, `Route.state` y `Resort.state` en logística, el detalle y el listado de contactos, la columna del CSV de
  contactos, la tabla del detalle de rutas y la comparación de direcciones al fusionar contactos.
- Nuevas: `Existing address` → «Dirección existente», `Current address` → «Dirección actual».

## 📁 Archivos Modificados

- **`support/forms.py`** — etiquetas en todos los campos de `NewAddressChangeScheduledTaskForm`
- **`support/templates/new_scheduled_task_address_change.html`** — tabla de productos y atributos `<label for>`
  corregidos
- **`locale/es/LC_MESSAGES/django.po`** — «Departamento» y los dos textos nuevos
- **`CHANGELOG.md`** — entrada de CRM-27

## 🧪 Pruebas Manuales

1. **Formulario en español con la tabla de productos:**
   - Abrir un contacto con una suscripción activa que tenga productos con mensaje de etiqueta o instrucciones
     especiales.
   - Ir a Nueva incidencia → Cambio de dirección y marcar «Nueva dirección».
   - **Verificar:** todas las etiquetas están en español («Fecha», «Tipo de actividad», «Dirección existente»,
     «Departamento»…), y la tabla muestra cada producto con sus copias, dirección actual, ruta, mensaje de etiqueta e
     instrucciones especiales.

2. **Selección de productos:**
   - Sin ningún producto marcado, el botón Enviar está deshabilitado.
   - Hacer clic en el nombre de un producto.
   - **Verificar:** se marca su casilla y se habilita Enviar; al enviar se agenda el cambio sólo para los productos
     marcados, como antes.

3. **Valores vacíos:**
   - Usar un contacto cuyos productos no tengan ruta, mensaje de etiqueta ni instrucciones.
   - **Verificar:** esas celdas muestran «—» y la tabla mantiene su forma.

4. **«Departamento» en otras pantallas:**
   - Abrir el detalle de un contacto, el filtro del listado de contactos y el detalle de una ruta.
   - **Verificar:** el campo dice «Departamento», no «Estado».

## 📝 Notas de Despliegue

- No se requieren migraciones de base de datos.
- Correr `python manage.py compilemessages` (el archivo `.mo` no está versionado).

---

- **Fecha:** 2026-12-09
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-27-cambio-direccion-tabla-traduccion
- **Tipo de cambio:** Mejora de UX
- **Módulos afectados:** Support, Traducciones
