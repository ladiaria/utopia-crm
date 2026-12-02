# «Digital» y «Pide dirección» en la ficha del producto

- **Fecha:** 2026-12-02
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#227
- **Tipo:** Mejora de UX
- **Componente:** Admin de core
- **Impacto:** Admin del producto

## 🎯 Resumen

Un hueco que dejó it/utopia-crm-ladiaria#224. Si un producto pide dirección lo decide `Product.needs_address` (ni
digital ni de «Única vez»), pero la ficha del producto no lo mostraba, y `ProductAdmin` nunca tuvo `digital` en sus
`fieldsets`: no se podía marcar un producto como digital desde el admin, y el texto de ayuda que #224 le puso a
`digital` no se veía nunca. La ficha ahora muestra «Digital» y un dato de sólo lectura, «Pide dirección», que dice el
resultado y por qué.

## ✨ Cambios

### 1. «Digital» en la ficha

**Archivo:** `core/admin.py` → `ProductAdmin`

`digital` entra en la sección «Información», después de `type`, y en `list_filter`. Los paquetes de customización que
arman sus secciones a partir de `ProductAdmin.fieldsets` (el `LadiariaProductAdmin` de la diaria) también lo reciben.

### 2. «Pide dirección», de sólo lectura

**Archivo:** `core/admin.py` → `ProductAdmin.needs_address_display`

Un campo de sólo lectura justo después de «Digital», con el motivo en el valor, porque Django no muestra texto de
ayuda en los campos de sólo lectura que son métodos:

| Producto | Muestra |
|---|---|
| Todavía sin guardar | «Se calcula al guardar el producto» |
| Se entrega en papel | «Sí: se entrega en papel» |
| Digital | «No: es digital, se entrega al email» |
| De «Única vez» | «No: es de «Única vez», no se entrega» |

Muestra lo guardado: cambiar «Digital» o «Periodicidad de edición» lo actualiza después de guardar.

### 3. Traducciones

**Archivo:** `locale/es/LC_MESSAGES/django.po`

Cinco textos nuevos, agregados a mano (`makemessages -l es` reescribe miles de líneas).

## 📁 Archivos Modificados

- **`core/admin.py`** — `digital` en las secciones y en el filtro de la lista; `needs_address_display`
- **`locale/es/LC_MESSAGES/django.po`** — los cinco textos

## 📁 Archivos Creados

- **`tests/test_product_admin_needs_address.py`** — «Digital» en la ficha, los tres motivos y la página de alta

## 🧪 Pruebas Manuales

1. **Un curso:**
   - Abrir un producto con periodicidad «Única vez».
   - **Verificar:** «Digital» sin tildar y «Pide dirección» dice «No: es de «Única vez», no se entrega».
2. **Cambiar Digital:**
   - En un producto en papel, tildar «Digital» y guardar.
   - **Verificar:** «Pide dirección» pasa de «Sí» a «No: es digital, se entrega al email».
3. **Producto nuevo:**
   - Abrir «Agregar producto».
   - **Verificar:** «Pide dirección» dice «Se calcula al guardar el producto».

## 📝 Notas de Despliegue

- No se requieren migraciones.
- Compilar las traducciones (`compilemessages`).

---

- **Fecha:** 2026-12-02
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Rama:** utopia-crm-ladiaria-227-digital-en-la-ficha
- **Tipo:** Mejora de UX
- **Módulos afectados:** core (admin), locale
