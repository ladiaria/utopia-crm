# Suscripciones corporativas: nacen corporativas, las afiliadas siguen a la principal, y tienen su lista

- **Fecha:** 2026-12-07
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-11 (Plane)
- **Tipo:** Mejora
- **Componente:** Suscripciones, Modelos de core, Soporte
- **Impacto:** Integridad de datos, Experiencia de usuario
- **Sigue a:** [2025-12-16-t988-suscripciones-corporativas-afiliadas.md](2025-12-16-t988-suscripciones-corporativas-afiliadas.md)

## 🎯 Resumen

Una suscripción corporativa (`type="C"`) es un contrato que paga **varias** suscripciones juntas: una suscripción
principal a nombre de quien paga, y una afiliada (`type="A"`, `parent_subscription`) por cada persona que la usa. Al
mirar los datos de producción para CRM-11 apareció que el tipo se usaba para otra cosa: 17 de las 20 corporativas
activas se habían pasado de Normal a Corporativa desde el admin, casi todas con un solo lugar y sin afiliadas. Además,
las afiliadas no dependían de la principal en nada: cada una tenía su propia fecha de fin obligatoria (inicio más
`Product.duration_months`), nada las daba de baja con la principal, y las afiliadas vencidas seguían ocupando lugar.
Este cambio hace que una corporativa nazca corporativa, que las afiliadas duren exactamente lo que dura su principal, y
suma una lista de todas las corporativas con sus lugares y sus afiliadas. Si la facturación nocturna debe tomar las
corporativas queda para una segunda fase, a la espera de la respuesta del equipo de finanzas de la diaria.

## ✨ Cambios

### 1. Una suscripción que ya existe no puede pasar a corporativa ni a afiliada

**Archivo:** `core/forms.py`

`SubscriptionAdminForm.clean_corporate_type_change()`, llamado desde `clean()`, sólo mira los **cambios** de tipo de
una suscripción que ya existe:

- cambiar a `C` o a `A` es un error: una corporativa se crea como tal desde el contacto, y sus afiliadas desde ella;
- una `C` con afiliadas activas no puede cambiar a otro tipo, porque las dejaría sin principal;
- cualquier otro cambio, y editar una suscripción sin cambiarle el tipo, funciona como antes. Las que ya son `C` quedan
  como están.

El error va en el campo `type`. Si está el nuevo setting opcional `CORPORATE_SUBSCRIPTION_DOCS_URL`, el mensaje lleva
un enlace a esa página (armado con `format_html`, así que el mensaje se escapa). Sin el setting, el mensaje va sin
enlace.

### 2. Las afiliadas siguen a su corporativa

**Archivos:** `core/models.py`, `core/signals.py`

Un `pre_save` de `Subscription` guarda cómo estaba una `C` (`end_date`, `active`) en `instance._corporate_before`, y un
`post_save` que sólo actúa con `type="C"` llama a `Subscription.sync_affiliates_with_parent()`:

- **la principal queda inactiva** → se desactivan sus afiliadas activas;
- **la principal recibe una fecha de fin, o se la cambian** → las afiliadas activas reciben la misma, salvo las que ya
  terminan antes (y no tenían la fecha de fin anterior de la principal);
- **a la principal le sacan la fecha de fin** (se canceló la baja) → las afiliadas que tenían esa misma fecha la
  pierden.

Cada afiliada se guarda con `save()` y no con `update()`, para que corran sus propias señales: el historial de
productos y la sincronización con el usuario web, que le saca el acceso. Una corporativa tiene pocas afiliadas.

### 3. A las corporativas y a las afiliadas sólo se les puede dar la baja completa

**Archivos:** `support/views/subscriptions.py`,
`support/templates/contact_detail/tabs/includes/_overview_subscription_list_item.html`,
`support/templates/book_unsubscription.html`

Los flujos de reemplazo (`partial_unsubscription`, `product_change`, `book_additional_product`,
`add_retention_discount`) le ponen fecha de fin a la suscripción vieja y crean una nueva con `updated_from`. En una
corporativa, eso dejaría a las afiliadas colgando de la vieja, que ahora las da de baja (cambio 2). Hasta que alguien
necesite esas operaciones en un contrato corporativo, no se permiten: para cambiarle los productos, se da de baja y se
crea una nueva.

- `corporate_replacement_redirect(request, subscription)` devuelve, para `type` `C` o `A`, una redirección al contacto
  con un mensaje de error, y `None` en otro caso. Las cuatro vistas la llaman apenas cargan la suscripción. Los paquetes
  de customización la llaman desde sus propias versiones de estos flujos.
- La tarjeta de la suscripción oculta «Ofrecer retención» y «Agregar» para `C` y `A`, y la pantalla de baja oculta las
  pestañas «Baja parcial», «Cambio de producto» y «Agregar producto». Los botones de la consola de vendedores quedan
  como están: los frena la vista.

### 4. Afiliadas sin fecha de fin, y sólo las activas ocupan lugar

**Archivos:** `support/forms.py`, `support/views/subscriptions.py`,
`support/templates/subscriptions/affiliate_subscriptions.html`, `core/models.py`,
`core/migrations/0139_alter_product_duration_months.py`

- `AffiliateSubscriptionForm` pierde `end_date`; `AffiliateSubscriptionCreateView.get_initial()` ya no propone una a
  partir de `Product.duration_months`. La pantalla explica en un recuadro que la afiliada dura lo que dura la
  corporativa.
- `get_used_affiliate_slots()` y `get_available_affiliate_slots()` cuentan sólo las afiliadas activas. La vista los usa
  en vez de contar todas las afiliadas a mano.
- A una corporativa inactiva no se le pueden agregar afiliadas (`dispatch` redirige con un error).
- `Product.duration_months` pierde la parte de las corporativas en su `help_text`; por eso hay una migración.

La vista `CorporateSubscriptionCreateView` del base no necesitó cambios: su formulario hereda de `NewSubscriptionForm`,
que no exige fecha de fin.

### 5. Lista y detalle de suscripciones corporativas

**Archivos:** `support/views/corporate_subscriptions.py`, `support/urls.py`, `support/views/__init__.py`,
`support/templates/subscriptions/corporate_subscription_list.html`,
`support/templates/subscriptions/corporate_subscription_detail.html`,
`templates/components/sidebar_items/_support.html`

Una entrada nueva en el menú de Soporte, «Suscripciones corporativas», con el mismo permiso que el alta
(`core.can_add_corporate_subscription`):

- **Lista** (`corporate_subscription_list`, `/support/corporate-subscriptions/`): recuadros con los totales de las
  activas (corporativas, lugares contratados, afiliadas activas, lugares libres); una tabla con contacto, productos,
  inicio, fin («Sin fecha de fin»), frecuencia, precio (`override_price` o «Según productos»), forma de pago, próxima
  facturación (en rojo si está atrasada), contratadas, afiliadas activas, lugares libres y estado. Filtros: activas (por
  defecto) o todas, y búsqueda por nombre del contacto. Paginada de a 50.
- **Detalle** (`corporate_subscription_detail`): los datos de la suscripción, sus afiliadas activas y, aparte, las que
  ya terminaron.

Los conteos salen de una anotación (`Count` filtrado por `active`), así que la lista hace una cantidad fija de
consultas sin importar cuántas filas tenga.

### 6. Traducciones

**Archivo:** `locale/es/LC_MESSAGES/django.po`

Los textos nuevos, agregados a mano al final (correr `makemessages` renumera todo el archivo).

## 📁 Archivos Modificados

- **`core/forms.py`** — `clean_corporate_type_change` en `SubscriptionAdminForm`
- **`core/models.py`** — `sync_affiliates_with_parent`, los lugares cuentan sólo afiliadas
  activas, texto de ayuda de `duration_months`
- **`core/signals.py`** — `pre_save` y `post_save` para las corporativas
- **`support/templates/contact_detail/tabs/includes/_overview_subscription_list_item.html`**,
  **`support/templates/book_unsubscription.html`** — sin botones de reemplazo para corporativas y afiliadas
- **`support/forms.py`** — `AffiliateSubscriptionForm` sin `end_date`
- **`support/views/subscriptions.py`** — `corporate_replacement_redirect` en los cuatro flujos de reemplazo;
  `AffiliateSubscriptionCreateView`: sin fecha de fin propuesta, sin afiliadas
  en una corporativa inactiva, lugares a través de los métodos del modelo
- **`support/templates/subscriptions/affiliate_subscriptions.html`** — sin el campo de fecha de fin, con recuadro
  explicativo
- **`support/urls.py`**, **`support/views/__init__.py`** — las dos vistas nuevas
- **`templates/components/sidebar_items/_support.html`** — entrada del menú
- **`tests/test_retention_address.py`** — su suscripción es `type="N"`: la factory elige el tipo al azar, y la retención
  ya no se permite en `C` ni en `A`
- **`locale/es/LC_MESSAGES/django.po`**, **`CHANGELOG.md`**

## 📁 Archivos Creados

- **`core/migrations/0139_alter_product_duration_months.py`** — sólo cambia el `help_text`
- **`support/views/corporate_subscriptions.py`** — `CorporateSubscriptionListView`, `CorporateSubscriptionDetailView`
- **`support/templates/subscriptions/corporate_subscription_list.html`**
- **`support/templates/subscriptions/corporate_subscription_detail.html`**
- **`tests/test_corporate_subscriptions.py`** — 19 tests: cambios de tipo en el admin y el enlace a la documentación,
  afiliadas que siguen la fecha de fin y la baja de la principal, los cuatro flujos de reemplazo que mandan de vuelta a
  corporativas y afiliadas (y una normal que sigue entrando), lugares,
  permiso de la lista, totales, cantidad fija de consultas, detalle, y sin afiliadas en una corporativa inactiva

## 📚 Detalles Técnicos

- **Por qué señales y no el guardado de cada flujo:** una corporativa se da de baja desde muchos lados (el admin, los
  flujos de baja, las tareas programadas, los paquetes de customización). El `post_save` los agarra a todos. Sólo las
  `type="C"` pagan la consulta extra del `pre_save`.
- **Las afiliadas que ya existen conservan su fecha de fin.** No se migran sus datos: siguen a la principal desde su
  próxima fecha de fin o baja. En producción de la diaria ninguna corporativa tenía afiliadas activas.
- **`QuerySet.update()` no dispara señales:** una corporativa dada de baja con `update()` no da de baja a sus
  afiliadas.

## 🧪 Pruebas Manuales

1. **La principal termina, las afiliadas la siguen:**
   - Crear una corporativa con 3 lugares y agregarle dos afiliadas. La pantalla de afiliadas no tiene fecha de fin.
   - En el admin, ponerle fecha de fin a la corporativa.
   - **Verificar:** las dos afiliadas tienen la misma fecha de fin. Sacarla: **verificar** que la pierden. Desactivar
     la corporativa: **verificar** que las dos afiliadas quedan inactivas.

2. **Cambio de tipo bloqueado:**
   - En el admin, abrir una suscripción Normal y cambiarle el tipo a Corporativa.
   - **Verificar:** el formulario no guarda y el error está en el campo tipo; con `CORPORATE_SUBSCRIPTION_DOCS_URL`
     configurado, lleva el enlace. Cambiarle el tipo a una corporativa con afiliadas activas da el otro error.

3. **Lugares:**
   - Llenar todos los lugares de una corporativa y después desactivar una afiliada.
   - **Verificar:** «Agregar afiliada» vuelve a funcionar y la lista muestra un lugar libre.

4. **Sólo baja completa:**
   - En el contacto de una corporativa, y en el de una de sus afiliadas, mirar la tarjeta de la suscripción y después
     abrir `/support/product_change/<id>/` a mano.
   - **Verificar:** no están los botones «Agregar» ni «Ofrecer retención», la pantalla de baja tiene sólo la pestaña
     «Baja», y la URL vuelve al contacto con el mensaje de error.

5. **Lista:**
   - Entrar a Soporte › Suscripciones corporativas con un usuario sin `can_add_corporate_subscription`: **verificar**
     403 y que no aparece en el menú. Con el permiso: **verificar** los totales y que una próxima facturación atrasada
     aparece en rojo.

## 📝 Notas de Despliegue

- **Requiere migración** (`core.0139`): sólo cambia un `help_text`, no toca datos.
- Compilar las traducciones.
- Setting opcional `CORPORATE_SUBSCRIPTION_DOCS_URL`: la página a la que enlaza el error del admin. la diaria lo apunta
  a su página de la wiki sobre suscripciones corporativas.
- Va junto con el MR del paquete de customización de la diaria para CRM-11 (la pantalla de alta de corporativas).

## 🎓 Decisiones de Diseño

- **Se bloquea sólo el cambio, no el tipo actual.** Las suscripciones que ya pasaron a corporativa quedan como están
  hasta que finanzas decida qué son; bloquear el tipo actual las dejaría sin poder editarse.
- **Se bloquea también `A`:** una afiliada sólo tiene sentido creada desde su corporativa, con `parent_subscription`.
- **Sólo bajas completas (Tanya, 07/12):** pasar las afiliadas y los lugares a una suscripción de reemplazo es código
  que nadie pidió todavía, y el precio de un contrato corporativo quizás haya que renegociarlo igual. Dar de baja y crear
  una nueva es explícito.
- **Sin fecha de fin es recurrente.** Una corporativa era «se factura una sola vez» (fecha de fin obligatoria); sin
  fecha de fin ahora es un contrato que sigue hasta que se da de baja, y sus afiliadas con él.

## 🚀 Mejoras Futuras

- Facturación nocturna de las corporativas (fase 2 de CRM-11, después de que conteste finanzas).
- Si algún día hacen falta cambios de producto o bajas parciales en contratos corporativos, la suscripción nueva tiene
  que quedarse con las afiliadas activas (`parent_subscription`), los lugares y probablemente `override_price`.

---

- **Fecha:** 2026-12-07
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-11-corporativas
- **Tipo de cambio:** Mejora
- **Módulos afectados:** Core, Support, Subscriptions
