# Los productos de «Única vez» no piden dirección

- **Fecha:** 2026-12-02
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#224
- **Tipo:** Mejora
- **Componente:** Modelos de core, Suscripciones
- **Impacto:** Formularios de venta de productos, Datos de facturación, Admin del producto

## 🎯 Resumen

Los formularios que agregan productos a una suscripción pedían dirección para todo producto con `digital=False`. Un
producto de suscripción con periodicidad «Única vez» (un curso, por ejemplo) no es digital, pero tampoco se entrega,
así que los formularios pedían una dirección que nadie iba a usar. La facturación ya mandaba esas facturas al email del
contacto (`edition_frequency == 4 or digital` en `get_billing_data_by_priority`), así que la regla «qué productos se
entregan en papel» estaba escrita en varios lugares, cada uno a su manera.

La regla ahora vive en un solo lugar: `Product.needs_address`, verdadera cuando el producto no es digital ni de «Única
vez», con `Product.objects.needs_address()` para las consultas. Todos los formularios que piden dirección y los datos
de facturación le preguntan a ella. Los campos `digital` y `edition_frequency` suman textos de ayuda que dicen qué
deciden.

## ✨ Cambios

### 1. Una regla para «se entrega en papel»

**Archivos:** `core/choices.py`, `core/models.py`, `core/managers.py`

```python
PRODUCT_EDITION_FREQUENCY_ONE_SHOT = 4


class Product(models.Model):
    @property
    def needs_address(self):
        return not self.digital and self.edition_frequency != PRODUCT_EDITION_FREQUENCY_ONE_SHOT
```

`ProductManager.needs_address()` es la versión para consultas: `filter(digital=False).exclude(edition_frequency=4)`.
`exclude` mantiene los productos sin periodicidad, como la propiedad. La constante con nombre reemplaza el `4` suelto
donde este cambio lo toca.

### 2. Datos de facturación

**Archivo:** `core/models.py` → `Subscription.get_billing_data_by_priority`

`if (sp.product.edition_frequency == 4 or sp.product.digital)` pasa a `if not sp.product.needs_address`. El
comportamiento es el mismo; se va el TODO que pedía explicar el `4` fijo.

### 3. Los formularios que piden dirección

**Archivos:** `support/views/subscriptions.py`, `support/templates/new_product_address.html`,
`support/templates/add_retention_discount.html`, `support/templates/book_additional_product.html`,
`support/templates/book_product_change.html`, `support/templates/free_subscription_form.html`

- `new_products_from_post` (agregar producto, cambio de productos, retención) y
  `FreeSubscriptionMixin.collect_products_from_post` preguntan `product.needs_address` en vez de `not product.digital`.
- Los templates arman el selector de dirección y `data-needs-address` con la misma propiedad.
- El formulario de suscripción gratis muestra «No se entrega, no necesita dirección» para un producto de «Única vez»,
  al lado del «Se entrega por correo electrónico, no necesita dirección» que ya tenía el digital. Su clase de JS
  `digital_product` pasa a ser `no_address_product`, porque ahora marca a los dos.
- Lo que sólo *muestra* «digital» (los íconos de la suscripción, las pantallas del registro de venta, el filtro de
  productos de logística) sigue leyendo `digital`.

### 4. Textos de ayuda

**Archivos:** `core/models.py`, `core/migrations/0132_product_digital_edition_frequency_help_text.py`,
`locale/es/LC_MESSAGES/django.po`

- **Digital:** se entrega al email, nunca pide dirección, y si es el primer producto por prioridad de facturación la
  factura va al email.
- **Periodicidad de edición:** un producto de «Única vez» se factura una sola vez y se saca solo de la suscripción
  después de esa factura; no se entrega en papel, nunca pide dirección, y su factura va al email.

Las traducciones al español se agregaron al `.po` a mano: `makemessages -l es` reescribe miles de líneas y trae textos
de otras ramas. El resto de los campos del producto suma sus textos de ayuda en it/utopia-crm-ladiaria#226.

## 📁 Archivos Modificados

- **`core/choices.py`** — `PRODUCT_EDITION_FREQUENCY_ONE_SHOT`
- **`core/managers.py`** — `ProductManager.needs_address()`
- **`core/models.py`** — `Product.needs_address`, textos de ayuda, `get_billing_data_by_priority`
- **`support/views/subscriptions.py`** — las dos funciones que leen productos y direcciones del POST
- **`support/templates/new_product_address.html`**, **`add_retention_discount.html`**,
  **`book_additional_product.html`**, **`book_product_change.html`**, **`free_subscription_form.html`** — selector y
  `data-needs-address` con la propiedad
- **`locale/es/LC_MESSAGES/django.po`** — tres textos nuevos
- **`tests/test_retention_address.py`**, **`tests/test_subscription_validation.py`** — un producto de «Única vez» en
  la retención y en la suscripción gratis

## 📁 Archivos Creados

- **`core/migrations/0132_product_digital_edition_frequency_help_text.py`** — sólo los textos de ayuda, sin cambiar
  tablas
- **`tests/test_product_needs_address.py`** — la propiedad, la consulta y la dirección de facturación

## 📚 Detalles Técnicos

- **Por qué una propiedad y no un campo:** hoy todo producto de suscripción con periodicidad «Única vez» es un curso, y
  lo que es de «Única vez» *y* se entrega (libros, revistas) es un producto «Otro» que se vende por otras pantallas.
  Un campo («se entrega en una dirección») agregaría un tercer dato que podría contradecir a `digital` y a
  `edition_frequency`. Si algún día aparece un producto de suscripción de «Única vez» que se entrega, la propiedad pasa
  a ser un campo y los que la usan no cambian.
- **Los paquetes de customización** que decidían «necesita dirección» con `digital` también tienen que preguntarle a
  `needs_address` (el paquete de la diaria lo hace en el mismo cambio).

## 🧪 Pruebas Manuales

1. **Un curso en Agregar producto / retención:**
   - En una suscripción, marcar un producto de suscripción con periodicidad «Única vez».
   - **Verificar:** no aparece el selector de dirección, el formulario se envía y el producto nuevo queda sin
     dirección.
2. **El papel sigue necesitando su dirección:**
   - Marcar un producto en papel al lado del curso y dejarle la dirección vacía.
   - **Verificar:** el formulario no se envía, y el error nombra al producto en papel.
3. **Suscripción gratis:**
   - Abrir el formulario de suscripción gratis de un contacto con direcciones.
   - **Verificar:** el curso dice «No se entrega, no necesita dirección»; un digital sigue diciendo «Se entrega por
     correo electrónico».
4. **Admin del producto:**
   - Abrir cualquier producto.
   - **Verificar:** «Digital» y «Periodicidad de edición» muestran sus textos de ayuda (en español, una vez compiladas
     las traducciones).

## 📝 Notas de Despliegue

- **Requiere migración** (`0132`): sólo cambia los textos de ayuda, sin tocar tablas.
- **Compilar las traducciones** (`compilemessages`) para los textos de ayuda en español.
- Va junto con el cambio del paquete de la diaria para it/utopia-crm-ladiaria#224, que usa
  `Product.objects.needs_address()` y `PRODUCT_EDITION_FREQUENCY_ONE_SHOT`: **mergear éste primero**.

## 🚀 Mejoras Futuras

- Textos de ayuda para todos los campos del producto (it/utopia-crm-ladiaria#226).
- Otros `edition_frequency == 4` sueltos (la etiqueta de «Única vez» en `core/models.py`, los descuentos en
  `core/utils.py`, la facturación) podrían usar la constante con nombre.

---

- **Fecha:** 2026-12-02
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Rama:** utopia-crm-ladiaria-224-cursos-sin-direccion
- **Tipo:** Mejora
- **Módulos afectados:** core, support, locale
