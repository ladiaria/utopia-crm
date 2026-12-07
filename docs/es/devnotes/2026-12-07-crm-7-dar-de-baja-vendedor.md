# Dar de baja un vendedor: sus contactos vuelven al reparto, sus agendas pasan a otro y se bloquea `internal` en el admin

- **Fecha:** 2026-12-07
- **Autor:** Tanya Tree + Gemini
- **Ticket:** CRM-7 (Plane)
- **Tipo:** Mejora
- **Componente:** Support, Campañas, Admin
- **Impacto:** Gestión de campañas, Integridad de datos, Seguridad

## 🎯 Resumen

Cuando un vendedor deja de trabajar, sus contactos pendientes de campaña y sus llamadas agendadas tienen que volver a circular. Hasta ahora, la pantalla «Liberar contactos de vendedores» liberaba al abrir un `GET` pidiendo sólo `@login_required`, dejaba afuera los cambios de turno (`6` y `7`), listaba sólo vendedores con contactos en estado `1`, ignoraba las agendas pendientes (`Activity`), y desmarcar `internal` en el admin de Django desactivaba al vendedor sin liberar nada. Este cambio reemplaza esa pantalla por **Dar de baja vendedor** (restringida a `Admins` y superusuarios): muestra antes de confirmar qué se va a mover por cada campaña activa, exige elegir un vendedor activo de reemplazo si hay agendas pendientes, ejecuta de forma atómica por `POST`, bloquea `internal` en el admin para vendedores activos y deja intactos los créditos de venta, los registros cerrados y las campañas inactivas.

## ✨ Cambios

### 1. Estados liberables y resoluciones de cierre

**Archivo:** `core/choices.py`

Se agregaron `RELEASABLE_CAMPAIGN_STATUSES` (`OPEN_CAMPAIGN_STATUSES + [CAMPAIGN_STATUS.CONTACTED]`, es decir, estados `1`, `2`, `3`, `6`, `7`) y `CLOSED_CAMPAIGN_RESOLUTIONS` (`SALE_RESOLUTIONS + REJECT_RESOLUTIONS + ("UN", "CW", "LS", "EP")`). Las resoluciones en curso (`None`, `""`, `"CL"`, `"NF"`, `"SC"`, `"SP"`) siguen abiertas y se pueden liberar o reasignar, mientras que las ventas y los cierres quedan protegidos aunque la fila tenga un estado abierto.

### 2. Servicio de baja de vendedor

**Archivo:** `support/services/seller_offboarding.py`

Se implementó la lógica de negocio desacoplada de la vista HTTP:

```python
def seller_offboarding_preview(seller):
    """Devuelve lo que movería dar de baja al vendedor en campañas activas, sin modificar nada."""


@transaction.atomic
def offboard_seller(seller, agenda_seller=None, done_by=None):
    """Libera contactos abiertos sin agenda, reasigna agendas pendientes con su contacto y desmarca internal."""
```

- `seller_offboarding_preview(seller)` agrupa por cada campaña activa (`campaign__active=True`) cuántos `ContactCampaignStatus` abiertos vuelven al reparto (`to_release`), cuántos van emparejados con una agenda pendiente o demorada (`with_agenda`) y cuántas `Activity` pendientes o demoradas (`agendas`) hay, además de `open_issues_count` (incidencias no terminales asignadas a `seller.user`).
- `offboard_seller` captura `agenda_ids`, `reassigned_ccs_ids` y `released_ccs_ids` antes de ejecutar cualquier `update()`, valida `agenda_seller` (obligatorio si hay agendas pendientes, distinto de `seller` y con `internal=True`), ejecuta `.update()` en bloque dentro de `@transaction.atomic`, pasa `internal=False` y deja un `logger.info` de auditoría con todos los IDs afectados y el usuario operador.
- `release_seller_campaign_contacts` implementa la liberación por campaña para una campaña activa puntual, pasando a `seller=None` sólo los contactos abiertos sin agenda pendiente y dejando intactos las agendas y `seller.internal`.

### 3. Vistas, formulario, URLs y contador de reparto

**Archivos:** `support/forms.py`, `support/views/seller_offboarding.py`, `support/views/all_views.py`, `support/urls.py`

- Se agregó `SellerOffboardingForm` en `support/forms.py`, listando vendedores internos activos distintos del vendedor que se da de baja y haciéndolo obligatorio cuando hay agendas pendientes.
- Se reemplazaron las vistas basadas en funciones de `support/views/all_views.py` por `SellerOffboardingListView`, `SellerOffboardingConfirmView` y `ReleaseSellerContactsByCampaignView` en `support/views/seller_offboarding.py`, todas con `AdminsOnlyMixin` (`is_superuser` o grupo `Admins`) y `BreadcrumbsMixin`.
- `ReleaseSellerContactsByCampaignView` rechaza `GET` en la URL de ejecución (`405 Method Not Allowed`) y sólo ejecuta por `POST`. Se conservaron las rutas y nombres de URL existentes en `support/urls.py`.
- Se actualizó `list_campaigns_with_no_seller` en `support/views/all_views.py` para que su columna `count` incluya contactos sin vendedor en estados abiertos con resoluciones en curso (`CL`, `NF`, etc.) en lugar de filtrar `campaign_resolution=None`.

### 4. Protección en `SellerAdmin`

**Archivo:** `support/admin.py`

Se sobrescribieron `get_readonly_fields` y `get_fieldsets` en `SellerAdmin` para que `internal` sea de sólo lectura cuando `obj` existe y `obj.internal` es `True`, mostrando una descripción con enlace directo a `release_seller_contacts` para ese vendedor. Al crear un vendedor o reactivar uno inactivo (`internal=False`), `internal` sigue editable.

### 5. Templates y traducciones al español

**Archivos:** `templates/components/sidebar_items/_campaign_management.html`, `support/templates/campaign_management_menu.html`, `support/templates/release_seller_contacts.html`, `support/templates/seller_offboarding_confirm.html`, `support/templates/release_seller_contacts_by_campaign.html`, `locale/es/LC_MESSAGES/django.po`

- Se restringieron al grupo `Admins` el ítem del menú lateral y la tarjeta de Gestión de campañas, renombrados a «Dar de baja vendedor».
- Se rehizo la pantalla de lista para mostrar todos los vendedores internos activos con sus conteos de contactos abiertos y agendas pendientes.
- Se creó `seller_offboarding_confirm.html` con el desglose por campaña, selector de vendedor para agendas, alerta de incidencias abiertas con enlace a `community_manager_overview` y aviso sobre el efecto en estadísticas de llamados y contactados.
- Se eliminaron los `confirm()` en JS a favor de formularios `POST` explícitos y se agregaron las traducciones en español rioplatense en `locale/es/LC_MESSAGES/django.po` (sin compilar `.mo` en git).

## 📁 Archivos Modificados

- **`core/choices.py`** — Agregados `RELEASABLE_CAMPAIGN_STATUSES` y `CLOSED_CAMPAIGN_RESOLUTIONS`
- **`support/forms.py`** — Agregado `SellerOffboardingForm`
- **`support/views/all_views.py`** — Eliminadas las vistas viejas y actualizado el filtro del contador de contactos sin vendedor en `list_campaigns_with_no_seller`
- **`support/urls.py`** — Conectadas `SellerOffboardingListView`, `SellerOffboardingConfirmView` y `ReleaseSellerContactsByCampaignView`
- **`support/admin.py`** — `SellerAdmin.internal` en sólo lectura cuando es `True`, con enlace a la pantalla de baja
- **`templates/components/sidebar_items/_campaign_management.html`** — Enlace restringido a `Admins`, etiqueta e ícono actualizados
- **`support/templates/campaign_management_menu.html`** — Tarjeta restringida a `Admins` con textos actualizados
- **`support/templates/release_seller_contacts.html`** — Lista AdminLTE de vendedores activos con conteos de contactos y agendas
- **`support/templates/release_seller_contacts_by_campaign.html`** — Liberación por campaña mediante formularios `POST` con conteo de agendas
- **`locale/es/LC_MESSAGES/django.po`** — Traducciones al español de todas las cadenas nuevas y modificadas
- **`docs/es/plans/2026-12-04-crm-7-dar-de-baja-vendedor.md`** — Actualizado con la verificación en producción y el alcance confirmado

## 📁 Archivos Creados

- **`support/services/__init__.py`** — Paquete `support.services`
- **`support/services/seller_offboarding.py`** — Servicio de vista previa, baja atómica y liberación por campaña
- **`support/views/seller_offboarding.py`** — `AdminsOnlyMixin` y vistas CBV de baja
- **`support/templates/seller_offboarding_confirm.html`** — Pantalla de confirmación de baja
- **`tests/test_seller_offboarding.py`** — Tests unitarios y de integración para servicio, vistas, permisos, contador de reparto y `SellerAdmin`

## 📚 Detalles Técnicos

- **Verificación previa en producción:** La consulta de sólo lectura en producción mostró que casi todos los contactos abiertos en estados `2` y `3` tienen resoluciones en curso (`CL`, `NF`, `SC`, `SP`), por lo que filtrar `campaign_resolution__isnull=True` los habría dejado afuera. También confirmó que en campañas activas había sólo 3 contactos en estado `2` (`SC`) sin agenda pendiente, por lo que mantienen el estado `2` al liberarse.
- **Orden de consultas en `offboard_seller`:** Se materializan `agenda_ids`, `reassigned_ccs_ids` y `released_ccs_ids` antes de ejecutar ningún `.update()` para que actualizar `Activity.seller` no altere el `Exists` usado para emparejar contactos con agendas.
- **Sin conteos cartesianos:** `SellerOffboardingListView` calcula los contactos abiertos y las agendas pendientes con dos consultas agrupadas separadas por `seller_id`, evitando el producto cartesiano de anotar dos relaciones inversas en el mismo queryset.

## 🧪 Pruebas Manuales

1. **Flujo completo de baja (usuario Admin):**
   - Ir a Gestión de campañas › Dar de baja vendedor y elegir un vendedor activo con contactos abiertos (estados `1`, `2`, `3`, `6`, `7` con `None`/`CL`/`NF`), agendas pendientes e incidencias abiertas en su usuario.
   - **Verificar:** El `GET` muestra la tabla por campaña, el aviso de incidencias con link a `community_manager_overview` y el selector de vendedor destino sin modificar nada en base de datos.
   - Enviar sin elegir vendedor destino; **verificar** que valida y no modifica nada.
   - Elegir un vendedor destino activo y confirmar; **verificar** que los contactos abiertos sin agenda quedan con `seller=None` (y se cuentan en «Asignar contactos a vendedores»), las agendas pendientes y sus contactos de campaña pasan al vendedor destino, el vendedor queda con `internal=False`, y `SubscriptionProduct.seller`, `SalesRecord`, estados cerrados y campañas inactivas no cambian.
2. **Permisos y casos borde en `SellerAdmin`:**
   - Entrar con un usuario staff que no esté en `Admins` a `/support/release_seller_contacts/`; **verificar** `403 Forbidden`.
   - Abrir un vendedor activo (`internal=True`) en el admin de Django; **verificar** que `internal` es de sólo lectura y muestra el enlace a la pantalla de baja, mientras que al crear un vendedor nuevo o editar uno inactivo (`internal=False`) sigue editable.

## 📝 Notas de Despliegue

- No se requieren migraciones de base de datos.
- Compilar las traducciones (`python manage.py compilemessages`) al desplegar para que tomen efecto los textos nuevos en español.
- Quedan en tareas separadas `CRM-8` (liberar incidencias desde el overview de gestión de comunidad) y la baja de `VendedorWhatsApp` en `utopia-crm-ladiaria`.

## 🎓 Decisiones de Diseño

- **Sólo campañas activas:** Se limita el alcance a `campaign__active=True` tanto en contactos como en agendas para no tocar campañas históricas inactivas.
- **Exclusión de resoluciones de cierre:** Excluir `CLOSED_CAMPAIGN_RESOLUTIONS` en vez de exigir `campaign_resolution__isnull=True` permite liberar y reasignar correctamente contactos abiertos con `CL`, `NF`, `SC` o `SP`.

---

- **Fecha:** 2026-12-07
- **Autor:** Tanya Tree + Gemini
- **Branch:** crm-7-dar-de-baja-vendedor
- **Tipo de cambio:** Mejora
- **Módulos afectados:** Core, Support
