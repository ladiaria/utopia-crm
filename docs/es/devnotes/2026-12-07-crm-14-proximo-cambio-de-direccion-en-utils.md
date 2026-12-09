# La función del próximo cambio de dirección pasa a las utilidades de logística

- **Fecha:** 2026-12-07
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-14 (Plane)
- **Tipo:** Refactor
- **Componente:** Logística
- **Impacto:** Ninguno en pantalla; habilita una funcionalidad de un paquete de customización

## 🎯 Resumen

Las planillas de rutas de la diaria (en su paquete de customización) ahora muestran los cambios de dirección que
todavía no se ejecutaron, con la fecha del próximo cambio de cada uno (CRM-14). El base ya calculaba ese próximo cambio
para «Rutear cambios de dirección», en una función privada de `logistics/views.py`. Pasa a `logistics/utils.py` como
función pública, junto a `pending_address_changes` y `with_paper_products`, para que el paquete no importe una función
privada de una vista.

## ✨ Cambios

### 1. `next_address_changes`

**Archivos:** `logistics/utils.py`, `logistics/views.py`

`_next_address_changes(tasks)` pasa a ser `next_address_changes(tasks)` en `logistics/utils.py`, sin cambios: para cada
cambio de dirección, el siguiente pendiente del mismo contacto, en una fecha posterior, que comparte al menos un
producto. `assign_routes_address_changes` la importa de ahí. Se sacan los imports que quedaron sin uso en la vista
(`Prefetch`, `ScheduledTask`).

### 2. `with_paper_products` trae la dirección y la suscripción de cada producto

**Archivo:** `logistics/utils.py`

El prefetch de `product_rows` agrega `subscriptionproduct__address` y `subscriptionproduct__subscription` a su
`select_related`. Las planillas de rutas necesitan las dos por fila; sin eso sería una consulta por producto.

## 📁 Archivos Modificados

- `logistics/utils.py`
- `logistics/views.py`
- `CHANGELOG.md`

## 🧪 Pruebas Manuales

1. **Camino feliz:** abrir «Rutear cambios de dirección» con un cambio y su vuelta pendientes: la columna «Próximo
   cambio» sigue mostrando la fecha de la vuelta.
2. **Caso borde:** un cambio sin otro posterior para los mismos productos no muestra próximo cambio.

Pasa `tests.test_address_change_routes` (34 tests). Los tests de las planillas de rutas de la diaria cubren el uso nuevo.

## 📝 Notas de Despliegue

- No se requieren migraciones.
- Mergear antes del MR de CRM-14 de la diaria, que importa `next_address_changes`.

---

- **Fecha:** 2026-12-07
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Rama:** crm-14-cambios-direccion-planillas
- **Tipo:** Refactor
- **Módulos afectados:** logistics
