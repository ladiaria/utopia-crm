# Texto de ayuda en cada campo del producto

- **Fecha:** 2026-12-02
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#226, it/utopia-crm-ladiaria#90 (paso 1)
- **Tipo:** Mejora de UX
- **Componente:** Modelos de core
- **Impacto:** Admin del producto

## 🎯 Resumen

La ficha del producto no se podía usar sin conocer el CRM de antes: la mayoría de los campos no tenía texto de ayuda,
y lo que decide cada uno estaba sólo en el wiki interno de la diaria. Ahora cada campo de la ficha dice qué decide y,
cuando importa, qué pasa si se cambia en un producto que ya se vende. Cada texto se verificó contra el código antes de
escribirlo.

`has_implicit_discount` suma además el primer paso de it/utopia-crm-ladiaria#90: su etiqueta decía otra cosa que lo que
hace, así que ahora se muestra como **«Fuera de los descuentos generales»**, con texto de ayuda. La columna mantiene su
nombre; renombrarla es un paso aparte, más caro.

## ✨ Cambios

### 1. Textos de ayuda

**Archivo:** `core/models.py` → `Product`

| Campo | Qué dice el texto de ayuda |
|---|---|
| `name` | Sale en facturas y listas; las facturas hechas guardan el nombre viejo |
| `slug` | El código y los otros sistemas encuentran el producto por él: cambiarlo lo desconecta |
| `active` | Algunas pantallas muestran sólo los activos; no saca al producto de las facturas; para dejar de ofrecerlo, destildar «Se puede ofrecer» |
| `price` | Por mes (multiplicado por los meses que se facturan juntos en modo «Por Periodicidad»); por ejemplar, sin descuentos, en «Otro»; vale desde la próxima factura |
| `type` | Qué es cada tipo; los descuentos avanzados no los aplica la facturación |
| `weekday` | El día de entrega; logística arma con él las entregas de cada día |
| `offerable` | Las pantallas que lo listan, y las estadísticas de ventas; no depende de «Activo» |
| `has_implicit_discount` | Ver la sección 2 |
| `billing_priority` | La factura toma dirección y ruta del número más bajo; sin empates entre productos de facturación activos |
| `temporary_discount_months` | Se saca solo después de facturarse esa cantidad de meses |
| `target_product` | Suma: sin él, un descuento porcentual se aplica a toda la suscripción, salvo a los productos excluidos |
| `cms_subscription_type` | Reescrito: el nombre del plan en la web; sólo lo lee la sincronización de productos con MercadoPago |
| `internal_code` | Para uso propio; se busca en la lista, nada más lo lee |
| `billing_days`, `renewal_type`, `subscription_period` | Informativos: los que cuentan son los de la suscripción |
| `duration_months` | Fecha de fin de las suscripciones corporativas; frecuencia del plan de MercadoPago con la sincronización prendida |
| `discount_category` | Suma: la pantalla de retención ofrece los descuentos activos de «Retención» |

El texto viejo de `offerable` («se muestra en los formularios de nueva suscripción») estaba desactualizado: el producto
también aparece al editar una suscripción y al agregar o cambiar productos.

### 2. «Fuera de los descuentos generales»

**Archivo:** `core/models.py` → `Product.has_implicit_discount`

Lo que hace el campo, verificado en `core/utils.py`:

- `process_products`: en las reglas de precio con `wildcard_mode="pool_or_any"` (descuentos por cantidad), un producto
  con el campo no cuenta.
- `calc_price_from_products`: un producto de suscripción con el campo va a `total_affectable`, así que no le llega un
  descuento porcentual sin `target_product` (que se aplica a `total_non_affectable`). Sí le llegan los descuentos que lo
  apuntan y el de varios meses.

### 3. Traducciones

**Archivo:** `locale/es/LC_MESSAGES/django.po`

Diecinueve entradas agregadas a mano (`makemessages -l es` reescribe miles de líneas), en el voseo del resto de la UI
nueva, nombrando las etiquetas como las muestra el admin («Por Periodicidad», «Descuento por porcentaje»). Las cinco
entradas reemplazadas se sacaron.

## 📁 Archivos Modificados

- **`core/models.py`** — los textos de ayuda y la etiqueta nueva de `has_implicit_discount`
- **`locale/es/LC_MESSAGES/django.po`** — las traducciones

## 📁 Archivos Creados

- **`core/migrations/0134_product_help_texts.py`** — sólo textos y etiqueta, sin SQL
- **`tests/test_product_help_texts.py`** — cada campo del modelo en la ficha tiene texto de ayuda, y la etiqueta nueva

## 🧪 Pruebas Manuales

1. **La ficha se explica sola:**
   - Abrir cualquier producto en el admin, en español.
   - **Verificar:** cada campo muestra su texto de ayuda, y «Fuera de los descuentos generales» aparece donde estaba
     «Tiene un descuento implícito».
2. **No cambia nada más (caso borde):**
   - Guardar un producto sin tocar nada.
   - **Verificar:** se guarda como antes; precios y facturas no cambian.

## 📝 Notas de Despliegue

- Migración `0134`: sólo textos y etiqueta (`sqlmigrate` no imprime SQL).
- Compilar las traducciones (`compilemessages`).

## 🚀 Mejoras Futuras

- Renombrar la columna `has_implicit_discount` (it/utopia-crm-ladiaria#90, paso 2), y que los productos «Otro» nunca
  cuenten para el descuento por cantidad, tengan o no el tilde.
- El inline de términos y condiciones todavía no tiene explicación.

---

- **Fecha:** 2026-12-02
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Rama:** utopia-crm-ladiaria-226-ayuda-ficha-producto
- **Tipo:** Mejora de UX
- **Módulos afectados:** core, locale
