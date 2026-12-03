# Se saca el modo «Reemplaza uno» de las reglas de precio

- **Fecha:** 2026-12-03
- **Autora:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#231
- **Tipo:** Refactor (código muerto)
- **Componente:** Core Models, Core Utils (reglas de precio), Core Admin
- **Impacto:** Admin de reglas de precio, modelo de datos (se borra una columna)

## 🎯 Resumen

Al documentar las reglas de precio (it/utopia-crm-ladiaria#230) se vio que el modo 2, «Reemplaza uno», nunca
funcionó: `process_products` hacía `products_in_list_and_pool[0][1]` sobre un `Product`, que tiraba `TypeError` apenas
una regla así se cumplía, y ponía `choose_one_product` en la salida en vez de un producto resultante. Ninguna regla de
producción de la diaria lo usaba. Este cambio saca el modo, su campo `choose_one_product` y su rama en
`process_products`, con una migración que se frena en vez de borrar datos si una instalación tiene una regla que los
usa.

Las otras opciones sin uso (`pool_and_any`, `products_not_pool`, `ignore_product_bundle`) quedan: funcionan como está
documentado.

## ✨ Cambios

### 1. Modelo, opciones y admin

**Archivos:** `core/models.py`, `core/choices.py`, `core/admin.py`

- Se va `PriceRule.choose_one_product`.
- `PRICERULE_MODE_CHOICES` queda con 1 («Los reemplaza») y 3 («Agrega»); un comentario dice que el 2 no se reusa.
- La ayuda de `mode` ya no nombra «Reemplaza uno».
- Se va la sección «Sin uso» de la ficha del admin.

### 2. Cálculo del precio

**Archivo:** `core/utils.py` → `process_products`

Se va la rama `mode == 2`. Los modos 1 y 3 no cambian, así que ningún precio cambia.

### 3. Migración

**Archivo:** `core/migrations/0138_remove_pricerule_replace_one.py`

Primero un `RunPython` tira `RuntimeError`, con los ids de las reglas, si alguna tiene `mode=2` o un
`choose_one_product`. Después borra la columna de `PriceRule` y de su tabla de historial, y actualiza las opciones de
`mode`.

### 4. Documentación y traducciones

**Archivos:** `docs/en/price_rules.md`, `docs/es/reglas_de_precio.md`, `locale/es/LC_MESSAGES/django.po`

La documentación saca el modo 2 del diagrama, de los pasos y de los campos, y muestra las reglas de la diaria después
del cambio de datos del mismo día (ver Notas de despliegue). Se sacan cuatro entradas de traducción y se acorta la
ayuda de `mode`.

## 📁 Archivos modificados

- **`core/models.py`** — se va `choose_one_product`; ayuda de `mode`
- **`core/choices.py`** — se va el modo 2 de las opciones
- **`core/utils.py`** — se va la rama del modo 2 de `process_products`
- **`core/admin.py`** — se va la sección «Sin uso»
- **`locale/es/LC_MESSAGES/django.po`** — las traducciones
- **`tests/test_pricerule_help_texts.py`** — el modo 2 y `choose_one_product` ya no están
- **`docs/en/price_rules.md`**, **`docs/es/reglas_de_precio.md`** — la documentación
- **`CHANGELOG.md`** — la entrada

## 📁 Archivos creados

- **`core/migrations/0138_remove_pricerule_replace_one.py`** — el freno y el borrado de la columna

## 🧪 Pruebas manuales

1. **No cambia nada para las reglas en uso:**
   - Abrir una suscripción con los cinco días de semana y otra con dos productos.
   - **Verificar:** los precios son los mismos que antes.
2. **El freno para la migración (caso borde):**
   - En una base de prueba, poner `mode=2` en una regla y correr `migrate core 0138`.
   - **Verificar:** se frena con `RuntimeError` nombrando la regla, y no se borra nada.

## 📝 Notas de despliegue

- Migración `0138`: borra `choose_one_product_id` de `core_pricerule` y `core_historicalpricerule` (vacía en la
  producción de la diaria, verificado el 2026-12-03).
- El mismo día, en los datos de producción de la diaria (sin código): se desactivó la regla 11 («más de 3 → descuento
  por cantidad desde 3»), porque la 13 agrega el mismo producto cada vez que se cumple la 11, y se vaciaron las listas
  decorativas de las reglas 12 y 13. Un script comparó el precio de todas las suscripciones activas antes y después:
  no cambió ninguno.
- El fixture `core_pricerule` de la diaria sigue los dos cambios (MR de it/utopia-crm-ladiaria).

---

- **Fecha:** 2026-12-03
- **Autora:** Tanya Tree + Claude Opus 5.5
- **Rama:** utopia-crm-ladiaria-231-sacar-reemplaza-uno
- **Tipo:** Refactor
- **Módulos afectados:** core, locale, docs
