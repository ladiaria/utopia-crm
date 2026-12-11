# Dar de baja vendedor: permiso propio en lugar de grupo Admins fijo

- **Fecha:** 2026-12-11
- **Autor:** Tanya Tree + Gemini
- **Ticket:** CRM-37 (Plane)
- **Tipo:** Mejora
- **Componente:** Support (baja de vendedores), Permisos
- **Impacto:** Control de acceso, interfaz de Gestión de campañas

## 🎯 Resumen

Se reemplazó el chequeo fijo al grupo `Admins` en las vistas de baja de vendedores y liberación de contactos por campaña (`release_seller_contacts` y `release_seller_contacts_by_campaign`, introducidas en `CRM-7`) por un permiso propio de Django, `support.can_offboard_seller`. Esto permite habilitar la herramienta a `Managers` y `Admins` (o a usuarios puntuales) mediante permisos estándar de Django manteniendo el acceso automático para superusuarios activos.

## ✨ Cambios

### 1. Permiso propio en `Seller`

**Archivos:** `support/models.py`, `support/migrations/0051_alter_seller_options.py`, `locale/es/LC_MESSAGES/django.po`

- Se agregó `("can_offboard_seller", _("Can offboard sellers and release their contacts"))` a `Seller.Meta.permissions`.
- Se generó la migración de esquema `support/migrations/0051_alter_seller_options.py` usando `--settings=migration_settings`.
- Se agregó la traducción al español (`"Puede dar de baja vendedores y liberar sus contactos"`) en `locale/es/LC_MESSAGES/django.po`.

### 2. Vistas basadas en permiso

**Archivo:** `support/views/seller_offboarding.py`

- Se agregó `SellerOffboardingPermissionMixin(LoginRequiredMixin, PermissionRequiredMixin)` con `permission_required = "support.can_offboard_seller"`.
- Se cambiaron `SellerOffboardingListView`, `SellerOffboardingConfirmView` y `ReleaseSellerContactsByCampaignView` para heredar de `SellerOffboardingPermissionMixin` en lugar de `AdminsOnlyMixin`.
- Se mantuvo `AdminsOnlyMixin` sin cambios en el módulo porque todavía lo importan `community_manager_release.py`, `issue_release_log.py` e `issue_history.py`.

```python
class SellerOffboardingPermissionMixin(LoginRequiredMixin, PermissionRequiredMixin):
    permission_required = "support.can_offboard_seller"
```

### 3. Visibilidad en sidebar y menú de Gestión de campañas

**Archivos:** `templates/components/sidebar_items/_campaign_management.html`, `support/templates/campaign_management_menu.html`

- Se reemplazó `request.user|in_group_exclusive:"Admins"` por `perms.support.can_offboard_seller` tanto en el enlace del sidebar como en la tarjeta «Dar de baja vendedor» del menú de Gestión de campañas.

### 4. Fixture de grupos por defecto y tests

**Archivos:** `fixtures/default_groups.json`, `tests/test_seller_offboarding.py`, `tests/test_access_checks.py`

- Se agregó `["can_offboard_seller", "support", "seller"]` a los grupos `Managers` y `Admins` en `fixtures/default_groups.json`.
- Se actualizó `SellerOffboardingViewsTestCase` para verificar que usuarios anónimos reciben `302`, usuarios staff sin permiso reciben `403`, y `Admins`, `Managers`, usuarios con permiso directo y superusuarios reciben `200` (y ven la tarjeta en Gestión de campañas cuando tienen acceso al menú).
- Se agregó cobertura en `TestCampaignManagementSidebar` para la visibilidad en sidebar y tarjeta del menú con y sin `support.can_offboard_seller`, y para superusuarios.

## 📁 Archivos Modificados

- **`support/models.py`** — Se agregó el permiso `can_offboard_seller` en `Seller.Meta`
- **`support/views/seller_offboarding.py`** — Se reemplazó `AdminsOnlyMixin` por `SellerOffboardingPermissionMixin` en las tres vistas de baja de vendedores
- **`templates/components/sidebar_items/_campaign_management.html`** — Se chequea `perms.support.can_offboard_seller` para el enlace del sidebar
- **`support/templates/campaign_management_menu.html`** — Se chequea `perms.support.can_offboard_seller` para la tarjeta «Dar de baja vendedor»
- **`fixtures/default_groups.json`** — Se otorgó `support.can_offboard_seller` a `Managers` y `Admins`
- **`locale/es/LC_MESSAGES/django.po`** — Se tradujo la etiqueta del nuevo permiso al español
- **`tests/test_seller_offboarding.py`** — Se actualizaron los tests de acceso a vistas y menú para el nuevo permiso
- **`tests/test_access_checks.py`** — Se agregaron tests de sidebar y tarjeta del menú para `can_offboard_seller` y superusuarios
- **`CHANGELOG.md`** — Se documentó el cambio bajo `v0.5.1`

## 📁 Archivos Creados

- **`support/migrations/0051_alter_seller_options.py`** — Migración de esquema que agrega el permiso `can_offboard_seller` a `Seller`
- **`docs/en/devnotes/2026-12-11-crm-37-seller-offboarding-permission.md`** — Devnote en inglés
- **`docs/es/devnotes/2026-12-11-crm-37-permiso-dar-de-baja-vendedor.md`** — Esta devnote en español

## 📚 Detalles Técnicos

- **Acceso de superusuarios:** `PermissionRequiredMixin` de Django (y `perms.support.can_offboard_seller` en templates) delegan en `user.has_perm(...)`, que siempre devuelve `True` para superusuarios activos sin necesidad de filas explícitas de grupo o permiso.
- **Compatibilidad de `AdminsOnlyMixin`:** Otras vistas (`CommunityManagerReleaseIssuesView`, `IssueReleaseLogPermissionMixin`, `IssueHistoryView`) siguen usando `AdminsOnlyMixin`, por lo que se conservó sin cambios.
- **Sin migración de datos de grupos:** Como `utopia-crm` base no administra grupos de instalación por migraciones (y `post_migrate` crea las filas de `auth.Permission` recién al terminar todas las migraciones), la asignación a grupos se maneja mediante `fixtures/default_groups.json` para instalaciones nuevas y desde el admin de Django en despliegues existentes.

## 🧪 Pruebas Manuales

1. **Usuario autorizado (`Managers` / `Admins` con permiso, o superusuario):**
   - Iniciar sesión con un usuario de `Managers` (o `Admins`) que tenga `support.can_offboard_seller`, o como superusuario.
   - Abrir Gestión de campañas y el menú lateral.
   - **Verificar:** La tarjeta «Dar de baja vendedor» y la entrada del sidebar están visibles, y `/support/release_seller_contacts/`, `/support/release_seller_contacts/<id>/` y `/support/release_seller_contacts_by_campaign/<id>/` responden `200 OK`.

2. **Usuario staff sin permiso / usuario anónimo (caso borde):**
   - Iniciar sesión con un usuario staff sin `support.can_offboard_seller` (incluso si está en `Admins` o `Managers` antes de asignar el permiso).
   - Abrir Gestión de campañas y visitar `/support/release_seller_contacts/` directamente.
   - **Verificar:** La tarjeta y el enlace del sidebar no se muestran, y al visitar cualquier URL de baja de vendedor devuelve `403 Forbidden` (`302` a login si no está autenticado).

## 📝 Notas de Despliegue

- Ejecutar `python manage.py migrate` para aplicar `support.0051_alter_seller_options` (crea `support.can_offboard_seller` en `post_migrate`).
- Ejecutar `python manage.py compilemessages` para compilar la traducción del nuevo permiso.
- En el admin de Django, asignar `support | seller | Puede dar de baja vendedores y liberar sus contactos` (`can_offboard_seller`) a los grupos `Managers` y `Admins`.
- Seguimiento luego del merge: actualizar `ladiaria_groups.json` y `usuarios_y_permisos.py` en `utopia-crm-ladiaria`.

---

- **Fecha:** 2026-12-11
- **Autor:** Tanya Tree + Gemini
- **Branch:** `crm-37-permiso-dar-de-baja-vendedor`
- **Tipo de cambio:** Mejora
- **Módulos afectados:** `support`, `templates`, `fixtures`, `locale`, `tests`
