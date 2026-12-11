# La consola de otro vendedor, sólo para Managers; factories para los tests

- **Fecha:** 2026-12-10
- **Autora:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#237 (GitLab)
- **Tipo:** Arreglo de seguridad y herramientas de tests
- **Componente:** Soporte (consola de vendedores), tests
- **Impacto:** Vendedores, Managers, desarrolladores y agentes de código

## 🎯 Resumen

1. `seller_console_list_campaigns` con un `seller_id` (URL `seller_console_list_campaigns_manager`) abre la consola de
   otro vendedor. El chequeo era `not is_staff and not in Managers`, pero la vista es `@staff_member_required`, así que
   la condición nunca se cumplía: cualquier usuario staff, un vendedor incluido, abría la consola de cualquier otro
   cambiando el id en la URL. la diaria lo arregló en su propia versión de la vista (CRM-24, `!424`); esto lleva el
   arreglo al base, donde cualquier otra instalación lo seguía teniendo abierto.
2. Factories nuevas de factory_boy para los datos que los tests más arman a mano: `UserFactory` (con `groups=[...]`,
   mudada desde el paquete de la diaria), `SellerFactory`, `IssueFactory` y `ActivityFactory`.
3. `AGENTS.md` ahora dice cuándo usar fixtures (catálogo) y cuándo factories (los datos del caso), y lista las factories
   disponibles.

## ✨ Cambios

### 1. La consola de otro vendedor

**Archivo:** `support/views/seller_console.py`

- El chequeo pasa a ser `in_group(request.user, "Managers")` (de `core.templatetags.core_tags`), que también vale para
  Admins y superusuarios, como el menú de gestión de campañas. Cualquier otro va a `home` con el mismo mensaje de error
  que antes.
- Un vendedor que abre su propia consola (sin `seller_id`) no cambia.

### 2. Factories

**Archivos:** `tests/factories/auth_factories.py`, `tests/factories/support_factories.py`,
`tests/factories/core_factories.py`, `tests/factories/__init__.py`

- `UserFactory`: un usuario staff, con contraseña `x` por defecto. `groups=["Finances"]` lo agrega a esos grupos por
  nombre y crea los que falten. Viene de `utopia_crm_ladiaria/tests/factories.py` (CRM-24), donde el argumento se llamaba
  `grupos`.
- `SellerFactory`: un vendedor con su propio usuario de `UserFactory`. `user__groups=["Sellers"]` pone a ese usuario en
  un grupo y `user=None` deja al vendedor sin usuario.
- `IssueFactory`: una incidencia de un contacto nuevo. Categoría, subcategoría y estado quedan vacíos a propósito: son
  catálogo, así que salen de las fixtures.
- `ActivityFactory`: una actividad saliente pendiente de un contacto nuevo, con fecha de ahora.
- Todas se exportan desde `tests.factories`.

### 3. La regla en `AGENTS.md`

**Archivo:** `AGENTS.md`

Sección nueva «Fixtures for the catalogue, factories for the case», al lado de «Fixtures first»:

- catálogo (productos, reglas de precio, rutas, subcategorías y estados de incidencia) → fixtures; `ProductFactory` y
  `RouteFactory` sólo para las excepciones deliberadas;
- los datos del caso (usuarios, contactos, suscripciones, incidencias, facturas, actividades) → factory_boy;
- nada nuevo en el viejo `tests/factory.py`; los tests pasan a factories cuando se tocan, no en una reescritura masiva;
- una tabla con todas las factories de `tests/factories/`.

## 📁 Archivos creados

- `tests/factories/auth_factories.py`
- `tests/factories/support_factories.py`
- `tests/test_seller_console_other_seller.py`

## 📁 Archivos modificados

- `support/views/seller_console.py`
- `tests/factories/core_factories.py`
- `tests/factories/__init__.py`
- `AGENTS.md`
- `CHANGELOG.md`

## 📚 Detalles técnicos

`tests/test_seller_console_other_seller.py` llama a la función de la vista directamente con `RequestFactory` en vez de
pasar por la URL: un paquete de customización puede pisar `seller_console_list_campaigns_manager` con
`URLS_CUSTOM_MODULE` (la diaria lo hace), y entonces el cliente probaría la vista del paquete y no la del base. También
deja `SPECIAL_ROUTES_FOR_SELLERS_LIST` en `[]`, porque esos ids de ruta son de cada instalación.

Los cuatro tests: un vendedor no abre la consola de otro (redirige a `home`), un vendedor abre la suya, y un Manager y
un Admin abren la de otro. El primero falla sin el arreglo.

## 🧪 Pruebas manuales

1. **Caso feliz:** entrar con un usuario de Managers y abrir `/support/seller_console_manager/<id del vendedor>/`. Se
   abre la consola del otro vendedor.
2. **Caso borde:** entrar con un usuario staff que sólo está en Sellers y abrir la misma URL con el id de otro vendedor.
   Te manda a la página de inicio con «No tienes permiso para ver esta página».
3. **Sin cambios:** el mismo vendedor abre `/support/seller_console/` y ve su propia consola.

## 📝 Notas de despliegue

- No se requieren migraciones.
- No hay traducciones nuevas (el mensaje de error ya existía).
- Un usuario staff que no esté en Managers ni en Admins y usara la consola de otro vendedor deja de poder abrirla.

## 🎓 Decisiones de diseño

- **`in_group` en vez de `groups.filter(name="Managers")`:** deja entrar también a Admins y superusuarios, como el resto
  de las herramientas de gestión de campañas.
- **Nada de catálogo en las factories nuevas:** una factory de incidencias con una subcategoría inventada, o de
  actividades con un tema inventado, traería de vuelta la deriva que «Fixtures first» evita.
- **Sin migración masiva de los tests viejos:** reescribir tests que pasan no suma cobertura, deja un diff imposible de
  revisar y puede hacer que un test deje de probar lo que probaba.

---

- **Fecha:** 2026-12-10
- **Autora:** Tanya Tree + Claude Opus 5.5
- **Rama:** `utopia-crm-ladiaria-237-factories`
- **Tipo:** Arreglo de seguridad y herramientas de tests
- **Módulos afectados:** `support`, `tests/factories`
