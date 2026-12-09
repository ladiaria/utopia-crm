# CRM-7 — Dar de baja un vendedor: sus contactos vuelven al reparto y sus agendas pasan a otro

**Repo:** `utopia-crm` — app `support`
**Tarea:** Plane `CRM-7` (rama `crm-7-dar-de-baja-vendedor`)
**Relacionada:** `CRM-8` (liberar incidencias desde el overview de gestión de comunidad)
**Pedido:** Martín, 2026-12-04

## Resumen

Cuando un vendedor deja de trabajar, lo que tenía asignado para trabajar tiene que volver al reparto. Hoy eso se hace a
medias desde «Liberar contactos de vendedores», y desmarcar `internal` en el admin no libera nada.

La pantalla existente pasa a ser **«Dar de baja vendedor»**: muestra qué se va a mover, pide el vendedor que recibe las
agendas, confirma por POST y recién ahí libera y desmarca `internal`. En el admin, `internal` deja de poder desmarcarse a
mano.

Decisiones de Tanya y Martín (2026-12-04):

- La conversación en curso (estado 2, «Contactado») **también se reparte**.
- Las agendas **se reasignan** a otro vendedor, no se cierran.
- Sólo el grupo **Admins**, por ahora sin permiso nuevo.

## Situación actual

`release_seller_contacts` y `release_seller_contacts_by_campaign` (`support/views/all_views.py:522` y `:555`):

| Problema | Detalle |
| --- | --- |
| Libera con un GET | `release_seller_contacts/<id>/` hace el `update` al abrirse. La única confirmación es un `confirm()` de JS. |
| Cualquiera puede | `release_seller_contacts` sólo pide `@login_required`. |
| Deja afuera los cambios de turno | Filtra `status__lt=4`: libera 1, 2 y 3, pero no 6 ni 7. |
| No mira la resolución | Libera aunque tenga `campaign_resolution`. Si toda resolución cierra el estado (4/5) no pasa nunca, pero el filtro no lo asegura. |
| Lista incompleta | Sólo lista vendedores con algún contacto en estado 1. |
| No toca agendas | Las `Activity` pendientes quedan a nombre del vendedor que se fue. |

`Seller` no tiene campo «activo»: el vendedor activo es el que tiene `internal=True`.

## Qué se libera y qué no

| Modelo | Acción | Criterio |
| --- | --- | --- |
| `ContactCampaignStatus` sin agenda pendiente | `seller=None` | `campaign__active=True`, `status__in=RELEASABLE_CAMPAIGN_STATUSES` (1, 2, 3, 6, 7), excluyendo resoluciones de cierre (`CLOSED_CAMPAIGN_RESOLUTIONS`: `S1, S2, AS, DN, LO, NI, UN, CW, LS, EP`) |
| `Activity` pendiente (agenda) | `seller=<destino>` | `campaign__active=True`, `status__in=[PENDING, DELAYED]`, `seller=<vendedor>` |
| `ContactCampaignStatus` de un contacto con agenda | `seller=<destino>` | mismo `contact` y `campaign` que una agenda que se reasigna, y abierto según la fila 1 |
| `Seller` | `internal=False` | — |
| `ContactCampaignStatus` y `Activity` de campañas inactivas | **no se tocan** | Alcance sólo sobre campañas activas (`campaign__active=True`) |
| `SubscriptionProduct.seller`, `SalesRecord`, `ContactProductHistory`, actividades completadas | **no se tocan** | Son el crédito de la venta y el historial |
| `ContactCampaignStatus` terminados (4, 5) o con resolución de cierre/venta | **no se tocan** | Ahí está la venta y el cierre: lo cuentan las estadísticas (`all_views.py:2536`) |
| `Issue.assigned_to` del usuario del vendedor | **no se toca acá** | Se avisa con link al overview (`CRM-8`) |
| `VendedorWhatsApp` (ladiaria) | fuera de esta tarea | MR aparte en ladiaria |

El `ContactCampaignStatus` de un contacto con agenda va con la agenda y no al reparto: si no, el vendedor que recibe la
agenda y el que recibe el contacto en el reparto lo llamarían los dos.

`OPEN_CAMPAIGN_STATUSES` (`core/choices.py:115`) son 1, 3, 6 y 7. Los 6 y 7 con `seller=None` los reparte
`AssignSellerView` por turno (`all_views.py:309`), así que no hay que hacer nada especial con ellos.

Las resoluciones en curso (`None`, `""`, `CL`, `NF`, `SC`, `SP`) siguen abiertas: en producción casi todos los estados 2
y 3 tienen `CL`, `NF` o `SC`. También se ajusta `list_campaigns_with_no_seller` (`all_views.py`) para que el contador de
la columna «Contactos» incluya esos contactos liberados (sin excluir los que tienen resolución en curso).

### Verificado en producción antes de implementar: el estado 2 sin agenda

La cola «nuevos» de la consola (`Campaign.get_not_contacted`, `core/models.py:3192`) sólo toma los estados 1 y 3. Un
`ContactCampaignStatus` en estado 2 **sin agenda pendiente** no aparece en ninguna cola: ni del vendedor que se va ni
del que lo reciba en el reparto. Ya era invisible antes de la baja, así que liberarlo no lo empeora, pero tampoco lo
vuelve a trabajar.

Verificado en producción (2026-12-07): en campañas activas hay sólo **3** registros en estado 2 (`SC`) sin agenda
pendiente (más 1 con `S1`, que es venta y no se toca). Como son casi inexistentes, se liberan manteniendo su estado 2.

### Consecuencia conocida: las estadísticas del vendedor que se va

Las estadísticas por vendedor (`all_views.py:2530` y siguientes) cuentan los `ContactCampaignStatus` con ese vendedor.
Los que se liberan dejan de contarle: sus «llamados» y «contactados» bajan. Las ventas no, porque están en estados
terminados. La pantalla actual ya hacía lo mismo con los estados 2 y 3; dejarlo dicho en la pantalla de confirmación.

## Diseño

### Lógica en un solo lugar

Un servicio en `support/` (por ejemplo `support/services/seller_offboarding.py`, o una función en `support/utils.py` si
no hay carpeta de servicios), sin depender de la request:

```python
def seller_offboarding_preview(seller):
    """Devuelve lo que liberaría dar de baja al vendedor, sin tocar nada."""


@transaction.atomic
def offboard_seller(seller, agenda_seller, done_by):
    """Libera los contactos abiertos, reasigna las agendas a agenda_seller y desmarca internal."""
```

- `preview` devuelve los conteos por campaña (contactos que vuelven al reparto, contactos que van con su agenda) y las
  agendas, más las incidencias abiertas del `seller.user` si tiene.
- `offboard_seller` usa `update()` en bloque, nunca `save()` por fila.
- Valida que `agenda_seller` sea interno, distinto del que se va, y que exista si hay agendas.
- Devuelve los ids que tocó, para el mensaje y el log.

### Vistas

Se reemplazan las dos vistas viejas por dos nuevas, en una CBV con `BreadcrumbsMixin`:

1. **Lista** (`release_seller_contacts/`, misma URL y mismo item del sidebar, título nuevo «Dar de baja vendedor»): los
   vendedores con `internal=True`, con cuántos contactos abiertos y cuántas agendas tiene cada uno. Ya no sólo los que
   tienen estado 1.
2. **Confirmación** (`release_seller_contacts/<seller_id>/`): GET muestra el `preview` y un form con el vendedor que
   recibe las agendas (sólo internos, sin el que se va). POST ejecuta `offboard_seller` y redirige a la lista con un
   mensaje.

La liberación por campaña (`release_seller_contacts_by_campaign`) libera contactos **sin** dar de baja (sirve para
cuando un vendedor deja una campaña). Se mantiene, pero con el mismo criterio de estados, por POST y sólo Admins. Si sus
templates usan los nombres de URL viejos, se mantienen los nombres para no romper links.

### Permisos

Como `bulk_reassign_status.py:43`: `user.is_superuser or user.groups.filter(name="Admins").exists()`, con
`UserPassesTestMixin`. Sin permiso nuevo ni migración. Si después se abre a otro grupo, el permiso va en el `Meta` de
`Seller` y el chequeo pasa a `is_admin or has_perm`.

### Admin

En `SellerAdmin` (`support/admin.py:36`), `get_readonly_fields` agrega `internal` cuando el objeto existe y está en
`True`, con un `help_text` (o `description` en un fieldset) que lleve a la pantalla de baja. Al crear un vendedor, o
para volver a activar uno dado de baja, sigue editable.

### Registro

`ContactCampaignStatus` no tiene historial: si se da de baja a alguien por error, no hay cómo volver. Al ejecutar:

- un `logger.info` con el vendedor, quién lo hizo, el destino de las agendas y los ids de `ContactCampaignStatus` y
  `Activity` que se movieron;
- el mensaje de éxito dice cuántos de cada uno.

Con eso, deshacer es un script a mano con los ids del log. No se construye un «deshacer» en la UI.

## Template

`release_seller_contacts.html` se rehace como lista + pantalla de confirmación, en `card` de AdminLTE, sin `confirm()` de
JS (la confirmación es la pantalla misma). Los textos en inglés con `{% trans %}` (es el base) y las traducciones en
`locale/es`. Sin `.mo` en el commit.

La pantalla de confirmación muestra:

- tabla por campaña: contactos que vuelven al reparto, contactos que van con su agenda;
- cantidad de agendas y el select del vendedor que las recibe;
- aviso si el usuario del vendedor tiene incidencias abiertas, con link al overview (`community_manager_overview`);
- aviso de que las estadísticas del vendedor van a bajar en llamados y contactados, no en ventas.

## Tests

En `tests/test_seller_offboarding.py`, con fixtures en lo posible. Los `ContactCampaignStatus` en cada estado se
construyen a mano (es el caso borde que no está en ningún catálogo).

1. Libera los estados 1, 2, 3, 6 y 7 sin resolución; no toca 4, 5 ni los que tienen resolución.
2. Las agendas (P y D) pasan al destino; las completadas no.
3. El `ContactCampaignStatus` de un contacto con agenda va al destino, no a `None`.
4. No toca `SubscriptionProduct.seller` ni `SalesRecord`.
5. Desmarca `internal`.
6. Falla si hay agendas y no hay destino, o si el destino es el mismo vendedor o no es interno.
7. GET de la confirmación no cambia nada; POST sí.
8. Un usuario que no es Admins recibe 403 en las dos vistas, también en la de por campaña.
9. En el admin, `internal` es de sólo lectura si está en `True`, y editable al crear.

## Al cerrar

- Changelog del base (`/changelog-utopia-crm`).
- Reglas del CRM en el wiki (`areas/crm`): qué pasa al dar de baja un vendedor, qué no se toca.
- Mover CRM-7 en Plane.
- Abrir aparte el issue de ladiaria para `VendedorWhatsApp`, si sigue haciendo falta.
