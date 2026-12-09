# Liberar las incidencias abiertas de un usuario desde la vista general de gestión de comunidad

- **Fecha:** 2026-12-08
- **Autor:** Tanya Tree + Gemini
- **Ticket:** CRM-8 (Plane)
- **Tipo:** Mejora
- **Componente:** Support, Gestión de Comunidad
- **Impacto:** Gestión de Comunidad, Integridad de Datos, Seguridad

## 🎯 Resumen

Cuando un operador de gestión de comunidad se desactiva en el admin de Django o pierde el permiso `can_access_community_console`, sus incidencias abiertas desaparecían de la vista general del equipo (que sólo consulta usuarios activos con ese permiso) y tampoco volvían al reparto sin asignar del panel de supervisión (que sólo cuenta incidencias con `assigned_to__isnull=True`). Este cambio agrega el botón **«Liberar incidencias»** en `/support/community_manager/overview/` para **Admins** (y superusuarios) con permiso `support.can_manage_community_console`, junto con el bloque **«Incidencias abiertas de personas fuera del equipo»** que lista a usuarios inactivos o sin permiso que aún tienen incidencias abiertas asignadas. Al hacer clic en **«Liberar incidencias»** se abre una pantalla de confirmación con el desglose por categoría y subcategoría —todo marcado por defecto, con opción de destildar categorías o subcategorías puntuales— y al confirmar por `POST` deja sin asignar las incidencias no terminales seleccionadas, registrando el historial por incidencia.

## ✨ Cambios

### 1. Servicio de liberación de incidencias de comunidad

**Archivos:** `support/services/community_issues.py`, `support/services/seller_offboarding.py`

Se extrajeron las consultas compartidas y la liberación atómica a un módulo de servicio dedicado:

```python
@transaction.atomic
def release_user_issues(user, done_by=None, selected_pairs=None):
    """Unassign open (non-terminal) issues for a user, optionally filtered by (category, sub_category_id)."""
```

- `get_gdc_users()` devuelve los usuarios activos con el permiso `can_access_community_console` directo o por grupo.
- `open_issues_assigned_to(user)` filtra `assigned_to=user` excluyendo `status__is_terminal=True` (incluyendo incidencias con `status=None`). Se reutilizó en `support/services/seller_offboarding.py` (`seller_offboarding_preview`) para el aviso de incidencias abiertas de CRM-7.
- `build_user_issues_breakdown(user_issues, today=None, category_dict=None)` agrupa las incidencias abiertas de un usuario por `category` y `sub_category` en una sola consulta, devolviendo totales por rango de fecha y las claves `selection_key` (`"<category_key>:<sub_category_id_or_empty>"`).
- `outside_team_open_issues(gdc_user_ids, today=None)` agrupa en una sola consulta las incidencias abiertas asignadas a cualquier usuario fuera de `gdc_user_ids`, trayendo `is_active` e `is_staff`.
- `parse_category_subcategory_selections()` y `filter_issues_by_pairs()` validan y filtran selecciones `(category_key, sub_category_id)`, contemplando incidencias sin categoría (`None` / `""`) o con `sub_category=None`.
- `release_user_issues()` bloquea las filas alcanzadas con `select_for_update(of=("self",))`, asigna `assigned_to = None`, registra historial por incidencia mediante `bulk_update_with_history` (`default_user=done_by`, `default_change_reason` truncado) y deja traza con `logger.info`.

### 2. Vista general del equipo y bloque fuera del equipo

**Archivos:** `support/views/all_views.py`, `support/templates/community_manager_overview.html`

- Se actualizó `CommunityManagerOverviewView` para calcular el desglose de cada integrante con `build_user_issues_breakdown`, obtener `outside_team_data` y `outside_team_totals`, y exponer `can_release_issues = is_admin(self.request.user)`.
- Se agregó la columna **Acciones** con el botón **«Liberar incidencias»** en la tabla del equipo (visible sólo cuando `can_release_issues` es verdadero y `member.total > 0`). Al ser un enlace `<a>`, el manejador JS existente para expandir filas lo deja navegar directamente.
- Se agregó la tarjeta de advertencia **«Incidencias abiertas de personas fuera del equipo»** fuera de `{% if team_data %}` (para que siga visible incluso si no quedan usuarios activos en GDC), mostrando usuario, insignia de motivo (**Inactivo** o **Sin permiso de la consola**), totales por fecha y el botón **«Liberar incidencias»** para Admins.

### 3. Pantalla de confirmación con selección por categoría y subcategoría

**Archivos:** `support/views/community_manager_release.py`, `support/urls.py`, `support/templates/community_manager_release_confirm.html`

- Se creó `CommunityManagerReleaseIssuesView` en `community_manager/release/<int:user_id>/` (`community_manager_release_issues`), heredando `AdminsOnlyMixin`, `PermissionRequiredMixin` (`support.can_manage_community_console`) y `BreadcrumbsMixin`.
- El `GET` muestra el desglose por categoría y subcategoría sin modificar datos; todas las casillas arrancan marcadas para que liberar todo siga siendo un solo clic al confirmar.
- El `POST` lee `selection_mode` y `selection`. Al destildar categorías o subcategorías, jQuery actualiza en vivo los totales al pie, el estado indeterminado de la categoría y el contador de **«Confirmar liberación (N)»**; una selección vacía o inválida vuelve a renderizar la pantalla con un mensaje de error sin tocar la base de datos.
- Las incidencias terminales, `Issue.manager`, las categorías/subcategorías sin marcar y la cuenta, grupos o permisos del usuario quedan intactos.

### 4. Traducciones al español y suite de tests

**Archivos:** `locale/es/LC_MESSAGES/django.po`, `tests/test_community_manager_release.py`

- Se agregaron las traducciones en español rioplatense (mensajes en singular/plural, etiquetas, textos explicativos y errores de validación) en `locale/es/LC_MESSAGES/django.po` sin commitear archivos `.mo`.
- Se agregaron 17 tests en `tests/test_community_manager_release.py` cubriendo el servicio, los registros de `Issue.history`, selección parcial, casos sin categoría o sin subcategoría, permisos 302/403/200, `GET` vs `POST`, retorno al reparto del panel de supervisión, renderizado sin equipo activo y cantidad constante de consultas en el bloque fuera del equipo.

## 📁 Archivos Modificados

- **`support/services/seller_offboarding.py`** — Reutilización de `open_issues_assigned_to()` en `seller_offboarding_preview()`
- **`support/views/all_views.py`** — Actualización de `CommunityManagerOverviewView` para usar los nuevos helpers del servicio y proveer `outside_team_data`, `outside_team_totals` y `can_release_issues`
- **`support/urls.py`** — Registro de `community_manager_release_issues` (`community_manager/release/<int:user_id>/`)
- **`support/templates/community_manager_overview.html`** — Botón «Liberar incidencias» por fila para Admins, tarjeta «Incidencias abiertas de personas fuera del equipo» y nota en la leyenda
- **`locale/es/LC_MESSAGES/django.po`** — Traducciones al español para todos los textos nuevos de interfaz y servicio

## 📁 Archivos Creados

- **`support/services/community_issues.py`** — Consulta de equipo GDC, desglose de incidencias, agrupación fuera del equipo, parser de selecciones y liberación atómica con `simple_history`
- **`support/views/community_manager_release.py`** — `CommunityManagerReleaseIssuesView` (Admins + `can_manage_community_console`)
- **`support/templates/community_manager_release_confirm.html`** — Pantalla de confirmación con casillas por categoría/subcategoría, totales en vivo y resumen explicativo
- **`tests/test_community_manager_release.py`** — Suite de tests de servicio y vistas para CRM-8

## 📚 Detalles Técnicos

- **Bloqueo de filas con FK nulable:** `open_issues_assigned_to(user)` hace join sobre la relación nulable `support_issuestatus` mediante `.exclude(status__is_terminal=True)`, por lo que `release_user_issues` usa `.select_for_update(of=("self",))` para evitar errores de `FOR UPDATE` sobre outer joins en PostgreSQL.
- **Registro de historial:** `Issue` utiliza `SimpleHistoryAdmin` (`HistoricalRecords`). Usar `bulk_update_with_history(..., ["assigned_to"], default_user=done_by, default_change_reason=reason[:100])` registra cada liberación en `HistoricalIssue` respetando el límite de 100 caracteres de la columna de motivo.
- **Enlaces al filtro de incidencias:** `IssueFilter.assigned_to` restringe sus opciones a `is_staff=True`, por lo que `community_manager_overview.html` enlaza los contadores hacia `list_issues` sólo cuando `member.is_staff` es verdadero y los muestra como texto plano en caso contrario.
- **Cantidad constante de consultas:** `outside_team_open_issues()` ejecuta una sola consulta agrupada sobre `Issue` sin importar cuántos usuarios fuera del equipo existan, verificado por `test_outside_team_uses_constant_query_count`.

## 🧪 Pruebas Manuales

1. **Liberación completa de un usuario inactivo o sin permiso (Admin + `can_manage_community_console`):**
   - Desactivar un usuario de GDC con incidencias abiertas y cerradas en el admin de Django (o quitarle el permiso de la consola) y abrir `/support/community_manager/overview/`.
   - **Verificar:** El usuario aparece en **«Incidencias abiertas de personas fuera del equipo»** con la insignia **Inactivo** (o **Sin permiso de la consola**); al hacer clic en **Liberar incidencias** se abre la pantalla de confirmación con todas las casillas marcadas y sin modificar incidencias en el `GET`.
   - Hacer clic en **Confirmar liberación (N)**; **verificar** que el usuario desaparece del bloque fuera del equipo, el mensaje muestra el total liberado, las incidencias abiertas aparecen sin asignar en `/support/community_manager/`, y tanto las cerradas como `Issue.manager` permanecen intactos.

2. **Liberación parcial por categoría/subcategoría de un integrante activo:**
   - Abrir `/support/community_manager/overview/` y hacer clic en **Liberar incidencias** sobre un integrante activo con incidencias en varias categorías.
   - Destildar una categoría y una subcategoría dentro de otra categoría; **verificar** que la casilla de la categoría padre pasa a estado indeterminado, las filas sin marcar se atenúan y **Total a liberar** / **Confirmar liberación (N)** se actualizan en vivo.
   - Confirmar; **verificar** que sólo las categorías/subcategorías marcadas vuelven al reparto sin asignar mientras las no marcadas siguen asignadas a ese usuario.

3. **Permisos y validación de selección vacía:**
   - Iniciar sesión como administrador de GDC que no pertenezca al grupo `Admins` (ni sea superusuario) y abrir `/support/community_manager/overview/`; **verificar** que ve el bloque fuera del equipo sin el botón **Liberar incidencias** y que al visitar `/support/community_manager/release/<user_id>/` recibe `403 Forbidden`.
   - Como Admin, destildar todas las subcategorías en la pantalla de confirmación; **verificar** que el botón de envío se deshabilita y que un `POST` con `selection_mode=1` vacío vuelve a mostrar la pantalla con error de validación sin liberar incidencias.

## 📝 Notas de Despliegue

- No se requieren migraciones de base de datos.
- Compilar traducciones (`python manage.py compilemessages`) al desplegar para activar los nuevos textos en español.
- Independiente de `CRM-7` (aunque `CRM-7` enlaza a `community_manager_overview` cuando el usuario de un vendedor dado de baja tiene incidencias abiertas).

## 🚀 Mejoras Futuras

- Eventualmente incorporar filtros por rango de fecha de próxima acción (por ejemplo, liberar sólo incidencias vencidas) o por estado de incidencia si el equipo de gestión de comunidad requiere un corte más fino.

## 🎓 Decisiones de Diseño

- **Reutilizar permisos existentes:** Se restringió la liberación a `Admins` (y superusuarios) que además cuenten con `support.can_manage_community_console`, siguiendo el patrón de `BulkReassignIssueStatusView` sin crear nuevos permisos ni migraciones.
- **Casillas por categoría/subcategoría en lugar de matriz por fecha o estado:** Dejar todo seleccionado por defecto mantiene la liberación total en un solo clic y habilita equilibrar carga por área sin complejizar la tabla con una matriz multidimensional.
- **Sin cambios en `UserAdmin`:** La baja de usuarios sigue haciéndose desde el admin de Django, y el bloque de personas fuera del equipo asegura que ninguna incidencia abierta quede oculta ni irrecuperable.

---

- **Fecha:** 2026-12-08
- **Autor:** Tanya Tree + Gemini
- **Branch:** crm-8-liberar-incidencias-overview
- **Tipo de cambio:** Mejora
- **Módulos afectados:** Support
