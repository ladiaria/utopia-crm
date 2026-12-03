# Reglas de precio: ayuda en todos los campos, ficha en secciones y un enlace a cómo funcionan

- **Fecha:** 2026-12-03
- **Autora:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#230
- **Tipo:** Mejora de UX
- **Componente:** Core Models, Core Admin, Documentación
- **Impacto:** Admin de reglas de precio

## 🎯 Resumen

Las reglas de precio deciden el precio de toda suscripción con días de semana o con más de un producto, pero nadie que
no hubiera leído `process_products` podía predecir qué hace una regla: ningún campo tenía texto de ayuda, las
etiquetas eran los nombres de los campos («Products pool», «Wildcard mode») y las opciones eran crípticas («Pool OR
cualquiera»). El algoritmo no estaba escrito en ningún lado. Este cambio le da a cada campo de `PriceRule` una
etiqueta que dice lo que hace y un texto de ayuda verificado contra `core.utils.process_products`, renombra las
opciones, divide la ficha del admin en secciones con una explicación corta y un enlace a la documentación, y agrega
esa documentación: `docs/en/price_rules.md` y `docs/es/reglas_de_precio.md`, con diagramas y ejemplos. Las reglas se
comportan exactamente igual que antes.

## ✨ Cambios

### 1. Etiquetas y textos de ayuda

**Archivo:** `core/models.py` → `PriceRule`

| Campo | Etiqueta | Qué dice la ayuda |
|---|---|---|
| `active` | Activo | Sólo se aplican las activas; tildar o destildar cambia precios desde la próxima factura y al vender |
| `priority` | Orden | La más baja primero; cada regla ve lo que dejaron las anteriores; las que juntan van primero; vacío al final |
| `notes` | Notas | Para las personas; el CRM no las lee |
| `wildcard_mode` | Qué cuenta | Vacío: sólo la lista. Todos los productos: no mira la lista, qué no cuenta. Uno más otro: no mira cantidad ni modo |
| `products_pool` | Productos que busca | Lo que cuenta; decorativa con «Todos los productos» |
| `amount_to_pick_condition` | Comparación | Exactamente / Más de |
| `amount_to_pick` | Cuántos | No se usa con «Uno de los que busca, más cualquier otro producto» |
| `mode` | Qué hace | Los reemplaza / Agrega; «Reemplaza uno» no funciona |
| `resulting_product` | Producto resultante | Lo que se cobra; ejemplares de un producto; obligatorio en la práctica |
| `products_not_pool` | Productos que la frenan | Saltea la regla si están o si los armó una regla anterior |
| `ignore_product_bundle` | Paquetes que la saltean | Saltea la regla si coinciden exactamente |
| `choose_one_product` | Producto a reemplazar | Sólo para «Reemplaza uno»; dejarlo vacío |

Los comentarios `TODO: describe this field` y los desactualizados se reemplazan por los textos de ayuda. La ayuda de
`Product.has_implicit_discount` nombraba la opción vieja («Pool OR Any»); ahora dice «las reglas de precio que cuentan
todos los productos».

### 2. Opciones

**Archivo:** `core/choices.py`

| Antes | Ahora |
|---|---|
| Remplazar todos | Los reemplaza por el producto resultante |
| Remplazar uno | Reemplaza uno (no funciona) |
| Agregar nuevo | Agrega el producto resultante |
| Pool OR cualquiera | Todos los productos de la suscripción (no mira la lista) |
| Pool AND cualquiera | Uno de los que busca, más cualquier otro producto |
| Igual que | Exactamente |
| Más grande que | Más de |

Los valores guardados no cambian.

### 3. Ficha del admin

**Archivos:** `core/admin.py` → `PriceRuleAdmin`, `settings.py`

- Secciones: general (activo, orden, notas), «Qué busca», «Qué hace», «Cuándo se saltea» (cerrada) y «Sin uso»
  (cerrada).
- La descripción de la primera sección explica las reglas de precio en dos oraciones y enlaza a
  `settings.PRICE_RULES_HELP_URL`, que por defecto apunta a `docs/en/price_rules.md` en GitHub. Cada instalación lo
  apunta a su propio manual.
- La lista muestra además «Qué cuenta» y «Comparación».

### 4. Documentación

**Archivos:** `docs/en/price_rules.md`, `docs/es/reglas_de_precio.md`

El algoritmo real, paso a paso, con un diagrama de flujo en Mermaid; dónde se llama a `process_products`; el efecto de
un solo descuento porcentual por factura en `calc_price_from_products`; cada campo; las seis reglas de la diaria como
ejemplo; ejemplos verificados corriendo `process_products`, y las trampas.

### 5. Traducciones

**Archivo:** `locale/es/LC_MESSAGES/django.po`

33 entradas agregadas a mano (`makemessages -l es` reescribe miles de líneas), una reemplazada y las siete etiquetas
viejas de las opciones sacadas: nada más las usaba.

## 📁 Archivos modificados

- **`core/models.py`** — etiquetas y textos de ayuda de `PriceRule`; la ayuda de `has_implicit_discount`
- **`core/choices.py`** — las opciones de las reglas de precio
- **`core/admin.py`** — secciones, descripción y enlace, columnas de la lista
- **`settings.py`** — `PRICE_RULES_HELP_URL`
- **`locale/es/LC_MESSAGES/django.po`** — las traducciones
- **`CHANGELOG.md`** — la entrada

## 📁 Archivos creados

- **`core/migrations/0137_pricerule_help_texts.py`** — sólo etiquetas, ayudas y opciones, sin SQL
- **`tests/test_pricerule_help_texts.py`** — todo campo editable está en la ficha, cada uno tiene su ayuda, y la ficha
  enlaza a la URL del setting
- **`docs/en/price_rules.md`**, **`docs/es/reglas_de_precio.md`** — cómo funcionan las reglas de precio

## 📚 Detalles técnicos

Encontrado al leer `process_products`, y documentado en vez de arreglado (it/utopia-crm-ladiaria#231):

- **El modo 2 no funciona:** `products_in_list_and_pool[0][1]` indexa un `Product` y tira `TypeError` cuando una regla
  así se cumple. Ninguna regla de producción de la diaria lo usa.
- **`pool_and_any`, `products_not_pool`, `ignore_product_bundle` y `choose_one_product`** tampoco se usan en producción
  (contado el 2026-12-03).
- **Con `pool_or_any`, `products_pool` no se mira**, y un producto `D`/`P` sin objetivo cuenta como un producto.
- **En los datos de la diaria, una regla sobra** («más de 3» agrega el mismo producto que «más de 2»).

## 🧪 Pruebas manuales

1. **La ficha se explica sola:**
   - Abrir cualquier regla de precio en el admin, en español.
   - **Verificar:** cada campo muestra su ayuda, la ficha está en secciones y la descripción de arriba enlaza a la
     documentación.
2. **El enlace sigue al setting:**
   - Poner `PRICE_RULES_HELP_URL` en `local_settings.py` y recargar la ficha.
   - **Verificar:** el enlace apunta a la URL nueva.
3. **Nada más cambia (caso borde):**
   - Guardar una regla sin tocar nada y mirar el precio de una suscripción con los cinco días de semana.
   - **Verificar:** se guarda como antes y el precio es el mismo.

## 📝 Notas de despliegue

- Migración `0137`: sólo etiquetas, ayudas y opciones (`sqlmigrate` no imprime SQL).
- Compilar las traducciones (`compilemessages`).
- Opcional: `PRICE_RULES_HELP_URL` en `local_settings.py`.

## 🚀 Mejoras futuras

- Sacar lo que no se usa, y el modo 2, que no funciona (it/utopia-crm-ladiaria#231).
- Renombrar `priority` a `order`: no tiene que ver con la prioridad de facturación del producto.

---

- **Fecha:** 2026-12-03
- **Autora:** Tanya Tree + Claude Opus 5.5
- **Rama:** utopia-crm-ladiaria-230-ayuda-reglas-de-precio
- **Tipo:** Mejora de UX
- **Módulos afectados:** core, locale, docs
