# Borrar estados de campaña: saltear los contactos trabajados y los exitosos, y confirmar antes de borrar

- **Fecha:** 2026-11-30
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#209
- **Tipo:** Mejora
- **Componente:** Support — Gestión de campañas
- **Impacto:** Integridad de datos, estadísticas de campaña, experiencia de usuario

## 🎯 Resumen

`BulkDeleteCampaignStatusView` borraba todos los `ContactCampaignStatus` de los contactos del CSV en la campaña
elegida, en el estado que estuvieran. El filtro era sólo `contact_id__in` más la campaña, así que también borraba a los
contactos ya llamados y a los que tenían una resolución de venta (`S1`, `S2`), y con ellos lo que las estadísticas de la
campaña decían de esos contactos. El área de distribución pidió poder elegir.

La herramienta ahora trabaja en dos pasos. El primero lee el CSV y muestra un resumen de lo que se borraría y lo que se
saltearía, sin borrar nada. El segundo, una confirmación, borra. Un campo nuevo de alcance elige qué contactos se
sacan, y por defecto son sólo los que todavía no se trabajaron.

## ✨ Cambios

### 1. Tres alcances, cada uno incluye al anterior

**Archivos:** `support/choices.py`, `support/views/campaign_management.py`

`BULK_DELETE_CAMPAIGN_STATUS_SCOPE` tiene tres valores:

| Valor | Borra |
| --- | --- |
| `not_worked` (por defecto) | Los contactos que siguen en «No se contactó aún» y sin resolución |
| `not_successful` | También los trabajados, menos los que tienen una resolución de venta |
| `all` | Todo, como antes |

Las dos condiciones viven en el módulo de la vista como objetos `Q`, y `campaign_statuses_in_scope()` las aplica:

```python
NOT_WORKED_Q = Q(status=CAMPAIGN_STATUS.NOT_YET_CONTACTED) & (
    Q(campaign_resolution__isnull=True) | Q(campaign_resolution="")
)
SUCCESSFUL_Q = Q(campaign_resolution__in=SALE_RESOLUTIONS)
```

«Exitoso» reutiliza `SALE_RESOLUTIONS`, la misma tupla que protege a las ventas de los cierres automáticos.

### 2. Paso de resumen

**Archivos:** `support/views/campaign_management.py`,
`support/templates/campaign_management/bulk_delete_campaign_status_confirm.html`

`form_valid()` ya no borra. Lee el CSV (ahora en `read_contact_ids()`, que además descarta los IDs repetidos), cuenta
los estados en un solo `aggregate()` y muestra la página de confirmación con:

- los tres grupos (no trabajados, trabajados no exitosos, exitosos), con su cantidad y si se borran o se saltean;
- cuántos IDs del CSV no están en la campaña;
- cuántas actividades abiertas (pendientes o demoradas) de los contactos que salen se borran también.

La página lleva la campaña, el alcance y los IDs de contacto al paso siguiente en
`BulkDeleteCampaignStatusConfirmForm`, como campos ocultos. Cuando no habría nada para borrar, no muestra el botón de
borrar.

### 3. Paso de confirmación

**Archivo:** `support/views/campaign_management.py`

Un POST con `confirm` va a `confirm()`. Vuelve a calcular el alcance en vez de confiar en el resumen, y bloquea las
filas que borra:

```python
ccs_to_delete = list(
    campaign_statuses_in_scope(statuses, form.cleaned_data["scope"])
    .select_related("contact")
    .select_for_update(of=("self",))
)
```

Así, un contacto que un vendedor trabaja entre el resumen y la confirmación se saltea, no se borra. Las actividades
abiertas que se borran son sólo las de los contactos que salen. Antes eran las de todos los contactos del CSV. Los
contactos salteados siguen en la campaña, así que sus agendas también. El `LogEntry` por cada estado borrado no cambia,
y un mensaje informativo nuevo dice cuántos contactos se saltearon.

### 4. Formulario y textos

**Archivos:** `support/forms.py`, `support/templates/campaign_management/bulk_delete_campaign_status.html`,
`locale/es/LC_MESSAGES/django.po`

El alcance es un grupo de radios debajo de los campos de CSV y campaña, con un texto de ayuda que define «no trabajado»
y «exitoso». El botón de envío ahora dice «Revisar antes de borrar», y las instrucciones describen los dos pasos. Las
traducciones al español se agregaron a mano al final del `.po`, porque `makemessages` reordenaría el archivo entero.

## 📁 Archivos creados

- **`support/templates/campaign_management/bulk_delete_campaign_status_confirm.html`** — la página de resumen y
  confirmación
- **`tests/test_bulk_delete_campaign_status.py`** — alcances, resumen, confirmación y un contacto trabajado en el medio

## 📁 Archivos modificados

- **`support/choices.py`** — `BULK_DELETE_CAMPAIGN_STATUS_SCOPE`
- **`support/forms.py`** — campo `scope`; nuevo `BulkDeleteCampaignStatusConfirmForm`
- **`support/views/campaign_management.py`** — vista en dos pasos, filtro por alcance, actividades sólo de los
  contactos que salen
- **`support/templates/campaign_management/bulk_delete_campaign_status.html`** — radios del alcance, instrucciones,
  botón
- **`tests/test_csv_uploads.py`** — los tests de lectura del CSV pasan por los dos pasos
- **`locale/es/LC_MESSAGES/django.po`** — traducciones al español

## 🎓 Decisiones de diseño

- **Un grupo de radios en vez de dos checkboxes.** «También los trabajados» y «también los exitosos» están anidados: el
  segundo implica el primero. Tres opciones excluyentes no pueden expresar la combinación imposible, así que no hace
  falta JavaScript para deshabilitar un checkbox.
- **Los IDs de contacto viajan en un campo oculto**, no en la sesión. La confirmación no depende de estado en el
  servidor, y dos pestañas pueden revisar archivos distintos sin pisarse. La confirmación valida los IDs y recalcula
  todo, así que un valor adulterado sólo puede borrar lo que el mismo usuario podría borrar subiendo un CSV.

## 🧪 Pruebas manuales

1. **Alcance por defecto (camino feliz):**
   - Preparar un CSV con todos los contactos de una campaña activa que tenga contactos no trabajados, trabajados y
     exitosos, más un ID que no esté en la campaña.
   - Subirlo con el alcance por defecto y hacer clic en «Revisar antes de borrar».
   - **Verificar:** la tabla muestra los tres grupos con sus cantidades. Sólo «Todavía no trabajados» figura como
     borrado, y los IDs que no están en la campaña aparecen aparte. Todavía no se borró nada.
   - Confirmar. **Verificar:** el mensaje de éxito informa los estados y actividades borrados, y un mensaje
     informativo dice cuántos contactos se saltearon.

2. **Todos, también los exitosos (camino feliz):**
   - El mismo CSV, con el alcance «Todos, también los exitosos».
   - **Verificar:** los tres grupos figuran como borrados, y al confirmar se borran todos.

3. **Nada para borrar (caso borde):**
   - Subir un CSV sólo con contactos trabajados y el alcance por defecto.
   - **Verificar:** la página dice que no hay nada para borrar y no muestra el botón de borrar.

4. **Contacto trabajado en el medio (caso borde):**
   - Mostrar el resumen, llamar desde la consola de vendedor a uno de los contactos «no trabajados» y confirmar.
   - **Verificar:** ese contacto sigue en la campaña.

## 📝 Notas de despliegue

- No se requieren migraciones.
- Compilar las traducciones (`compilemessages`).
- Después del deploy, actualizar la página de reglas del CRM en el wiki (`areas/crm`) con lo que la herramienta saca
  por defecto.

---

- **Fecha:** 2026-11-30
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Rama:** gl209-bulk-delete-campaign-status-levels
- **Tipo:** Mejora
- **Módulos afectados:** Support (Gestión de campañas), Core (ContactCampaignStatus, Activity)
