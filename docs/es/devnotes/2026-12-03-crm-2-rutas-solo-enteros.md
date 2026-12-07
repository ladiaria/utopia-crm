# Los campos de ruta y de orden aceptan sólo números enteros

- **Fecha:** 2026-12-03
- **Autora:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-2 (Plane)
- **Tipo:** Bug Fix
- **Componente:** Logística (asignar, cambiar y ordenar rutas)
- **Impacto:** Experiencia de uso, integridad de datos

## 🎯 Resumen

Una ruta o un orden escrito con una coma, un punto o un signo menos llegaba al servidor y `int(value)` levantaba
`ValueError` en `change_route`, `order_route` y `change_subscription_routes`: un error 500. No pasa seguido, pero pasa.
Los campos de ruta y de orden ahora aceptan sólo dígitos, en el navegador y en el servidor. De paso, el campo
«Instrucciones» de `order_route`, que era `type="number"`, vuelve a ser de texto: las instrucciones con texto se veían
vacías y se borraban al cambiar el orden de esa fila.

## ✨ Cambios

### 1. Los campos

**Archivos:** `static/js/digits_only.js`, `logistics/templates/assign_routes.html`,
`logistics/templates/change_route.html`, `logistics/templates/order_route.html`

Los campos de ruta de `assign_routes` y `change_route`, y el de orden de `order_route`, pasan de `type="number"` a:

```html
<input class="form-control digits-only" type="text" inputmode="numeric" pattern="[0-9]*" title="..." autocomplete="off">
```

- `pattern="[0-9]*"` hace que el navegador no envíe el formulario mientras un campo esté mal, y lo señala con el
  `title` («Sólo números enteros, sin comas, puntos ni signos»).
- `digits_only.js` agrega `is-invalid` (borde rojo) apenas el valor tiene algo que no es un dígito.
- `inputmode="numeric"` mantiene el teclado numérico en celulares y tablets.

Lo escrito nunca se cambia solo. Sacar los caracteres de más parecía más simple, pero «50,5» quedaría «505»: otra ruta,
u otro orden válido.

`type="number"` no alcanzaba: según el navegador y su idioma, acepta comas, puntos, signos y exponentes.

### 2. El servidor

**Archivo:** `logistics/views.py`

`_not_a_whole_number(sp, value)` arma el error de una fila. `order_route`, `change_route` y
`change_subscription_routes` lo muestran y saltean esa fila en vez de romperse; `_save_assigned_routes` (CRM-1) lo
suma a sus errores, así que `assign_routes` no guarda nada y vuelve a mostrar la pantalla.

### 3. Instrucciones en `order_route`

**Archivo:** `logistics/templates/order_route.html`

`instructions-<id>` era `type="number"`. El navegador vacía un campo numérico cuyo valor no es un número, así que las
instrucciones con texto se veían vacías y el POST mandaba `""`, que las pisaba cuando cambiaba el orden de la fila.
Ahora es `type="text"`.

## 📁 Archivos modificados

- **`logistics/views.py`** — `_not_a_whole_number`; las validaciones en cuatro vistas
- **`logistics/templates/assign_routes.html`**, **`logistics/templates/change_route.html`** — el campo de ruta
- **`logistics/templates/order_route.html`** — el campo de orden; instrucciones como texto
- **`locale/es/LC_MESSAGES/django.po`** — dos entradas, agregadas a mano
- **`CHANGELOG.md`** — la entrada

## 📁 Archivos creados

- **`static/js/digits_only.js`** — el borde rojo de `input.digits-only`
- **`tests/test_route_inputs_whole_numbers.py`** — `50,5`, `50.5`, `-3` y `5e1` en las cuatro vistas, y el campo de
  instrucciones

## 🧪 Pruebas manuales

1. **Camino feliz:**
   - En «Cambiar ruta», escribir `51` en una fila y guardar.
   - **Verificar:** la ruta cambia.
2. **Una coma (caso borde):**
   - Escribir `50,5` y apretar «Enviar».
   - **Verificar:** el campo queda en rojo, el navegador lo señala con el mensaje y no se envía nada.
3. **Instrucciones:**
   - En «Ordenar ruta», buscar una fila con instrucciones de texto, cambiarle el orden y guardar.
   - **Verificar:** las instrucciones siguen ahí.

## 📝 Notas de despliegue

- Sin migraciones. Compilar las traducciones; `collectstatic` levanta el JS nuevo (el hook de deploy lo corre).
- `change_subscription_routes` usa un select, así que sólo tiene la validación del servidor.

---

- **Fecha:** 2026-12-03
- **Autora:** Tanya Tree + Claude Opus 5.5
- **Rama:** crm-2-rutas-solo-enteros
- **Tipo:** Bug Fix
- **Módulos afectados:** logistics, static, locale
