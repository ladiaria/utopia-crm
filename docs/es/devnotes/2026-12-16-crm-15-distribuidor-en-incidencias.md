# Distribuidor y Rol en Incidencias de Logística y Envíos Especiales

- **Fecha:** 2026-12-16
- **Autor:** Tanya Tree + Gemini 4 Neon
- **Ticket:** CRM-15
- **Tipo:** Funcionalidad
- **Componente:** Support (Incidencias, Filtros, Exportación CSV), Logistics
- **Impacto:** Creación/Edición de Incidencias, Listado y CSV de Incidencias, Historial

## 🎯 Resumen

Se agregaron los campos opcionales `distributor` y `distributor_role` (`Titular` / `Substitute`) en `support.Issue` para registrar qué distribuidor intervino en incidencias de Logística (`L`) y en subcategorías habilitadas de Servicio (`S`), como envíos especiales. Ambos campos se pueden filtrar en el listado de incidencias, se exportan en el CSV y quedan registrados en el historial de cambios.

## ✨ Cambios

### 1. Campos del modelo, opciones y configuración

**Archivos:** `support/choices.py`, `support/models.py`, `settings.py`, `support/migrations/0052_historicalissue_distributor_and_more.py`

- Se agregó `ISSUE_DISTRIBUTOR_ROLES` (`"T"` para Titular, `"S"` para Suplente) en `support/choices.py`.
- Se agregó `ISSUE_DISTRIBUTOR_SUBCATEGORIES = ["special-delivery", "envio-especial"]` en `settings.py` para configurar qué subcategorías de Servicio (`S`) habilitan los campos de distribuidor.
- Se agregaron `distributor` (`ForeignKey("logistics.Distributor", null=True, blank=True, on_delete=models.SET_NULL)`) y `distributor_role` (`CharField`, vacío por defecto) en `Issue`, y se generó la migración `support.0052`. Usar `SET_NULL` garantiza que eliminar un distribuidor nunca borre incidencias en cascada.

```python
distributor = models.ForeignKey(
    "logistics.Distributor",
    verbose_name=_("Distributor"),
    null=True,
    blank=True,
    on_delete=models.SET_NULL,
)
```

### 2. Formularios, validación y admin

**Archivos:** `support/forms.py`, `support/admin.py`

- Se agregaron los helpers `issue_allows_distributor`, `_configure_distributor_field` y `_clean_distributor_fields` para compartir reglas de queryset y limpieza entre `IssueStartForm` e `IssueChangeForm`.
- `IssueStartForm` muestra solo distribuidores activos; `IssueChangeForm` muestra los activos más el distribuidor ya asignado a la incidencia aunque haya pasado a estar inactivo.
- Ambos formularios limpian `distributor` y `distributor_role` cuando la categoría/subcategoría no los admite, y limpian `distributor_role` cuando no hay distribuidor seleccionado.
- Se agregó `"distributor"` a `IssueAdmin.raw_id_fields`, se sumaron `distributor` y `distributor_role` en `IssueAdmin.list_display` (con `list_select_related` y `distributor_role` en `list_filter`), y se habilitó `list_editable = ["distributor_role"]` para modificar el rol directo desde la lista del admin.

### 3. Vistas, filtros, plantillas y traducciones

**Archivos:** `support/views/all_views.py`, `support/filters.py`, `support/templates/new_issue.html`, `support/templates/view_issue.html`, `support/templates/list_issues.html`, `locale/es/LC_MESSAGES/django.po`

- Se expusieron `show_distributor_section` y `distributor_subcategory_ids_json` desde `NewIssueView` e `IssueDetailView` para mostrar la sección de distribuidor en incidencias `L` y alternarla dinámicamente en subcategorías `S` configuradas en `ISSUE_DISTRIBUTOR_SUBCATEGORIES`, con búsqueda vía `Choices.js` y el selector de rol deshabilitado hasta elegir distribuidor.
- Se agregaron los filtros `distributor` y `distributor_role` a `IssueFilter` (cuando `logistics` está instalado), se mostró la columna de distribuidor en `list_issues.html` y se sumaron las columnas `Distributor` y `Distributor role` en `IssueListView.export_csv` usando `select_related("distributor")`.
- Se agregaron las traducciones al español para `"Titular"`, `"Substitute"` y `"Distributor role"` en `locale/es/LC_MESSAGES/django.po`, y se corrigieron las traducciones fuzzy de `Distributor` (`"distribuidor"` / `"distribuidores"`).

## 📁 Archivos Modificados

- **`settings.py`** — Agregado el setting por defecto `ISSUE_DISTRIBUTOR_SUBCATEGORIES`
- **`support/choices.py`** — Agregadas las opciones `ISSUE_DISTRIBUTOR_ROLES`
- **`support/models.py`** — Agregados los campos `distributor` y `distributor_role` en `Issue`
- **`support/forms.py`** — Integración de campos de distribuidor y rol, querysets y validación en `clean()` para `IssueStartForm` e `IssueChangeForm`
- **`support/views/all_views.py`** — Contexto de distribuidor en creación/detalle de incidencias, `select_related("distributor")` en listado y columnas en CSV
- **`support/filters.py`** — Agregados filtros `distributor` y `distributor_role` en `IssueFilter`
- **`support/admin.py`** — Agregado `"distributor"` en `IssueAdmin.raw_id_fields`, expuestos `distributor` y `distributor_role` en `list_display`/`list_filter` y habilitada edición en lista de `distributor_role`
- **`support/templates/new_issue.html`** — Agregada sección de distribuidor con búsqueda y visibilidad dinámica
- **`support/templates/view_issue.html`** — Agregada sección de distribuidor con búsqueda y visibilidad dinámica
- **`support/templates/list_issues.html`** — Agregados filtros de distribuidor/rol y columna de distribuidor en la tabla
- **`locale/es/LC_MESSAGES/django.po`** — Traducciones al español de los textos de rol de distribuidor y corrección de los verbose names `distributor`/`distributors`
- **`tests/factories/logistics_factories.py`** — Agregada `DistributorFactory`
- **`tests/factories/__init__.py`** — Exportada `DistributorFactory`
- **`CHANGELOG.md`** — Entrada agregada para CRM-15

## 📁 Archivos Creados

- **`support/migrations/0052_historicalissue_distributor_and_more.py`** — Migración de esquema para `Issue` e `HistoricalIssue`
- **`tests/test_issue_distributor.py`** — Tests automatizados que cubren visibilidad en formularios, validaciones, preservación de distribuidor inactivo, seguridad `SET_NULL`, filtros, exportación CSV e historial
- **`docs/en/devnotes/2026-12-16-crm-15-issue-distributor.md`** — Devnote en inglés
- **`docs/es/devnotes/2026-12-16-crm-15-distribuidor-en-incidencias.md`** — Traducción al español de esta devnote

## 🧪 Pruebas Manuales

1. **Creación y edición en Logística o Envío especial:**
   - Abrir "Nueva incidencia" en Logística (`L`) o en Servicio (`S`) eligiendo `envio-especial` / `special-delivery`, seleccionar un distribuidor y `Titular` o `Suplente`, y guardar.
   - **Verificar:** Ambos datos quedan guardados en la vista de incidencia, se ven en `list_issues` y salen en el CSV `issues_export.csv`.

2. **Casos borde (opcionalidad y cambio de subcategoría):**
   - Crear una incidencia de Logística dejando vacío el distribuidor, o cambiar en `view_issue` una incidencia de Servicio de `envio-especial` a otra subcategoría.
   - **Verificar:** Crear sin distribuidor funciona, el selector de rol queda deshabilitado sin distribuidor y cambiar de subcategoría limpia ambos campos al guardar.

## 📝 Notas de Despliegue

- Ejecutar `python manage.py migrate` para aplicar `support.0052_historicalissue_distributor_and_more`.
- Ejecutar `python manage.py compilemessages` para compilar las nuevas traducciones al español.
- No hace falta editar `local_settings.py` para `envio-especial`, ya que viene incluido por defecto en `ISSUE_DISTRIBUTOR_SUBCATEGORIES`.

---

- **Fecha:** 2026-12-16
- **Autor:** Tanya Tree + Gemini 4 Neon
- **Branch:** `crm-15-distribuidor-en-incidencias`
- **Tipo de cambio:** Funcionalidad
- **Módulos afectados:** `support`, `logistics`, `locale`, `tests`
