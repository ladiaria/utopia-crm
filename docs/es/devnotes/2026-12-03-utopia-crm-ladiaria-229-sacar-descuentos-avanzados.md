# Se sacan los descuentos avanzados

- **Fecha:** 2026-12-03
- **Autora:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#229
- **Tipo:** Eliminación (código muerto)
- **Componente:** Core Models, Core Utils (reglas de precio), Core Admin, Support (retención, registro de ventas)
- **Impacto:** Admin de productos, modelo de datos (se borran dos tablas)

## 🎯 Resumen

El modelo `AdvancedDiscount` y el tipo de producto «Descuento avanzado» (`"A"`) entraron como «WIP advanced discount»
en marzo de 2022 y nunca se terminaron. La facturación nunca los aplicó: `calc_price_from_products` juntaba los
productos de tipo `"A"` en `advanced_discount_list` y nunca usaba esa lista; el único código que los aplicaba vivía en
`archive/tests/old_bill_subscription.py`. Un producto de ese tipo no descontaba nada. Este cambio saca el modelo, su
admin, el tipo de producto y cada lugar que preguntaba por él, con una migración que se frena en vez de borrar datos si
una instalación los tiene.

## ✨ Cambios

### 1. Modelo, admin y opciones

**Archivos:** `core/models.py`, `core/admin.py`, `core/choices.py`

- Se van `AdvancedDiscount` y su registro en el admin.
- Se van `DISCOUNT_VALUE_MODE_CHOICES` y `DISCOUNT_PRODUCT_MODE_CHOICES`: sólo los usaba ese modelo.
- Se va `Product.ProductTypeChoices.ADVANCED_DISCOUNT`, y también la frase de la ayuda de «Tipo» que lo nombraba.
- `PriceRule.products_not_pool` limitaba sus opciones a los tipos `"DSAP"`; ahora `"DSP"`.

### 2. Facturación

**Archivo:** `core/utils.py` → `calc_price_from_products`

Se van `advanced_discount_list`, que no se usaba, su print de depuración y la rama `elif product.type == 'A'`. Los
descuentos son `('D', 'P')`. Los precios no cambian: la rama que se saca no hacía nada.

### 3. Retención y registro de ventas

**Archivos:** `support/views/subscriptions.py`, `support/templates/validate_subscription_sales_record.html`,
`support/templates/sales_record_create.html`, `support/templates/contact_detail/tabs/includes/_subscription_icons.html`

- La lista de descuentos de retención filtra `type__in=["D", "P"]`.
- Los tres templates mostraban el ícono de billetera de «Descuento» para `"D"` o `"A"`. Ahora lo muestran para `"D"` o
  `"P"`: un descuento por porcentaje aparecía como «Producto en papel».

### 4. Migración

**Archivo:** `core/migrations/0136_remove_advanced_discount.py`

```python
def check_no_advanced_discounts(apps, schema_editor):
    ...
    if products or advanced_discounts:
        raise RuntimeError("Advanced discounts are being removed, but this database still has ...")
```

Corre primero, después cambia `Product.type` y `PriceRule.products_not_pool` (sin SQL) y borra el modelo, lo que borra
`core_advanceddiscount` y `core_advanceddiscount_find_products`.

## 📁 Archivos modificados

- **`core/models.py`** — modelo, tipo de producto, ayuda, `products_not_pool`
- **`core/admin.py`** — registro en el admin
- **`core/choices.py`** — las dos opciones de modo de descuento
- **`core/utils.py`** — `calc_price_from_products`
- **`support/views/subscriptions.py`** — lista de descuentos de retención
- **`support/templates/…`** — los tres íconos de descuento
- **`locale/es/LC_MESSAGES/django.po`** — se sacaron las cadenas sin uso y se actualizó la ayuda de «Tipo», a mano

## 📁 Archivos creados

- **`core/migrations/0136_remove_advanced_discount.py`**

## 🗑️ Archivos borrados

- **`archive/tests/old_bill_subscription.py`** — la función de facturación vieja, el único código que aplicaba los
  descuentos avanzados. Nadie la importa. `archive/tests/helpers.py` se queda.

## 📚 Detalles técnicos

- **Datos revisados antes de sacarlo:** en producción de la diaria, el 2026-12-02, había 0 productos de tipo `"A"`, 0 en
  suscripciones, 0 ítems de factura, 0 reglas de precio que los generaran y 0 filas de `AdvancedDiscount`.
- **No es la misma `"A"`:** `Subscription.type == "A"` es una suscripción de afiliado y `card_type == "A"` es Amex. Sólo
  se saca el **tipo de producto** `"A"`.
- Los devnotes viejos que nombran `["D", "P", "A"]` quedan como estaban: describen el código de ese momento.

## 🧪 Pruebas manuales

1. **Migrar una base limpia (caso feliz):**
   - Correr `python manage.py migrate core`.
   - **Verificar:** `0136` se aplica, y el admin de productos ya no ofrece «Descuento avanzado» como tipo.
2. **Migrar con datos (caso borde):**
   - Antes de migrar, crear un producto de tipo `"A"`.
   - **Verificar:** la migración falla con un mensaje que nombra los ids de los productos, y no se borra nada. Después
     de cambiarle el tipo al producto, se aplica.
3. **Ícono del descuento por porcentaje:**
   - Abrir un contacto con una suscripción que tenga un descuento por porcentaje.
   - **Verificar:** el descuento muestra el ícono de billetera, no el del diario.

## 📝 Notas de despliegue

- **Nota para actualizar otras instalaciones:** antes de migrar, cambiarle el tipo a todo producto de tipo «Descuento
  avanzado» y borrar las filas de `AdvancedDiscount`. Si no, la migración `0136` se frena con un mensaje, y no se borra
  nada.
- Compilar las traducciones (`compilemessages`).
- Va con el MR de la diaria en la misma rama, que saca la `"A"` de sus propias listas de descuentos. Deployar los dos
  juntos.

---

- **Fecha:** 2026-12-03
- **Autora:** Tanya Tree + Claude Opus 5.5
- **Rama:** utopia-crm-ladiaria-229-sacar-descuentos-avanzados
- **Tipo:** Eliminación (código muerto)
- **Módulos afectados:** core, support, locale, archive
