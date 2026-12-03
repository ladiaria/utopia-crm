# Los textos de «Única vez» ya no dicen que el producto no se entrega

- **Fecha:** 2026-12-02
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#227
- **Tipo:** Mejora de UX
- **Componente:** Modelos de core, Admin de core, Suscripciones
- **Impacto:** Admin del producto, Formulario de suscripción gratis

## 🎯 Resumen

it/utopia-crm-ladiaria#224 y #482 explicaban por qué un producto de «Única vez» no pide dirección con «no se
entrega». Eso vale para un curso, no para un libro o una revista que se venden como única vez: se entregan una vez,
aparte de las entregas de la suscripción, y su dirección va a vivir en un futuro modelo de envíos, no en el producto
de la suscripción. El comportamiento no cambia; los textos ahora dicen que un producto de «Única vez» no pide dirección
**en la suscripción**, y que su entrega, si la tiene, se coordina aparte.

## ✨ Cambios

### 1. Textos

**Archivos:** `core/admin.py`, `core/models.py`, `support/templates/free_subscription_form.html`

| Dónde | Antes | Ahora |
|---|---|---|
| «Pide dirección» (admin del producto) | «No: es de «Única vez», no se entrega» | «No en la suscripción: es de «Única vez». Si se entrega, como una revista, la dirección va aparte» |
| Ayuda de `edition_frequency` | «No se entrega en papel: nunca pide dirección» | «No pide dirección en la suscripción: si hay que entregarlo, como una revista, la entrega se coordina aparte» |
| Formulario de suscripción gratis | «No se entrega, no necesita dirección» | «No pide dirección en la suscripción» |

### 2. Docstrings

**Archivos:** `core/models.py` (`Product.needs_address`), `core/choices.py`

`needs_address` quiere decir «necesita dirección en la suscripción». Un producto de «Única vez» o no se entrega (un
curso) o se entrega aparte (un libro, una revista).

## 📁 Archivos Modificados

- **`core/admin.py`**, **`core/models.py`**, **`core/choices.py`** — textos y docstrings
- **`support/templates/free_subscription_form.html`** — la etiqueta del producto de «Única vez»
- **`locale/es/LC_MESSAGES/django.po`** — los tres textos, a mano
- **`tests/test_product_admin_needs_address.py`** — el texto nuevo

## 📁 Archivos Creados

- **`core/migrations/0133_product_edition_frequency_help_text.py`** — sólo el texto de ayuda

## 🧪 Pruebas Manuales

1. **Un producto de «Única vez» en el admin:**
   - Abrir un producto con periodicidad «Única vez».
   - **Verificar:** «Pide dirección» dice «No en la suscripción: es de «Única vez»…» y la ayuda de la periodicidad
     dice que la entrega se coordina aparte.
2. **Un producto en papel (caso borde, sin cambios):**
   - Abrir un producto de un día de la semana.
   - **Verificar:** «Pide dirección» sigue diciendo «Sí: se entrega en papel».

## 📝 Notas de Despliegue

- Migración `0133`: sólo el texto de ayuda, sin tocar tablas.
- Compilar las traducciones (`compilemessages`).
- Va con el MR de la diaria en la misma rama (sus propios textos); mergear éste primero sólo por coherencia, no hay
  dependencia de código.

---

- **Fecha:** 2026-12-02
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Rama:** utopia-crm-ladiaria-227-texto-unica-vez
- **Tipo:** Mejora de UX
- **Módulos afectados:** core, support, locale
