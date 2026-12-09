# Historial legible de una incidencia y registro de las liberaciones de incidencias

- **Fecha:** 2026-12-09
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-25 (Plane)
- **Tipo:** Mejora
- **Componente:** Soporte, Gestión de comunidad
- **Impacto:** Gestión de comunidad, Trazabilidad, Experiencia de Usuario

## 🎯 Resumen

Después de liberar las incidencias abiertas de un usuario con la acción de CRM-8, no había una forma fácil de comprobar qué había pasado. El historial del admin de Django de una incidencia (`/admin/support/issue/<id>/history/`) tiene el registro, pero `templates/admin/object_history.html` le aplica DataTables sin un orden, así que las filas quedan ordenadas alfabéticamente por la primera columna, y simple-history muestra una clave foránea vaciada como `Deleted usuario (pk=None)`. Tampoco había nada que listara qué incidencias había tocado una liberación. Este cambio agrega una **pantalla de historial legible** para una incidencia (lo más nuevo primero, antes → después con valores legibles, y el motivo del cambio) enlazada desde la pantalla de la incidencia, y un modelo **`IssueReleaseLog`** que escribe `release_user_issues()`, con pantallas de lista y detalle (más CSV) a las que se llega desde la vista general del equipo. Las dos son para `Admins` y superusuarios; las pantallas del registro también exigen `support.can_manage_community_console`, como la liberación.

## ✨ Cambios

### 1. Servicio y pantalla del historial de una incidencia

**Archivos:** `support/services/issue_history.py`, `support/views/issue_history.py`, `support/templates/issue_history.html`, `support/urls.py`

- `issue_history_entries(issue)` lee `issue.history` una sola vez (ordenado por `history_date`, `history_id`), compara cada registro con el anterior **en memoria** y devuelve las entradas de la más nueva a la más vieja:

```python
{"date": ..., "user": "Nombre Completo (usuario)" or None, "type": "+" | "~" | "-",
 "reason": record.history_change_reason, "changes": [{"field", "old", "new", "long_text"}]}
```

- Se siguen todos los campos concretos de `Issue` salvo `id`, `date_created` y `date_modified` (este último cambia en cada guardado).
- Los valores se muestran legibles: las claves foráneas se resuelven con **una consulta `in_bulk` por modelo relacionado** (los usuarios como `Nombre Completo (usuario)`, una fila que ya no existe como `#<id> (borrado)`), las opciones muestran su etiqueta, los booleanos Sí/No y las fechas en `SHORT_DATE_FORMAT`.
- `""` y `None` se consideran el mismo valor, así que un campo que pasa de `None` a `""` no se informa como cambio.
- Una creación (`+`) lista los valores con los que se creó la incidencia. Un guardado que no cambió ningún campo seguido muestra «Guardada sin cambios».
- Los campos de texto largo (`progress`, `notes`, `answer_2`) muestran el texto nuevo completo y el anterior dentro de un `<details>` plegado.
- `IssueHistoryView` (`view_issue/<int:issue_id>/history/`, nombre `issue_history`) usa `AdminsOnlyMixin`: sólo Admins y superusuarios.

### 2. Botón de historial en la pantalla de la incidencia

**Archivos:** `support/views/all_views.py`, `support/templates/view_issue.html`

- `IssueDetailView` expone `can_view_history = is_admin(request.user)`, y la barra de arriba muestra un botón **Historial** cuando es verdadero.

### 3. Registro de liberaciones de incidencias

**Archivos:** `support/models.py`, `support/migrations/0049_issuereleaselog.py`, `support/services/community_issues.py`

- Nuevo modelo `IssueReleaseLog`: `date`, `done_by`, `released_user` (los dos `SET_NULL`), `released_username` (guardado como texto por si se borra el usuario), `issues` (M2M a `Issue`, `related_name="release_logs"`), `issue_count` y `selected_pairs` (JSON, `null` cuando se liberó todo).
- `release_user_issues()` crea el registro dentro de su bloque `transaction.atomic`, justo después de `bulk_update_with_history`, y sólo cuando se liberó algo. Lo que devuelve no cambia.
- `describe_selected_pairs(pairs)` convierte el `[[category, sub_category_id], ...]` guardado en etiquetas «Categoría / Subcategoría».

### 4. Pantallas del registro de liberaciones

**Archivos:** `support/views/issue_release_log.py`, `support/templates/issue_release_log_list.html`, `support/templates/issue_release_log_detail.html`, `support/templates/community_manager_overview.html`, `support/urls.py`

- `IssueReleaseLogListView` (`community_manager/releases/`, nombre `issue_release_log_list`): todas las liberaciones, de la más nueva a la más vieja, 50 por página (`?p=`), con de quién eran las incidencias, quién las liberó, cuántas y la selección.
- `IssueReleaseLogDetailView` (`community_manager/releases/<int:release_log_id>/`, nombre `issue_release_log_detail`): las incidencias liberadas con su estado, asignación y fecha de próxima acción **actuales**, y cuántas ya se volvieron a asignar. `?format=csv` descarga la misma lista.
- Las dos vistas usan `AdminsOnlyMixin` + `PermissionRequiredMixin` (`support.can_manage_community_console`), los mismos chequeos que `CommunityManagerReleaseIssuesView`.
- La cabecera de la vista general del equipo muestra un botón **Liberaciones de incidencias** cuando `can_release_issues` es verdadero.

### 5. Traducciones y tests

**Archivos:** `locale/es/LC_MESSAGES/django.po`, `tests/test_issue_history.py`, `tests/test_issue_release_log.py`

- Traducciones al español agregadas a mano. `Created`, `Deleted` y `Current status` ya tenían traducciones que acá no sirven («Creado», «Se borran», «Contacto actual»), así que las pantallas nuevas usan msgids propios (`Issue created`, `Issue deleted`, `Status now`).
- 7 tests del historial (diferencias, creación, `""`/`None`, texto largo, permisos, botón) y 6 del registro (contenido del registro, selección parcial, nada liberado, lista/detalle, CSV, permisos). Los 17 tests de CRM-8 siguen pasando.

## 📁 Archivos Modificados

- **`support/models.py`** — Modelo `IssueReleaseLog`
- **`support/services/community_issues.py`** — Escribe el registro de la liberación; `describe_selected_pairs()`
- **`support/views/all_views.py`** — `can_view_history` en `IssueDetailView`
- **`support/templates/view_issue.html`** — Botón Historial
- **`support/templates/community_manager_overview.html`** — Botón Liberaciones de incidencias
- **`support/urls.py`** — `issue_history`, `issue_release_log_list`, `issue_release_log_detail`
- **`locale/es/LC_MESSAGES/django.po`** — Traducciones al español

## 📁 Archivos Creados

- **`support/services/issue_history.py`** — Diferencias legibles entre los registros históricos de una incidencia
- **`support/views/issue_history.py`** — `IssueHistoryView`
- **`support/templates/issue_history.html`** — Pantalla del historial
- **`support/views/issue_release_log.py`** — Lista, detalle y CSV del registro de liberaciones
- **`support/templates/issue_release_log_list.html`** — Lista de liberaciones
- **`support/templates/issue_release_log_detail.html`** — Incidencias de una liberación
- **`support/migrations/0049_issuereleaselog.py`** — Crea `IssueReleaseLog`
- **`tests/test_issue_history.py`**, **`tests/test_issue_release_log.py`** — Tests

## 📚 Detalles Técnicos

- **Sin N+1 en el historial:** una consulta para los registros históricos (con `history_user`) y después un `in_bulk` por cada modelo relacionado que aparece en ellos.
- **El registro y el historial se complementan:** el historial guarda el rastro de cada incidencia (`history_change_reason` «Incidencias abiertas liberadas de <usuario>») y el registro responde «qué incidencias incluyó esta liberación» con una sola consulta a la M2M.
- **Las liberaciones anteriores no se cargan hacia atrás:** se pueden seguir encontrando en el historial de cada incidencia, por su motivo de cambio.

## 🧪 Pruebas Manuales

1. **Liberar y comprobarlo (caso exitoso):**
   - Como Admin con `can_manage_community_console`, liberar las incidencias abiertas de un usuario desde **Vista general del equipo**.
   - Hacer clic en **Liberaciones de incidencias** en la cabecera. **Verificar:** la liberación aparece primera en la lista, con el usuario, la cantidad y «Todas las abiertas».
   - Abrir **Ver incidencias**. **Verificar:** están todas las incidencias liberadas, sin asignar; asignar una desde el tablero y recargar: aparece el nuevo asignado y «Ya asignadas de nuevo: 1». **Descargar CSV** trae las mismas filas.
   - Abrir una de esas incidencias y hacer clic en **Historial**. **Verificar:** la fila más nueva muestra quién la liberó, «Asignado a: <usuario> → (vacío)» y el motivo.

2. **Casos borde:**
   - Liberar sólo una subcategoría. **Verificar:** el registro muestra «Categoría / Subcategoría» en **Qué se liberó**.
   - Liberar a un usuario sin incidencias abiertas. **Verificar:** no se crea ningún registro.
   - Entrar como administrador de GDC que no está en Admins. **Verificar:** no aparece el botón Historial en la incidencia ni el de Liberaciones de incidencias, y las tres URLs nuevas responden 403.
   - Abrir el historial de una incidencia a la que se le editó el progreso. **Verificar:** se ve el texto nuevo y el anterior queda en «Antes».

## 📝 Notas de Despliegue

- **Se requiere migración:** `python manage.py migrate` (`support.0049_issuereleaselog`). Hasta que corra, liberar incidencias da error porque la tabla del registro no existe.
- Compilar las traducciones (`python manage.py compilemessages`).

## 🚀 Mejoras Futuras

- Usar la misma pantalla de historial para otros modelos que tienen `HistoricalRecords` (suscripciones, contactos).
- Registrar de la misma forma la baja de vendedores de CRM-7 (contactos de campaña liberados y agendas reasignadas).

## 🎓 Decisiones de Diseño

- **Una pantalla del CRM en vez de arreglar el historial del admin:** la página del admin es genérica y sus filas las arma simple-history; una pantalla propia puede mostrar valores legibles, el motivo y los textos largos sin parchear las plantillas del paquete.
- **Un modelo en vez de buscar en el historial por el motivo:** el motivo se guarda traducido y cortado a 100 caracteres, así que agrupar los registros históricos por él para reconstruir una liberación sería frágil.

---

- **Fecha:** 2026-12-09
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-25-historial-incidencia
- **Tipo de cambio:** Mejora
- **Módulos afectados:** Soporte
