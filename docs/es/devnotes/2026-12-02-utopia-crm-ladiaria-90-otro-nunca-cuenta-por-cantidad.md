# Los productos «Otro» nunca cuentan para el descuento por cantidad

- **Fecha:** 2026-12-02
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#90
- **Tipo:** Corrección de error
- **Componente:** Utilidades de core (reglas de precio), Modelos de core
- **Impacto:** Facturación, Admin del producto

## 🎯 Resumen

Los descuentos por cantidad son reglas de precio en modo «Pool OR Any»: cuentan cada producto de la suscripción que no
está «Fuera de los descuentos generales» (`has_implicit_discount`). Un producto «Otro» (un libro, una colaboración) se
cobra aparte, por ejemplar, sin descuentos, pero se contaba salvo que alguien se acordara de tildar ese campo. Un libro
agregado sin el tilde convertía una suscripción de un producto en una «de dos» y le daba el descuento por cantidad.
Ahora `process_products` nunca cuenta un producto «Otro» en ese modo, tenga o no el tilde.

## ✨ Cambios

### 1. Reglas de precio en modo «Pool OR Any»

**Archivo:** `core/utils.py` → `process_products`

```python
if pricerule.wildcard_mode == "pool_or_any":
    if not input_product.has_implicit_discount and input_product.type != Product.ProductTypeChoices.OTHER:
        ...
```

Los otros modos, que cuentan los productos del pool de la regla, no cambian: una regla que nombra un producto «Otro» en
su pool lo sigue contando.

### 2. Textos de ayuda

**Archivos:** `core/models.py`, `core/migrations/0135_product_type_help_text.py`, `locale/es/LC_MESSAGES/django.po`

- **Tipo:** un producto «Otro» nunca cuenta para los descuentos por varios productos.
- **Fuera de los descuentos generales:** pide tildarlo en los productos de *suscripción* de única vez, como un curso,
  que siguen contando si no lo tienen; dice que los productos «Otro» ya funcionan así, tengan o no el tilde.

## 📁 Archivos Modificados

- **`core/utils.py`** — la condición en `process_products`
- **`core/models.py`** — los dos textos de ayuda
- **`locale/es/LC_MESSAGES/django.po`** — sus traducciones, a mano

## 📁 Archivos Creados

- **`core/migrations/0135_product_type_help_text.py`** — sólo textos de ayuda, sin SQL
- **`tests/test_quantity_discount_other_products.py`** — una regla armada a mano, «exactamente 2, cualquier producto»:
  dos productos de suscripción la reciben, uno de suscripción más un libro no, y un libro no convierte dos productos en
  tres. Los dos últimos fallan sin el cambio

## 📚 Detalles Técnicos

- **A quién le cambia el precio:** una suscripción que tenía descuento por cantidad sólo por un producto «Otro» sin el
  tilde lo pierde desde su próxima factura. En producción de la diaria, el 2026-12-02 había un producto «Otro» activo
  sin el tilde, y ninguna suscripción activa lo tenía.
- `calc_price_from_products` ya cobraba los productos «Otro» aparte, sin descuentos: esto hace que el conteo de las
  reglas coincida con el precio.

## 🧪 Pruebas Manuales

1. **Un libro no dispara el descuento:**
   - En una suscripción con un solo producto de suscripción, agregar un producto «Otro» sin «Fuera de los descuentos
     generales».
   - **Verificar:** el precio es la suma de los dos, sin descuento por cantidad.
2. **Dos productos de suscripción (caso borde, sin cambios):**
   - Agregar un segundo producto de suscripción.
   - **Verificar:** aparece el descuento por cantidad, y el libro sigue sin descontarse.

## 📝 Notas de Despliegue

- Migración `0135`: sólo textos de ayuda.
- Compilar las traducciones (`compilemessages`).
- Va con el MR de la diaria en la misma rama (un test con las reglas de precio reales); no hay dependencia de código.

## 🚀 Mejoras Futuras

- Renombrar la columna `has_implicit_discount` (it/utopia-crm-ladiaria#90, paso 2).

---

- **Fecha:** 2026-12-02
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Rama:** utopia-crm-ladiaria-90-otro-no-cuenta-por-cantidad
- **Tipo:** Corrección de error
- **Módulos afectados:** core, locale
