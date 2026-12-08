# CRM-8 — Liberar las incidencias abiertas de un usuario desde el overview de gestión de comunidad

**Repo:** `utopia-crm` — app `support`
**Tarea:** Plane `CRM-8` (rama `crm-8-liberar-incidencias-overview`)
**Relacionada:** `CRM-7` (dar de baja un vendedor)
**Pedido:** Martín, 2026-12-04

## Resumen

Cuando alguien de gestión de comunidad deja el equipo, sus incidencias abiertas tienen que volver al reparto. Se hace
desde el overview (`/support/community_manager/overview/`), que es donde se ve la carga de cada persona: un botón para
liberar las incidencias de alguien, y un bloque con las de quienes ya no están en el equipo.

No se toca el admin de usuarios de Django: la baja del usuario se sigue haciendo ahí.

Sólo el grupo **Admins**, por ahora sin permiso nuevo (decisión de Tanya, 2026-12-04).

## Situación actual

- `CommunityManagerOverviewView._get_gdc_users` (`support/views/all_views.py:1192`) lista sólo usuarios con
  `is_active=True` y el permiso `can_access_community_console` (directo o por grupo).
- El dashboard y la pantalla de reparto (`all_views.py:881` y `:987`) toman sólo incidencias con
  `assigned_to__isnull=True` y estado no terminal.

Entonces una incidencia abierta asignada a alguien **inactivo o sin el permiso** no aparece en el overview ni en el
reparto. Nadie la ve.

## Qué se libera y qué no

| Campo | Acción | Criterio |
| --- | --- | --- |
| `Issue.assigned_to` | `None` | `assigned_to=<usuario>` y `status.is_terminal` distinto de `True` (incluye las que no tienen estado, como hoy el dashboard) |
| Incidencias con estado terminal | **no se tocan** | Quedan a nombre de quien las resolvió |
| `Issue.manager` | **no se toca** | — |
| `User.is_active`, grupos, permisos | **no se tocan** | — |

`Issue` tiene `SimpleHistory` (el admin es `SimpleHistoryAdmin`): con `update()` en bloque no queda historial. Ver
«Registro».

## Diseño

### Lógica

Una función en `support/` (junto al servicio de `CRM-7` si ya existe, o en `support/utils.py`):

```python
def open_issues_assigned_to(user):
    return Issue.objects.filter(assigned_to=user).exclude(status__is_terminal=True)


def release_user_issues(user, done_by):
    """Deja sin asignar las incidencias abiertas del usuario. Devuelve los ids."""
```

La primera la reusan el overview, el bloque nuevo y la pantalla de baja del vendedor de `CRM-7` (para el aviso con
link).

### Registro

Para que quede historial por incidencia, ver primero si `simple_history` ya se usa en bloque en el repo
(`bulk_update_with_history`). Si está disponible, usarla con `default_user=done_by` y un `default_change_reason`. Si
no, `update()` y un `logger.info` con el usuario, quién lo hizo y los ids, como en `CRM-7`.

### Overview

En `CommunityManagerOverviewView`:

1. **Botón «Liberar incidencias»** en cada fila del equipo, visible sólo para Admins y sólo si la persona tiene
   incidencias abiertas. Lleva a la pantalla de confirmación.
2. **Bloque «Incidencias abiertas de personas fuera del equipo»**, debajo de la tabla del equipo: usuarios con
   incidencias abiertas asignadas que no están en `_get_gdc_users()`. Una sola consulta agrupada:

   ```python
   Issue.objects.exclude(status__is_terminal=True)
       .filter(assigned_to__isnull=False)
       .exclude(assigned_to__in=gdc_users)
       .values("assigned_to", "assigned_to__username", "assigned_to__is_active")
       .annotate(total=Count("id"))
   ```

   Con columna «motivo» (inactivo / sin permiso de la consola), el total y el botón. Si no hay nadie, el bloque no se
   muestra. Visible para todos los que ven el overview; el botón, sólo para Admins.

De paso, el overview hoy hace varias consultas por usuario (`all_views.py:1214` y siguientes). No se toca en esta
tarea, salvo que el bloque nuevo lo empeore: medir antes y después con `django-debug-toolbar` o `assertNumQueries`.

### Pantalla de confirmación

`community_manager/release/<user_id>/`, CBV con `BreadcrumbsMixin` (Inicio › Gestión de comunidad › Equipo › Liberar):

- GET: el usuario, el total de incidencias abiertas y el desglose por categoría y subcategoría (el mismo que arma el
  overview), y un botón «Liberar».
- POST: `release_user_issues`, mensaje con el total y redirección al overview.

### Permisos

Como `bulk_reassign_status.py:43`: `user.is_superuser or user.groups.filter(name="Admins").exists()`. La pantalla de
confirmación además pide lo mismo que el overview (`support.can_manage_community_console`). Sin permiso nuevo ni
migración.

## Template

En `community_manager_overview.html`: el botón en la fila (`btn btn-sm btn-outline-warning`, ícono `fa-user-minus` o
similar) y el bloque nuevo como `card` con `card-warning`. La confirmación, un template nuevo en `card`. Textos en
inglés con `{% trans %}` y traducciones en `locale/es`. Sin `.mo` en el commit.

## Tests

En `tests/test_community_manager_release.py`. Las incidencias se construyen a mano (asignadas a un usuario de prueba,
con estado terminal y no terminal), con las fixtures de estados de incidencia si están en el base.

1. Libera sólo las no terminales del usuario; las terminales y las de otros usuarios no cambian.
2. GET no cambia nada; POST sí.
3. Un usuario que no es Admins recibe 403 en la confirmación y no ve el botón.
4. El bloque nuevo lista a un usuario inactivo con incidencias abiertas y a uno activo sin el permiso; no lista a
   alguien del equipo ni a alguien sin incidencias abiertas.
5. Después de liberar, el usuario desaparece del bloque y las incidencias aparecen en el reparto del dashboard.

## Al cerrar

- Changelog del base (`/changelog-utopia-crm`).
- Reglas del CRM en el wiki (`areas/crm`): qué pasa con las incidencias de alguien que deja el equipo, y que la baja del
  usuario no las libera sola.
- Mover CRM-8 en Plane.
