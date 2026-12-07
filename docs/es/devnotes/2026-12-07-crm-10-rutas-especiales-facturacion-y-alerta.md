# Rutas especiales: se factura lo que se entrega, y el menú avisa cuántas suscripciones hay

- **Fecha:** 2026-12-07
- **Autora:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-10 (Plane)
- **Tipo:** Feature
- **Componente:** Facturación, Logística, menú lateral
- **Impacto:** Facturación, experiencia de uso

## 🎯 Resumen

Un producto en una ruta de `EXCLUDE_ROUTES_FROM_BILLING_LIST` (en la diaria, las rutas especiales 50 a 55: «Mal
dirección», «Muy lejos / no llegamos»…) no se entrega. Hasta ahora `bill_subscription` miraba sólo el producto de mayor
prioridad: si ése estaba en una ruta excluida, rechazaba la suscripción entera, también la parte digital, y si estaba
afuera facturaba todo, también lo que no se entregaba. Nadie se enteraba: en prod había 32 suscripciones Normal así,
algunas desde hacía más de un año.

Martín (distribución) decidió el 07/12/2026: siempre cobrar el digital, y mostrar en el menú cuántas hay en rutas
especiales. Ahora `bill_subscription` deja afuera los productos en rutas excluidas y factura el resto; sólo rechaza la
suscripción si todos sus productos están en rutas excluidas. Lo que pasa con lo atrasado cuando se corrige la ruta es
propio de la diaria y está en `utopia-crm-ladiaria`.

## ✨ Cambios

### 1. La facturación deja afuera los productos en rutas excluidas

**Archivos:** `invoicing/utils.py`, `core/models.py`, `settings.py`

Con `REQUIRE_ROUTE_FOR_BILLING`, como antes:

- `Subscription.get_first_subscription_product_by_priority(exclude_routes)` (nuevo) devuelve el `SubscriptionProduct`
  del primer producto por prioridad, salteando los de esas rutas. `get_billing_data_by_priority(exclude_routes=None)`
  lo usa: la factura toma la dirección y la ruta del primer producto que sí se factura (el digital va al email, ruta
  56). Sin argumento se comporta como antes.
- Si con las rutas excluidas no queda ningún producto, `bill_subscription` levanta el mismo error de siempre («can't be
  billed since it's on route N»), con la ruta del producto de mayor prioridad.
- `Subscription.product_summary(with_pauses, exclude_routes=None)` arma el resumen sin los productos de esas rutas.
  También saca los descuentos (`D`, `P`) cuyo `target_product` desaparece al sacarlos: un descuento sin su producto
  objetivo `calc_price_from_products` lo aplica al total, y un descuento de «lunes a viernes» terminaría descontándose
  del digital. Para saber qué desaparece arma el resumen dos veces (con todo y sin lo excluido), sólo si hay algún
  producto excluido. Un descuento sin `target_product` se sigue aplicando al resto.
- El sobre (`has_envelope`) de un producto en ruta excluida tampoco se cobra.

Cambia también lo que se facturaba de más: una suscripción cuyo producto principal está en una ruta común y otro en una
excluida antes se facturaba entera y ahora sin ese otro. En prod eran 3 al 07/12.

### 2. El menú y la pantalla de rutas muestran cuántas hay

**Archivos:** `logistics/utils.py`, `core/templatetags/core_tags.py`, `templates/components/sidebar_items/_support.html`,
`logistics/views.py`, `logistics/templates/list_routes.html`

- `products_in_excluded_routes()`: los productos de suscripciones activas en rutas excluidas.
- `excluded_routes_summary()`: cada ruta excluida con cuántos productos tiene (`products_count`), en una consulta.
- Tag `subscriptions_in_excluded_routes`: cuántas suscripciones activas tienen alguno. Mismo patrón defensivo que
  `pending_email_takeovers`: un error da 0, nunca rompe la página. Es una consulta por página para quien ve el menú de
  soporte.
- En el menú de soporte, un `badge-danger` con ese número en el título del menú y en Rutas, sólo si es mayor que 0.
- En `list_routes`, arriba, un `callout-danger` con cada ruta excluida, su cantidad de productos (rojo si tiene, gris
  si no) y, para Logística, el enlace a «Rerutear» esa ruta.

### 3. Traducciones

**Archivo:** `locale/es/LC_MESSAGES/django.po`

- «Support» pasa de «Atención al cliente» a «Gestión de comunidad», como pidió Martín. Cambia también el título de las
  pantallas de soporte que usan esa cadena.
- Tres cadenas nuevas para el número del menú y el aviso de rutas.

## 📁 Archivos modificados

- `core/models.py`
- `core/templatetags/core_tags.py`
- `invoicing/utils.py`
- `logistics/utils.py`
- `logistics/views.py`
- `logistics/templates/list_routes.html`
- `templates/components/sidebar_items/_support.html`
- `settings.py` (comentario de `EXCLUDE_ROUTES_FROM_BILLING_LIST`)
- `locale/es/LC_MESSAGES/django.po`
- `tests/test_billing_excluded_routes.py` (nuevo)
- `tests/test_excluded_routes_alert.py` (nuevo)

## 🧪 Tests

```bash
python -W ignore manage.py test --settings=test_settings --keepdb tests.test_billing_excluded_routes \
    tests.test_excluded_routes_alert
```

- Papel en ruta excluida y digital: se factura sólo el digital, con la ruta 56, y la fecha avanza.
- Todo en rutas excluidas: el error de siempre, y la fecha no se mueve.
- Fuera de las rutas excluidas, o sin `REQUIRE_ROUTE_FOR_BILLING`: se factura todo.
- Un descuento cuyo objetivo es el producto excluido no se aplica al digital (sin el cambio, la factura daba 200 en vez
  de 300).
- El contador cuenta suscripciones activas, no inactivas; el resumen da 0 en una ruta vacía; el menú y la página muestran
  el aviso sólo si hay.

Junto con los de `utopia-crm-ladiaria`, pasan los 210 tests de facturación y rutas de los dos repos.

## 📝 Despliegue

- No hay migraciones. Compilar las traducciones.
- Va junto con el MR de `utopia-crm-ladiaria` de CRM-10, que usa `get_billing_data_by_priority(exclude_routes=...)`:
  ese paquete no puede subir antes que este cambio.
- En la diaria hay una corrección única que se corre al subir, antes de la facturación de la noche: está en la devnote
  de ladiaria.

---

**Rama:** `crm-10-rutas-especiales` · **Tipo:** feature · **Módulos:** invoicing, core, logistics
