# Changelog

## v0.5.1

## 2026-12-31 — CRM-115 Direcciones: si la web no responde, se guardan igual

- **Guardar la dirección principal de un contacto ya no da error si la web está caída** (CRM-115)
- La web no recibe ese cambio: le llega la próxima vez que se guarde la dirección
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-31 — CRM-111 Seguridad: lo que escriben otras personas se muestra siempre como texto

- **Los comentarios de la web se muestran como texto, en párrafos** (CRM-111): sin negritas, imágenes ni enlaces adentro del comentario
- El título de la nota sigue llevando a la nota, sólo si es una dirección web
- Los nombres de los productos, de los contactos y las direcciones ya no se interpretan como código en la consola de vendedores, en los anunciantes ni en la lista de suscripciones del admin
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-28 — CRM-68 Takeovers de email: lugar para acciones en los contactos duplicados sin fusionar

- **Cada fila de «Aprobados con contacto duplicado sin fusionar» puede llevar acciones** (CRM-68): las agrega cada instalación, por ejemplo un botón para combinar los dos contactos
- Sin acciones agregadas, la pantalla queda igual
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-28 — CRM-126 Panel de supervisión de comunidad: historial de gestiones y facturas pagas con atraso

- **Pantalla nueva «Historial de incidencias cerradas»**: por operador y por subcategoría, separadas por estado final, con las gestiones por incidencia, cuántas se cerraron sin gestión y los días hasta el cierre (CRM-126)
- **Pantalla nueva «Facturas pagas con atraso»**: un gráfico de días de atraso y gestiones antes del pago, y una tabla por tramos, con filtros por fechas de emisión y de pago
- Una gestión es una actividad cargada en la incidencia o un cambio en su progreso
- Las dos se abren desde el panel de supervisión, con el mismo permiso, y se pueden bajar en CSV
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-28 — CRM-113 Descuentos por algunos meses: las facturas anuladas no cuentan

- **Una factura anulada ya no gasta un mes de una promoción**, como la de dos meses del plan digital (CRM-113)
- Las suscripciones a las que ya se les sacó el descuento no cambian
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-24 — CRM-129 Consola de vendedores: la siguiente actividad es la próxima

- **«Siguiente actividad» muestra la próxima agenda**; antes mostraba la más vieja sin hacer, aunque estuviera vencida (CRM-129)
- Si el vendedor no tiene próximas agendas, la consola lo dice en vez de mostrar los datos vacíos
- Se saca la columna «Demorado» de «Actividades para hacer», que estaba siempre vacía: las agendas vencidas son las de «Pendiente»
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-23 — CRM-122 Asignar contactos a una campaña con un CSV, sin etiquetarlos antes

- **Pantalla nueva en Gestión de campañas, «Asignar contactos con un CSV»**: para asignar a una campaña una lista de contactos que ya están en el CRM, sin tener que etiquetarlos antes (CRM-122)
- No es para contactos nuevos: esos se siguen cargando con «Importar contactos» y se asignan por etiqueta
- Los contactos se etiquetan a medida que se agregan: la etiqueta es obligatoria y no se les pone a los que se ignoran
- **Asignar contactos por etiqueta es mucho más rápido**, y un contacto con dos de las etiquetas elegidas ya no se cuenta dos veces
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-23 — CRM-121 Asignar contactos a vendedores: más rápido y sin la casilla que no hacía nada

- **Se saca la casilla «Priorizar contactos con facturas vencidas o próximas a vencerse»**, que no cambiaba el reparto (CRM-121)
- **Repartir muchos contactos es bastante más rápido**; el reparto es el mismo de siempre, de a uno por vendedor
- Si algo falla en el medio, no se reparte ninguno, en vez de quedar el reparto por la mitad
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-23 — it/utopia-crm-ladiaria#168 Contactos que están en varias campañas

- **Pantalla nueva en Gestión de campañas, «Contactos en varias campañas»**, para que Managers y Admins elijan en qué campaña activa queda un contacto que está en más de una (it/utopia-crm-ladiaria#168)
- El contacto sale de las otras campañas: si nadie lo llamó ahí, se borra; si ya lo llamaron, queda cerrado sin contacto; sus actividades pendientes en esas campañas se borran
- **Al asignar contactos a vendedores, la pantalla avisa cuáles ya están en otra campaña activa** y no los reparte, salvo que se marque «Repartir igual»
- Los contactos ya cerrados en una campaña no se cuentan ni se reparten al asignar
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-23 — CRM-119 La clave de Mailtrain no queda escrita en el log

- **Cuando falla una llamada a Mailtrain, el log ya no guarda la clave de la API ni el email de la persona**: queda el tipo de error, el código de respuesta y qué se estaba consultando (CRM-119)
- No cambia nada en las pantallas del CRM
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-23 — CRM-117 La lista completa de suscriptos para la newsletter de Beneficios

- **El CRM le informa a la web todos los suscriptos de una lista de Mailtrain**; antes informaba sólo los primeros 10.000, y quien pagaba y quedaba afuera recibía la newsletter de Beneficios como si no pagara (CRM-117)
- Si Mailtrain falla, el CRM le avisa a la web que hubo un error, en vez de pasarle una lista vacía
- No cambia nada en las pantallas del CRM
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-23 — CRM-118 Se borran los filtros dinámicos de contactos

- **Se borran los «Filtros de contactos» viejos**, que sólo se veían en el administrador; sus pantallas ya se habían sacado en noviembre (CRM-118)
- Para filtrar contactos se usan los filtros actuales, que no cambian
- Las listas de Mailtrain de la ficha del contacto y del perfil de la web siguen igual
- Deployment: requiere migraciones, que borran los filtros guardados; si se quieren conservar, guardar antes una copia con `dumpdata core.dynamiccontactfilter`
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-23 — CRM-116 La edición de contacto no queda esperando a Mailtrain

- **Si Mailtrain no contesta en 5 segundos, la pantalla de editar contacto abre igual**, sin las listas de Mailtrain marcadas; antes quedaba esperando sin límite (CRM-116)
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-23 — CRM-114 Preferencias de contacto que llegan desde la web

- **Cuando la web le avisa al CRM que alguien cambió «acepta encuestas» o «acepta promociones», el CRM espera un sí o un no** y rechaza el aviso si llega otra cosa (CRM-114)
- No cambia nada para quien usa el CRM ni para quien edita su perfil en la web
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-23 — La búsqueda de direcciones se recupera sola (it/utopia-crm-ladiaria#46)

- **Cuando el servicio de direcciones falla tres veces seguidas, el CRM lo deja en pausa 10 minutos y después lo vuelve a probar**; antes quedaba apagado hasta que alguien lo prendía en el admin
- Mientras dura la pausa, las direcciones se cargan a mano, como hasta ahora
- Los managers reciben un mail cuando el servicio deja de responder y otro cuando se recupera
- Si el servicio contesta algo que no se puede leer, la pantalla avisa que no respondió en vez de dar un error
- La Variable `georef_services_enabled` queda sólo como interruptor manual: en "0", sigue apagado hasta que alguien lo prenda
- Deployment: no se requieren migraciones; si `georef_services_enabled` quedó en "0", ponerla en "1" una vez. La duración de la pausa se cambia con `GEOREF_MINUTOS_PAUSA`
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-22 — CRM-102 Elegir qué incidencias «No entregado» frenan las de logística

- **Cada instalación puede dejar afuera del bloqueo algunas incidencias «No entregado»** con el setting `ISSUE_NOT_DELIVERED_BLOCK_FILTER`; sin él, todo sigue igual (CRM-102)
- Deployment: no se requieren migraciones; quien lo quiera usar define el setting
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-22 — CRM-43 Ajustes para poder subir de versión de Django

- **El botón «Cerrar sesión» del panel de administración ahora cierra la sesión**; antes llevaba a una página que no existe (CRM-43)
- «Cerrar sesión» se ve y funciona igual en el menú lateral y en el encabezado, pero por dentro usa la forma que exige la próxima versión de Django
- No cambia nada más para quien usa el CRM
- Deployment: no se requieren migraciones; correr `collectstatic`. Un paquete de personalización con JavaScript que busque «el primer formulario» de la página tiene que buscarlo por su id
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-22 — CRM-43 Paquetes al día para poder subir de versión de Django

- **Se actualizan 13 paquetes de terceros** a versiones que andan con el Django de hoy y con el próximo, y quedan con número fijo (CRM-43)
- No cambia nada del CRM para quien lo usa
- Deployment: instalar los paquetes a mano y después correr `migrate` (a lo sumo aplica una migración que no cambia tablas) y `collectstatic`
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-22 — CRM-44 Contraseñas guardadas con un algoritmo más seguro

- **Las contraseñas del CRM pasan a guardarse en PBKDF2**, mucho más difícil de descifrar que el SHA1 que se usaba hasta ahora (CRM-44)
- Nadie tiene que cambiar su contraseña ni se le cierra la sesión: cada una se convierte sola la próxima vez que la persona entra
- Quien usa el CRM en dos navegadores o máquinas puede tener que entrar de nuevo en el otro, una sola vez
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-22 — CRM-38 Instrucciones para agentes: los permisos nuevos van en la lista de grupos

- Las instrucciones que leen los agentes de IA ahora mandan agregar todo permiso nuevo a la lista de grupos y permisos, en el mismo cambio que lo crea
- No cambia nada del CRM para quien lo usa
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-22 — CRM-38 Grupos y permisos por defecto con un comando

- **Los grupos y sus permisos por defecto se crean con el comando `sync_groups`**, que sólo agrega lo que falta y respeta los permisos dados a mano en el admin (CRM-38)
- Un paquete de personalización suma sus permisos a los del base sin repetir la lista entera
- El fixture de grupos por defecto deja de existir: al recargarlo, borraba los permisos que se habían dado a mano
- Deployment: no se requieren migraciones; correr `sync_groups` después de `migrate`, primero con `--dry-run`
- **Author:** Tanya Tree + Claude Opus 5.6

## 2026-12-21 — CRM-69 Takeovers: por qué queda cada cuenta web y la contraseña no se pierde

- **La cola de takeovers y la pantalla a demanda dicen por qué queda esa cuenta web**: porque tiene el email pedido, porque tiene la suscripción activa o, si ninguna suscribe, porque es la del contacto que se está editando (CRM-69)
- Cuando queda la cuenta del contacto, ahora recibe también la contraseña de la cuenta que se borra, así que la persona sigue entrando con el email y la contraseña que ya usaba en vez de tener que recuperarla
- La tarjeta del pedido lo avisa con una línea debajo de la cuenta que se conserva
- Deployment: no se requieren migraciones; compilar las traducciones (`compilemessages`); requiere el cambio del CMS de la misma tarea para que aparezcan el motivo y la contraseña
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-21 — CRM-71 Cola de takeovers: los contactos duplicados no se pierden al aprobar

- **La cola de takeovers suma la sección «Aprobados con contacto duplicado sin fusionar»** (CRM-71): hasta ahora el contacto duplicado sólo se veía mientras el pedido estaba pendiente y, al aprobarlo, nadie lo retomaba
- Cada fila muestra el contacto que queda y el duplicado, con su link, y desaparece sola cuando se fusiona el duplicado (en cualquiera de los dos sentidos)
- Deployment: no se requieren migraciones; compilar las traducciones (`compilemessages`)
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-21 — CRM-83 Instrucciones de changelog sin devnotes

- Los cambios ya no llevan devnote en inglés y en español: el porqué queda en el commit y el detalle en el pull request
- El título del changelog usa el ticket de donde vino la tarea (casi siempre CRM-N) y la autoría nombra el modelo de IA realmente en uso
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-16 — CRM-61 Pantallas de pausa en español

- **Las pantallas de pausa total y parcial quedan en español** (CRM-61): las fechas se llaman «Deja de recibir el» y «Vuelve a recibir el», como en la pestaña Tareas programadas, y «Tipo de actividad» y «Suscripción» ya no salen en inglés
- El error de fechas pasa a decir «La pausa tiene que terminar después de empezar», y en la pausa parcial un producto sin dirección muestra «—» en vez de «None»
- Deployment: no se requieren migraciones; compilar las traducciones (`compilemessages`)
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-16 — CRM-61 Pausas y cambios de dirección: si el comienzo es hoy, se aplica al guardar

- **Se sacó el botón «Aplicar ahora»** de la pausa total y del cambio de dirección (CRM-61). Aplicaba la tarea en el momento sin mirar la fecha: una pausa cargada para el mes siguiente empezaba ese mismo día
- **Si la fecha de comienzo es hoy, la pausa (total o parcial) o el cambio de dirección se aplica al guardar**; si es más adelante, queda programado y se aplica ese día, como siempre. Cada formulario lo explica debajo de la fecha
- Deployment: no se requieren migraciones; compilar las traducciones (`compilemessages`)
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-16 — CRM-15 Distribuidor y rol (titular/suplente) en incidencias

- **Al cargar o editar incidencias de Logística y envíos especiales de Servicio ahora se puede indicar el distribuidor** de forma opcional, junto con si actuó como titular o suplente (CRM-15)
- **El listado de incidencias suma filtro por distribuidor y rol**, muestra el distribuidor asignado en la tabla y exporta ambas columnas en el CSV descargable; en el admin también se puede editar el rol directamente desde la lista
- **Se conservan los registros históricos si un distribuidor se da de baja o deja de estar activo**, y la sección de distribuidores en el admin pasa a mostrarse en español («Distribuidores»)
- Deployment: requiere migración (`support.0052_historicalissue_distributor_and_more`) y compilar las traducciones (`compilemessages`)
- **Author:** Tanya Tree + Gemini 4 Neon

## 2026-12-14 — CRM-51 Instrucciones para agentes más livianas

- Las instrucciones que leen los agentes de código en cada pedido quedan en la mitad; el detalle de tests y de pantallas pasa a documentos que leen sólo cuando lo necesitan. No cambia nada en el CRM
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-11 — CRM-37 Permiso propio para dar de baja vendedores

- **La pantalla «Dar de baja vendedor» (y la liberación de contactos por campaña) ahora se habilita con un permiso propio**, en lugar de estar fija al grupo Admins (CRM-37)
- **Se puede asignar a cualquier grupo o usuario desde el admin** — pensado para habilitarlo en Managers y Admins; los superusuarios mantienen el acceso automáticamente
- El ítem del menú lateral y la tarjeta en Gestión de campañas aparecen sólo a quienes tienen el permiso
- Deployment: requiere migración (`support.0051`) y compilar traducciones; después de migrar, asignar el permiso «Puede dar de baja vendedores y liberar sus contactos» a Managers y Admins desde el admin
- **Author:** Tanya Tree + Gemini

## 2026-12-11 — CRM-20 Pausas: cancelarlas o terminarlas antes desde la ficha

- **En la pestaña «Tareas programadas» de la ficha, las pausas que no terminaron tienen el botón «Modificar»** (CRM-20). Ahí se puede terminar la pausa antes, eligiendo el día en que vuelve a recibir, o cancelarla si todavía no empezó. Si se termina hoy, vuelve a recibir desde ese momento
- **La pausa total corrige la próxima facturación**: al cargarla, la facturación se corre los días que dura la pausa; al cancelarla o acortarla, se adelanta los días que ya no dura. La pantalla avisa de cuánto a cuánto pasa. La pausa parcial no toca la facturación
- **Ya no quedan pausas a medias**: borrar el inicio de una pausa se lleva su fin, y el admin no deja borrar una sola mitad de una pausa completa. Las que ya quedaron sueltas se pueden seguir borrando
- Lo puede usar quien puede modificar tareas programadas (Support, Finances, Managers, Admins)
- Deployment: requiere migración; compilar las traducciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-10 — it/utopia-crm-ladiaria#237 La consola de otro vendedor, sólo para Managers; factories para los tests

- **La consola de otro vendedor sólo la abren Managers, Admins y superusuarios** (it/utopia-crm-ladiaria#237). El chequeo preguntaba «ni staff ni Managers», y como la pantalla ya pide staff, cualquier usuario staff, un vendedor incluido, abría la consola de otro vendedor cambiando el número en el enlace
- Para quien programa: factories nuevas para armar los datos de los tests (usuarios con sus grupos, vendedores, incidencias y actividades), y la regla escrita de cuándo usar fixtures y cuándo factories
- No cambia nada más en pantalla
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-09 — CRM-27 Cambio de dirección: formulario en español y productos en una tabla; «Estado» pasa a «Departamento»

- **El formulario para agendar un cambio de dirección sale en español** (CRM-27): «Tipo de actividad», «Dirección existente», «Ciudad», «Mensaje de etiqueta», etc., en lugar de los nombres en inglés
- **Los productos para elegir se ven en una tabla** con producto, copias, dirección actual, ruta, mensaje de etiqueta e instrucciones especiales de cada uno, para saber qué tiene hoy cada producto antes de cambiarlo
- **En todo el CRM, el campo del departamento de una dirección dice «Departamento»** en lugar de «Estado»: ficha del contacto, listado de contactos y su CSV, rutas y fusión de contactos
- Deployment: no se requieren migraciones; compilar las traducciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-09 — CRM-26 «Listar» también muestra el mensaje y las instrucciones

- **En «Listar» de las rutas especiales se ven el mensaje y las instrucciones de cada producto** (CRM-26), en sólo lectura, como el resto de las columnas
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-09 — CRM-26 Rutas: sólo Logística reasigna, ordena e imprime; Administradores GDC listan; «Rerutear» guarda el mensaje

- **En «Rerutear» se guardan el mensaje y las instrucciones aunque no se cambie la ruta** (CRM-26). Antes sólo se guardaban si en esa fila también se cambiaba la ruta; si no, el cambio se perdía sin aviso
- **En la página Rutas, Imprimir, Orden y Rerutear son sólo para Logística y Admins**. El resto ve «Listar», que muestra los clientes de la ruta sin el botón de imprimir. Las pantallas de ordenar y de rerutear tampoco se pueden abrir con el enlace
- **En la alerta «Rutas especiales», los Administradores GDC ven «Listar»**: la lista de la ruta en sólo lectura (nombre, producto, dirección, complemento y ruta), con un botón «Cambio de dirección» para agendarlo desde ahí. Logística y Admins siguen viendo «Rerutear»
- Deployment: no se requieren migraciones; compilar las traducciones. Quien hoy reasigne u ordene rutas sin estar en Logistics ni Admins deja de poder hacerlo
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-09 — CRM-14 La función del próximo cambio de dirección, a mano para otros paquetes

- **La función que busca el próximo cambio de dirección de un contacto** (la que usa «Rutear cambios de dirección» para mostrar la vuelta de la playa) pasa a las utilidades de logística, para que un paquete de customización la use. la diaria la usa para mostrar los cambios de dirección programados en sus planillas de rutas (CRM-14)
- Las listas de cambios de dirección pendientes traen también la dirección y la suscripción de cada producto, sin una consulta por fila
- No cambia nada en pantalla
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-09 — CRM-25 Historial claro de una incidencia y registro de las liberaciones de incidencias

- **Nuevo botón «Historial» en la pantalla de cada incidencia** (CRM-25), sólo para el grupo **Admins** y los superusuarios: muestra los cambios de la más nueva a la más vieja, con quién los hizo, qué cambió (valor de antes → valor de después, con nombres y no números) y el motivo cuando lo hay, por ejemplo «Incidencias abiertas liberadas de …». El historial del admin de Django ordenaba las filas alfabéticamente y mostraba un campo vaciado como «Deleted usuario (pk=None)»
- **Cada liberación de incidencias queda registrada** (CRM-8): cuándo, quién la hizo, de quién eran, qué categorías se eligieron y cuáles fueron las incidencias
- **Nueva pantalla «Liberaciones de incidencias»**, con un botón en Administración de GDC › «Vista general del equipo» (Admins con permiso de administración de GDC): la lista de liberaciones y, para cada una, sus incidencias con el estado actual y a quién están asignadas ahora, cuántas ya se volvieron a repartir, y un CSV para descargar. Las liberaciones anteriores a este cambio no aparecen; quedan en el historial de cada incidencia
- Deployment: se requiere migración (`support.0049`); compilar las traducciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-08 — CRM-4 Pestaña «Tareas» de la ficha: cada pausa en una fila, con sus fechas

- **Cada pausa ocupa una sola fila** (CRM-4), con su comienzo y su fin juntos: «Deja de recibir el 10/12 · Vuelve a recibir el 20/12», qué suscripción o productos frena y su estado: Programada, En curso o Terminada. Antes eran dos filas sueltas, «Comienzo de la pausa» y «Final de la pausa», sin nada que las uniera
- **Si a una pausa le falta una mitad, se ve**: «Sin fin programado» en rojo (nada va a reactivar esa suscripción o esos productos) o «Sin comienzo». Arreglarlas y poder cancelar una pausa entera queda para CRM-20
- **Los cambios de dirección dicen adónde y con qué ruta**: «Recibe en la dirección nueva desde el …», la dirección y los productos agrupados por la ruta que van a tener, o «Sin ruta»
- Estado en palabras en vez de True/False, fechas cortas, y lo que está en curso o pendiente arriba. El número de la solapa cuenta filas, no tareas. Los botones siguen llevando al admin de cada tarea. No cambia cómo se ejecutan las tareas
- Deployment: no se requieren migraciones; compilar las traducciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-08 — CRM-8 Liberar las incidencias abiertas de un usuario desde la vista general del equipo

- **Nuevo botón «Liberar incidencias» en Administración de GDC › «Vista general del equipo»** (CRM-8), visible sólo para el grupo **Admins** con permiso de administración de GDC (y superusuarios) cuando la persona tiene incidencias abiertas: muestra antes de confirmar el desglose por categoría y subcategoría (todo seleccionado por defecto, con opción de destildar categorías o subcategorías puntuales y totales en vivo) y recién ejecuta al confirmar por formulario
- **Nuevo bloque «Incidencias abiertas de personas fuera del equipo»** debajo de la tabla del equipo: lista a usuarios inactivos o sin permiso para la consola de gestión de comunidad que todavía tienen incidencias abiertas asignadas (con su motivo y el mismo botón para Admins), para que ninguna incidencia quede oculta fuera del equipo y del reparto
- **Al confirmar:** las incidencias abiertas (estados no terminales, incluidas las sin estado) de las categorías/subcategorías seleccionadas quedan sin persona asignada, vuelven al reparto del panel de supervisión y registran quién las liberó en su historial
- **No se tocan** las incidencias resueltas o cerradas (estados terminales), las categorías/subcategorías sin marcar, el responsable de la incidencia ni la cuenta, grupos o permisos del usuario (la desactivación sigue haciéndose en el admin de Django)
- Deployment: no se requieren migraciones; compilar las traducciones
- **Author:** Tanya Tree + Gemini

## 2026-12-07 — CRM-17 Elegir una dirección sugerida ya no da error cuando el servicio de direcciones no responde

- **Si el servicio de direcciones de la IDE no responde, la pantalla lo dice** (CRM-17): al elegir una sugerencia en «Nueva dirección» o en «Editar dirección», un servicio lento daba un error del servidor. Ahora aparece «El servicio de direcciones no respondió»: se puede elegir la sugerencia de nuevo en un rato, o guardar la dirección sin georreferenciar
- **Elegir una sugerencia hace una sola consulta al servicio, no dos:** es más rápido y tiene menos chances de fallar. Las direcciones y coordenadas que se obtienen son las mismas que antes
- Cuando el servicio no tiene el número de puerta exacto, la dirección mantiene el número elegido y queda sin coordenadas, como antes, pero sin dejar valores inválidos en el formulario
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-07 — CRM-11 Suscripciones corporativas: nacen corporativas, sus afiliadas siguen a la principal, y tienen su lista

- **Una suscripción que ya existe no se puede pasar a Corporativa ni a Afiliada desde el admin** (CRM-11), y una corporativa con afiliadas activas no puede dejar de serlo. Una corporativa es un contrato que paga varias suscripciones y se crea como tal desde la ficha del contacto. El mensaje de error lleva un enlace a la documentación cuando está configurado
- **Las afiliadas ya no tienen fecha de fin propia: siguen a su corporativa.** Si la corporativa recibe una fecha de fin, sus afiliadas activas reciben la misma; si se cancela la baja, la pierden; si la corporativa queda inactiva, se dan de baja
- **A una corporativa, o a una afiliada, sólo se le puede dar la baja completa:** baja parcial, cambio de producto, agregar producto y retención la mandan de vuelta a la ficha con un aviso, y sus botones no aparecen. Para cambiarle los productos, se da de baja y se crea una nueva
- **Sólo las afiliadas activas ocupan lugar**, y no se pueden agregar afiliadas a una corporativa inactiva
- **Nueva pantalla Soporte › «Suscripciones corporativas»** (con el permiso para crearlas): los totales de las activas, una fila por corporativa con sus fechas, precio, forma de pago, próxima facturación (en rojo si está atrasada), lugares contratados, afiliadas y lugares libres, y el detalle de cada una con sus afiliadas
- Deployment: se requiere migración (`core.0139`, sólo cambia un texto de ayuda); compilar las traducciones; opcional, el setting `CORPORATE_SUBSCRIPTION_DOCS_URL`
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-07 — CRM-7 Dar de baja un vendedor: sus contactos vuelven al reparto y sus agendas pasan a otro

- **La pantalla «Liberar contactos de vendedores» pasa a ser «Dar de baja vendedor»** (CRM-7), accesible sólo para el grupo **Admins**: muestra antes de confirmar qué se va a mover por cada campaña activa (contactos que vuelven al reparto, contactos que van con agenda y agendas pendientes), pide el vendedor activo que recibe las agendas y recién ejecuta al confirmar por formulario
- **Al dar de baja:** los contactos abiertos de campañas activas sin agenda pendiente (no contactado, contactado, no se pudo contactar, pasar a la mañana y pasar a la tarde, sin resolución de cierre/venta) vuelven al reparto; las agendas pendientes pasan al vendedor elegido junto con su contacto de campaña; y el vendedor queda inactivo. Si tiene usuario con incidencias abiertas, se muestra el aviso con enlace al resumen de gestión de comunidad
- **No se tocan** las ventas concretadas ni su crédito (productos de suscripción, registros de venta, historial), los contactos terminados o con resolución de cierre, las actividades completadas ni las campañas inactivas
- En el admin, «¿Es interno?» queda de sólo lectura para vendedores activos con enlace a la pantalla de baja (sigue editable al crear o reactivar). La liberación por campaña sigue disponible por separado sólo para Admins y por POST, y el contador de «Asignar contactos a vendedores» ahora incluye los contactos abiertos liberados con resoluciones en curso
- Deployment: no se requieren migraciones; compilar las traducciones
- **Author:** Tanya Tree + Gemini

## 2026-12-07 — CRM-10 Rutas especiales: se cobra lo que se entrega, y se ven en el menú

- **Un producto en una ruta excluida de la facturación (las rutas especiales: «Mal dirección», «Muy lejos»…) no se factura, pero el resto de la suscripción sí** (CRM-10). Con el papel en «Mal dirección» y el digital, se cobra el digital; antes no se cobraba nada. Los descuentos que eran sólo para el producto en ruta especial tampoco se aplican. Si todos los productos están en rutas especiales, no se factura, como antes
- **Menú «Gestión de comunidad» (antes «Atención al cliente»): un número en rojo con las suscripciones activas que tienen algún producto en una ruta especial**, en el título del menú y en Rutas
- **En Rutas, arriba, cada ruta especial con cuántos productos tiene**, y para Logística el enlace para rerutearlos
- Deployment: no se requieren migraciones; compilar las traducciones. Va junto con el MR de `utopia-crm-ladiaria`
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-07 — CRM-3 Rutear cambios de dirección: cada producto con su ruta

- **En «Rutear cambios de dirección» cada producto tiene su propia ruta** (CRM-3): los productos de un mismo cambio pueden ir a rutas distintas aunque la dirección sea la misma, como en «Asignar suscripciones a rutas». Hay una fila por producto; el nombre, la dirección y las fechas del cambio ocupan las filas de todos sus productos
- Un cambio aparece entre los que faltan rutear mientras alguno de sus productos no tenga ruta escrita ni ruta anterior en esa dirección. Un producto sin ruta escrita vuelve a la que tenía en esa dirección, aunque otro producto del mismo cambio tenga una escrita
- **Las rutas que ya estaban cargadas pasan a cada producto en papel de su cambio:** no hay que volver a escribirlas
- Una ruta especial sigue creando una sola incidencia «Cambio de dirección con error» por cambio, que nombra los productos que van a ruta especial. Si sigue abierta cuando el cambio se ejecuta, pasa a «No entregado»
- En el admin, la tarea programada muestra sus productos con la ruta de cada uno
- Se saca una traducción repetida que hacía fallar la compilación de las traducciones
- Deployment: se requiere migración (`support.0048`: la ruta pasa de la tarea programada a cada uno de sus productos, y se copian las ya cargadas); compilar las traducciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-04 — CRM-3 Los cambios de dirección se pueden rutear antes de que se ejecuten

- **Nueva pantalla Logística › «Rutear cambios de dirección»** (CRM-3): muestra los cambios de dirección que todavía no se ejecutaron, con la dirección nueva, los productos, la fecha de inicio y la del próximo cambio de esos productos (por ejemplo, la vuelta de la playa), y deja escribir la ruta de cada uno
- **Al ejecutarse, los productos quedan con la dirección nueva y con esa ruta.** El orden queda vacío, porque no se puede saber antes. Un cambio sin ruta a una dirección donde los productos nunca estuvieron funciona como siempre: quedan sin ruta
- **Una ruta especial crea una incidencia de Servicio «Cambio de dirección con error»**, no «No entregado», porque la persona todavía no recibe en esa dirección. El motivo es opcional: la incidencia ya dice a qué dirección, desde qué fecha y con qué ruta. Si la incidencia sigue abierta cuando el cambio se ejecuta, pasa a «No entregado»; si ya la resolvieron, queda como está
- **Las vueltas ya quedan ruteadas:** un cambio sin ruta devuelve cada producto a la ruta que tenía en esa dirección, si ya estuvo ahí (la vuelta de la playa). La pantalla muestra «ruta anterior» al lado de cada producto, y esos cambios no aparecen entre los que faltan rutear. Una ruta escrita a mano gana
- Guarda todo o nada: con un número que no es entero o una ruta que no existe, no se guarda ninguna fila
- Deployment: se requieren migraciones (la ruta y la incidencia en las tareas programadas, la dirección en los cambios de ruta); configurar `ISSUE_SUBCATEGORY_ADDRESS_CHANGE_ERROR`; compilar las traducciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-03 — CRM-2 Los campos de ruta y de orden aceptan sólo números enteros

- **En «Asignar suscripciones a rutas», «Rutear suscripciones futuras», «Cambiar ruta» y «Ordenar ruta», la ruta y el orden aceptan sólo números enteros** (CRM-2). Con una coma, un punto o un signo menos, el campo se pone en rojo y no deja guardar hasta corregirlo. Lo escrito no se cambia solo: sacarle la coma a «50,5» dejaría «505», que es otra ruta
- Si igual llega un valor así, la pantalla avisa en qué fila está el error en vez de dar un error del sistema, como pasaba al cambiar u ordenar rutas y al cambiar las rutas de una suscripción
- **En «Ordenar ruta», las instrucciones de reparto ya no se borran.** El campo sólo aceptaba números: una instrucción con texto se veía vacía y se borraba al cambiar el orden de esa fila
- Deployment: no se requieren migraciones; compilar las traducciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-03 — CRM-1 Al asignar una ruta especial se crea la incidencia «No entregado», con su motivo

- **Asignar una ruta especial desde «Asignar suscripciones a rutas» o «Rutear suscripciones futuras» crea una incidencia «No entregado» para la suscripción**, igual que al rerutear: una por suscripción, aunque vayan varios días a la ruta especial (CRM-1)
- **Antes de guardar se puede escribir el motivo, que queda como nota de la incidencia.** Se escribe en una ventana con todas las suscripciones que van a una ruta especial, con un campo para copiar el mismo motivo en todas. Si se cierra esa ventana, no se guarda nada; si una ruta no existe, tampoco, y la pantalla vuelve con lo que se había escrito
- **Si no se escribe motivo, la nota automática dice quién pasó la suscripción a la ruta especial.** Vale también al rerutear, con «Re-rutear» en la ficha o con «Cambiar ruta de suscripciones en rutas»
- Después de guardar, «Rutear suscripciones futuras» vuelve a esa misma pantalla (antes iba a la de las activas) y las dos mantienen el filtro por producto
- Deployment: no se requieren migraciones; compilar las traducciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-04 — CRM-5 Sólo administradores y managers pueden quitarle el email a un contacto, también desde la pantalla de edición

- **Desde la pantalla de edición del contacto, sólo administradores y managers pueden quitarle el email a un contacto que ya tiene uno** (CRM-5). La regla existía desde octubre de 2025, pero quedó sólo en el admin cuando la pantalla de edición cambió de formulario en diciembre de 2025
- **Por qué:** para darle el email a una ficha nueva de una persona que ya tenía otra, se lo sacaban a la vieja en vez de fusionarlas. Así quedaban dos fichas de la misma persona, y la cuenta web seguía atada a la vieja: al validar la venta, la suscripción no se activaba en la web hasta el día siguiente
- **Los dos mensajes dicen qué hacer:** al querer quitar el email sin permiso, y al poner un email que ya tiene otro contacto, el CRM pide que un administrador fusione las dos fichas
- Deployment: no se requieren migraciones; compilar las traducciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-03 — utopia-crm-ladiaria-231-sacar-reemplaza-uno Se saca la opción «Reemplaza uno» de las reglas de precio, que nunca funcionó

- **Las reglas de precio ya no tienen la opción «Reemplaza uno» ni el campo «Producto a reemplazar»** (it/utopia-crm-ladiaria#231). Quedó a medio hacer: si una regla con esa opción se cumplía, el CRM no podía calcular el precio. Ninguna regla la usaba
- Las reglas que «Los reemplaza» y las que «Agrega» funcionan igual que antes: ningún precio cambia
- **Nota para actualizar otra instalación:** la migración se frena, sin borrar nada, si encuentra reglas con esa opción o con un producto a reemplazar. Hay que cambiarlas o borrarlas antes de migrar
- Deployment: se requieren migraciones (borra la columna del producto a reemplazar, vacía en la diaria)
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-03 — utopia-crm-ladiaria-230-ayuda-reglas-de-precio La ficha de una regla de precio explica qué hace

- **Cada campo de la ficha de una regla de precio tiene un nombre que dice lo que hace y su texto de ayuda** (it/utopia-crm-ladiaria#230). Por ejemplo, «Qué cuenta», «Productos que busca» y «Qué hace», en vez de los nombres internos. Las opciones también cambian de nombre: «Pool OR cualquiera» pasa a ser «Todos los productos de la suscripción (no mira la lista)»
- **La ficha está en secciones** (qué busca, qué hace, cuándo se saltea) y arriba explica en dos líneas qué es una regla de precio, con un enlace a cómo funcionan, con diagramas y ejemplos. Cada instalación puede apuntar ese enlace a su propio manual
- La opción «Reemplaza uno» dice que no funciona: una regla con esa opción, si se cumple, impide calcular el precio
- Las reglas funcionan igual que antes: ningún precio cambia
- Deployment: se requieren migraciones (sólo los textos, sin cambiar las tablas) y compilar las traducciones. Opcional: el setting del enlace a la ayuda
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-03 — utopia-crm-ladiaria-229-sacar-descuentos-avanzados Se sacan los «Descuentos avanzados», que nunca funcionaron

- **El tipo de producto «Descuento avanzado» y la pantalla «Descuentos avanzados» del admin dejan de existir** (it/utopia-crm-ladiaria#229). Quedaron a medio hacer en 2022: la facturación nunca los aplicó, así que un producto de ese tipo no descontaba nada
- **Los descuentos por porcentaje se ven con el ícono de descuento** en la ficha del contacto y en las pantallas del registro de ventas. Hasta ahora aparecían como «Producto en papel»
- **Nota para actualizar otra instalación:** la migración se frena, sin borrar nada, si encuentra productos de tipo «Descuento avanzado» o filas de descuentos avanzados. Hay que cambiarles el tipo a esos productos y borrar esas filas antes de migrar
- Deployment: se requieren migraciones (borra las dos tablas de los descuentos avanzados, vacías) y compilar las traducciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-02 — utopia-crm-ladiaria-90-otro-no-cuenta-por-cantidad Los productos «Otro» nunca cuentan para el descuento por cantidad

- **Un producto «Otro» (un libro, una colaboración) ya no cuenta para el descuento por cantidad, tenga o no tildado «Fuera de los descuentos generales»** (it/utopia-crm-ladiaria#90). Antes, uno agregado sin el tilde hacía que una suscripción de un solo producto contara como de dos, y le daba el descuento. Dependía de que quien cargaba el producto se acordara del tilde
- Las ayudas de «Tipo» y de «Fuera de los descuentos generales» lo dicen
- Una suscripción que ya tenía el descuento sólo por un producto «Otro» sin el tilde deja de tenerlo desde su próxima factura
- Deployment: se requieren migraciones (sólo los textos de ayuda, sin cambiar las tablas) y compilar las traducciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-02 — utopia-crm-ladiaria-226-ayuda-ficha-producto La ficha del producto explica cada campo

- **Cada campo de la ficha del producto tiene su texto de ayuda**: qué decide y qué pasa si se cambia en un producto que ya se vende. Por ejemplo, que cambiar el precio vale desde la próxima factura de todas las suscripciones que lo tienen, que «Activo» no saca al producto de las facturas, y que la factura toma la dirección y la ruta del producto con la prioridad más baja (it/utopia-crm-ladiaria#226)
- **«Tiene un descuento implícito» pasa a llamarse «Fuera de los descuentos generales»**, que es lo que hace: el producto no cuenta para el descuento por cantidad ni recibe los descuentos porcentuales sin producto objetivo. Se tilda en los productos que ya traen su descuento en el precio y en los de única vez (it/utopia-crm-ladiaria#90)
- Los campos que el CRM no usa (frecuencia de facturación, tipo de renovación, período de suscripción, código interno) dicen que son informativos, y se corrigen las ayudas de «Se puede ofrecer», «Producto objetivo», «Tipo de suscripción del CMS» y «Categoría del descuento»
- Deployment: se requieren migraciones (sólo los textos, sin cambiar las tablas) y compilar las traducciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-02 — utopia-crm-ladiaria-227-texto-unica-vez Los textos de «Única vez» ya no dicen que el producto no se entrega

- **Un producto de «Única vez» no pide dirección en la suscripción, pero puede entregarse**: un libro o una revista se entregan una vez, aparte de las entregas de la suscripción. «Pide dirección» en la ficha del producto, la ayuda de «Periodicidad de edición» y la suscripción gratis decían «no se entrega», que sólo vale para un curso (it/utopia-crm-ladiaria#227)
- Ahora dicen que no pide dirección en la suscripción y que, si hay que entregarlo, la entrega se coordina aparte. El CRM se comporta igual que antes
- Deployment: se requieren migraciones (sólo el texto de ayuda, sin cambiar las tablas) y compilar las traducciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-02 — utopia-crm-ladiaria-227-digital-en-la-ficha La ficha del producto muestra «Digital» y si el producto pide dirección

- **«Digital» aparece en la ficha del producto**, en «Información», con su texto de ayuda, y como filtro en la lista de productos. Hasta ahora no estaba en la pantalla: no se podía marcar un producto como digital desde el admin (it/utopia-crm-ladiaria#227)
- **Un dato nuevo, «Pide dirección», dice si el producto pide dirección al venderlo y por qué**: «Sí: se entrega en papel», «No: es digital, se entrega al email» o «No: es de "Única vez", no se entrega». Muestra lo guardado: cambia al guardar el producto
- Deployment: no se requieren migraciones (sí compilar las traducciones)
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-02 — utopia-crm-ladiaria-224-cursos-sin-direccion Los cursos y demás productos de «Única vez» ya no piden dirección

- **Un producto de suscripción con periodicidad «Única vez», como un curso, ya no pide dirección** al venderlo: Agregar producto, Cambio de productos, la retención y la suscripción gratis lo tratan como a un digital (it/utopia-crm-ladiaria#224). No se entrega, y su factura ya iba al email
- **Qué productos se entregan en papel lo decide una sola regla**: ni digitales ni de «Única vez». La usan los formularios que piden dirección y la facturación, que antes repetían cada uno su versión
- **En la ficha del producto, «Digital» y «Periodicidad de edición» explican qué deciden**: que el producto no pide dirección y que su factura va al email, y que uno de «Única vez» se saca solo de la suscripción después de facturarse
- Deployment: se requieren migraciones (sólo los textos de ayuda, sin cambiar las tablas) y compilar las traducciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-12-02 — gl197-papel-sin-direccion La retención pide la dirección de los productos en papel que se agregan

- **Al agregar un producto en papel desde la retención, se elige su dirección en el mismo formulario**, como en Agregar producto y Cambio de productos. Antes se creaba sin dirección y había que cargarla en la edición de la suscripción: si nadie lo hacía, el producto no entraba en ningún recorrido (it/utopia-crm-ladiaria#197)
- El selector sugiere la dirección a la que ya va un producto en papel de la suscripción, y si no la dirección por defecto del contacto. Sin dirección, o con la de otro contacto, el formulario vuelve con el error y no se guarda nada. Los productos digitales no la piden
- Cuando el formulario vuelve por una fecha de inicio inválida, sigue mostrando los productos para agregar
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-30 — gl209-bulk-delete-campaign-status-levels Borrar estados de campaña ya no se lleva puestos a los contactos trabajados ni a los exitosos

- **Por defecto, «Borrar estados de campaña en masa» sólo saca de la campaña a los contactos que todavía no se trabajaron** (los que siguen en «No se contactó aún» y no tienen resolución). Hasta ahora borraba a todos los del CSV, también a los que ya se habían llamado y a los que terminaron en venta, y con ellos se perdía lo que las estadísticas de la campaña decían de esos contactos (it/utopia-crm-ladiaria#209)
- **Se puede elegir borrar más**: también los trabajados menos los exitosos, o todos, también los exitosos
- **Antes de borrar, la pantalla muestra un resumen** de cuántos contactos del CSV se borran, cuántos se saltean y cuántas actividades pendientes se van con ellos, y recién se borra al confirmar. Las actividades pendientes de los contactos salteados quedan
- Deployment: no se requieren migraciones (sí compilar las traducciones)
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-30 — gl208-paid-on-traduccion El estado de una factura paga con fecha sale en español

- **Las facturas pagas con fecha de pago dicen «Pago el AAAA-MM-DD»**, en vez de «Paid on AAAA-MM-DD» en inglés. Le pasaba sobre todo a las cobradas por MercadoPago o por débito, que siempre tienen fecha, y hacía parecer que estaban en otro estado que las que dicen «Pago» (it/utopia-crm-ladiaria#208)
- Es sólo el texto: el estado de la factura no cambia
- Deployment: no se requieren migraciones (sí compilar las traducciones)
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-27 — gl205-permiso-ver-metricas Nuevo permiso «Puede ver métricas»

- **Nuevo permiso «Puede ver métricas»**, para dar acceso a las métricas a quien no tiene que estar en Finanzas ni en Admins (it/utopia-crm-ladiaria#205)
- El repo base sólo lo declara: lo usa el paquete de customización para su menú de Métricas. Se asigna en el admin, a un grupo o a una persona
- Deployment: se requieren migraciones (no cambian las tablas)
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-26 — gl192-incidencias-sin-cascada Borrar una suscripción ya no borra sus incidencias

- **Cuando se borra una suscripción, sus incidencias y las actividades de esas incidencias quedan en la ficha del contacto**, sin suscripción asociada. Antes se borraban con ella, y para borrar una suscripción desde el admin hacía falta también el permiso de borrar incidencias y actividades (it/utopia-crm-ladiaria#192)
- Las tareas programadas y el registro de la venta de esa suscripción se siguen borrando con ella: sin la suscripción no tienen sentido
- Deployment: se requieren migraciones (no cambian las tablas)
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-26 — gl191-ocultar-authorization-en-errores Los mails de error ya no muestran la API key de quien llamó

- **Los mails de error que el CRM manda a informática tapan la API key y el usuario y contraseña de quien llamó a la API.** Hasta ahora salían completos, porque Django sólo tapa lo que se llama «key», «token», «secret» y parecidos, y la key viaja en el encabezado de autorización (it/utopia-crm-ladiaria#191)
- El resto del mail queda igual, así que sigue sirviendo para diagnosticar el error
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-25 — gl185-vistas-de-clase-sin-chequeo Crear y actualizar suscripciones gratuitas pide el permiso, como decía

- **Crear o actualizar una suscripción gratuita pide el permiso «Puede establecer suscripciones gratuitas».** El botón ya lo pedía, pero la pantalla dejaba entrar a cualquiera con el link, incluso sin haber entrado al CRM (it/utopia-crm-ladiaria#185). El botón «Actualizar suscripción gratuita» de la ficha pedía ser de Managers: ahora pide el mismo permiso, así que un Manager sin el permiso deja de verlo
- **El alta de una suscripción corporativa pide el permiso del botón**, y editar una suscripción pide ser usuario del CRM. Son las pantallas del repo base, que un paquete de customización puede reemplazar por las suyas
- **El registro de llamadas a APIs por la API pide una API key**, porque escribe en la base de datos
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-25 — gl183-permisos-y-chequeos-de-acceso Tres permisos nuevos y chequeos de acceso que no hacían lo que parecía

- **Tres permisos nuevos**, para darle a un grupo que no es Admin lo que hoy es sólo de Admins o de Managers: «Puede exportar contactos», «Puede subir la lista de no llamar» y «Puede activar suscripciones en la web» (it/utopia-crm-ladiaria#184). Ningún grupo los recibe al migrar
- **Exportar la lista de contactos a CSV es sólo para Managers**, o para quien tiene el permiso nuevo. Antes el botón se escondía, pero cualquier usuario podía exportar con un link (it/utopia-crm-ladiaria#183)
- **Las facturas y las actividades de la ficha, y agregar una dirección, piden haber entrado al CRM.** Antes se podían pedir sin sesión
- **Admins puede editar el estado de un contacto en una campaña** y usar la búsqueda manual de direcciones, que se le escondían por error. El borrado masivo de estados de campaña ya no se le muestra a Managers, que no podía usarlo
- Deployment: se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-25 — gl181-permiso-fusionar-contactos Permiso para combinar contactos

- **Nuevo permiso «Puede combinar contactos»**, en los contactos, para que un paquete de customización deje combinar fichas duplicadas a un grupo que no es Admin (it/utopia-crm-ladiaria#181). Es el mismo tipo de permiso que ya existía para combinar direcciones
- El permiso no se le da a ningún grupo: se asigna desde el admin
- Deployment: se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-25 — gl167-prioridad-facturacion La prioridad de facturación desempata siempre igual, y dos productos ya no pueden tenerla repetida

- **Cuando dos productos de una suscripción tienen la misma prioridad de facturación, gana siempre el que se creó primero.** Antes la base de datos elegía cualquiera de los dos, y podía cambiar de una noche a la otra. Ese producto es el que le da a la factura la dirección y la ruta (it/utopia-crm-ladiaria#167)
- **Un producto sin prioridad pierde siempre** contra cualquiera que tenga número, sea cual sea la base de datos
- **El formulario del producto no deja guardar una prioridad que ya tiene otro producto activo** de tipo Suscripción u Otro, y dice cuál. La prioridad se puede dejar vacía. Los empates que ya existían no traban editar los demás campos de esos productos
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-24 — gl177-email-check-una-vez Guardar un contacto le pregunta una sola vez a la web por el email

- **Guardar desde «Editar contacto» tarda unos 2,5 segundos menos.** El guardado le preguntaba dos veces a la web si el email estaba libre: una al validar el formulario y otra al guardar, con los mismos datos. Cada pregunta tarda unos 2,5 s en producción, y guardar un contacto tardaba unos 6 s (it/utopia-crm-ladiaria#177)
- El aviso «Contacto guardado» sale sólo si el contacto se guardó
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-24 — gl175-merge-work-phone Al fusionar contactos, el teléfono del trabajo y la ocupación elegidos se guardan bien

- **El teléfono del trabajo que se elige al fusionar queda en la ficha.** Antes se guardaba el teléfono común en su lugar, y si la ficha no tenía teléfono común la fusión fallaba (it/utopia-crm-ladiaria#175)
- **La ocupación elegida se guarda aunque su código empiece con cero** (por ejemplo «011», oficiales de las Fuerzas Armadas). Antes ese código perdía el cero y la fusión apuntaba a una ocupación que no existe
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-24 — gl176-etiquetas-contacto Sacar una etiqueta de un contacto funciona con la ✕ de cualquier etiqueta

- **El campo Etiquetas de «Editar contacto» muestra todas las etiquetas**: crece con ellas, en vez de mostrar una sola fila con scroll (it/utopia-crm-ladiaria#176)
- **La ✕ borra cualquier etiqueta al primer click.** Antes, en una ficha con muchas etiquetas, la ✕ de una etiqueta que no estaba en la última fila bajaba el scroll hasta el final y no borraba nada: había que borrar con el teclado todas las que estaban después
- El filtro por etiquetas de la lista de contactos se comporta igual
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-24 — gl173-soltar-google-trancado La cola de takeovers resuelve el email que en la web es sólo el login de Google de otra cuenta

- **Un supervisor ya puede resolver desde la cola el email que en la web es sólo el login de Google de otra cuenta**, registrada con otra dirección. Antes el operador veía «avisá a tu supervisor para que lo derive a soporte web» y lo arreglaba informática a mano (it/utopia-crm-ladiaria#173)
- **Casi siempre es la misma persona:** el email de su cuenta cambió y el login de Google se quedó con el viejo. Al aprobar, la web le saca ese login a esa cuenta y el email queda libre para el contacto. No se borra ninguna cuenta: quien sea su dueño sigue entrando con su contraseña
- **La cola muestra qué cuenta pierde el login de Google**, con su contacto y si tiene una suscripción activa, para mirarlo antes de aprobar
- Deployment: no se requieren migraciones. Necesita el cambio del CMS (`utopia_cms_ladiaria`, mismo issue); sin él, el CRM se comporta como antes
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-24 — gl169-fusion-etiqueta-y-campanias Al fusionar contactos, la ficha que queda recibe el historial de campañas y no la marca de eliminar

- **La ficha que queda ya no recibe la etiqueta `eliminar`.** La fusión le copia las etiquetas de la ficha descartada, y si esa ficha ya venía de otra fusión, le copiaba también la marca. Así, una ficha con suscripciones activas podía quedar marcada para eliminar (it/utopia-crm-ladiaria#169)
- **El historial de campañas de la ficha descartada pasa a la que queda**: las campañas donde ya se la contactó o se terminó con ella. Antes, si la ficha que queda estaba en alguna campaña, ese historial se borraba entero. Si estaban las dos en la misma campaña, queda lo de la ficha que queda
- **Las campañas abiertas de la ficha descartada se borran**: «No se contactó aún», «Llamado, no se pudo contactar» y los cambios de turno, igual que la fusión ya borraba sus actividades pendientes. Antes, si la ficha que queda no estaba en ninguna campaña, la descartada las conservaba con su vendedor: el vendedor la tenía asignada vacía, y la consola podía esconderla
- Las fusiones ya hechas no cambian
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-20 — gl18-gl91-codigo-muerto Se sacan los restos de un proyecto que dejó de usar el CRM

- **Se borran de las suscripciones tres campos que el CRM nunca usó:** la fecha de compra y las dos marcas de sincronización con Zoho. Los cargaba sólo el paquete de una instalación que ya no usa el CRM (it/utopia-crm-ladiaria#91). La fecha de compra aparecía en el admin, pero repetía la fecha de creación. Para saber cuándo se vendió una suscripción se usa la fecha de creación
- **Se borra la traducción `es_CO`** (español de Colombia), que tampoco se usaba: el CRM ofrece inglés y español. Para actualizar las traducciones, `makemessages -l es` en vez de `-a`
- Si otra instalación cargaba esos campos o tenía `es-co` en `LANGUAGES`, tiene que dejar de hacerlo antes de actualizar
- Deployment: migración `core.0128_remove_subscription_cambio_fields`, que borra las tres columnas de las suscripciones y de su historial. **Correrla apenas se mergea:** hasta entonces, guardar una suscripción da error
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-20 — gl18-gl91-codigo-muerto Se borra la pantalla de factura suelta que quedó a medio hacer

- **Se borra la pantalla para crear a mano una factura sin suscripción**, que nunca se terminó: desde 2024 no tenía dirección y nadie podía llegar a ella (it/utopia-crm-ladiaria#18)
- No cambia nada para quien usa el CRM: en la diaria, las facturas sueltas se hacen desde las pantallas de compra de única vez del call center
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-20 — gl162-send-html-email-django Los mails con plantilla HTML pasan por la configuración de mail del CRM

- **Los avisos con formato HTML, como los errores de MercadoPago y las compras de única vez, se mandan igual que el resto de los mails del CRM.** Antes iban directo al servidor de mail y se salteaban la configuración: por ejemplo, no llevaban el «responder a» que tienen los demás avisos (it/utopia-crm-ladiaria#162)
- El contenido y los destinatarios de esos avisos no cambian. Ahora llevan además identificador de mensaje, como todos los mails del CRM
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-17 — gl3-consola-sin-botones La consola de ventas ya no borra ni valida teléfonos a mano

- **Se sacan los botones ✓ y ✗ de cada Teléfono y Celular en la consola.** Desde la consola ya no se borra ningún número. Borrar un número equivocado va a pasar por una regla acordada con supervisión (it/utopia-crm-ladiaria#3)
- **El número se valida solo cuando el contacto tiene uno solo y se habló con la persona:** al agendar, al rechazar, al cerrar con contacto o al hacer una venta desde la consola. No se valida con los motivos de `SELLER_CONSOLE_PHONE_NOT_VALIDATED_REASONS` (en la diaria, «Número y email incorrectos» y «Falleció»), porque indican que quien atendió no era la persona
- **Con dos números no se valida ninguno**, porque no hay forma de saber en cuál atendió la persona. El teléfono institucional cuenta como otro número
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-17 — gl3-validar-whatsapp Un teléfono también se puede validar por WhatsApp

- **«WhatsApp» es un origen nuevo de la validación de Teléfono y Celular**, para cuando la persona nos escribe desde ese número (it/utopia-crm-ladiaria#3)
- **`Contact.validate_phone_number()`** valida el campo que tiene exactamente ese número, escrito de cualquier forma. Un número que ya estaba validado con una fecha más nueva la conserva. Lo usan los paquetes de customización que reciben mensajes
- Deployment: migración `core.0127_phone_validation_source_whatsapp` (sólo cambia las opciones del origen)
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-17 — gl3-consola-telefonos La consola de ventas valida o borra cada teléfono

- **En la consola, cada Teléfono y Celular tiene dos botones:** ✓ «Es el número de la persona», que lo valida, y ✗ «Número equivocado: borrarlo», que lo borra después de preguntar. Actúan en el momento, sin recargar la pantalla ni perder lo escrito en la actividad (it/utopia-crm-ladiaria#3)
- **Si el contacto tiene un solo número, se valida solo** al cerrar la llamada con un resultado en el que se habló con la persona (los de estado «Contactado» o «Finalizado con contacto»). No se valida con los motivos de `SELLER_CONSOLE_PHONE_NOT_VALIDATED_REASONS` (en la diaria, «Número y email incorrectos» y «Falleció»). Con dos números, lo marca el vendedor
- **El número borrado queda en el historial del contacto**, con quién lo borró y el motivo. Validar o borrar no dispara la sincronización con la web
- Deployment: no se requieren migraciones. Setting nuevo opcional: `SELLER_CONSOLE_PHONE_NOT_VALIDATED_REASONS`
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-17 — gl3-telefonos-validados Cada teléfono del contacto guarda si está validado

- **Teléfono y Celular guardan cuándo se validaron y por qué vía** (call center, llamada entrante o web). La ficha del contacto y la consola de ventas muestran una etiqueta «Validado» al lado del número, con la fecha y el origen al pasar el mouse. Un número sin la etiqueta está sin verificar (it/utopia-crm-ladiaria#3)
- **Cambiar el número le saca la validación**, salvo que el mismo cambio valide el número nuevo. Escribir el mismo número de otra forma (con espacios, sin el +598) no la saca
- En el admin los campos se ven, pero no se editan: los ponen los procesos que confirman el número, que llegan en otros cambios
- Deployment: migración `core.0126_contact_phone_validation`
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-16 — gl145-direccion-exterior-vista-general La vista general dice de qué ciudad y país es una dirección del exterior

- **En la tarjeta Información de contacto de la vista general, una dirección del exterior muestra calle, ciudad y país** («131 Lake Shore Dr, Newnan, Estados Unidos»). Antes mostraba sólo la calle, y no se sabía dónde quedaba (it/utopia-crm-ladiaria#145)
- **Las direcciones de un país con departamentos cargados se ven igual que antes**, sólo con la calle
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-16 — gl144-pais-direccion-sin-estado La ficha muestra el país de una dirección sin departamento

- **La línea País de cada dirección muestra el país de la dirección.** Lo sacaba del departamento, así que una dirección del exterior (por ejemplo de PayPal) mostraba «-» con una advertencia roja, aunque el país estaba guardado (it/utopia-crm-ladiaria#144)
- **La advertencia por falta de departamento sale sólo cuando corresponde:** si la dirección no tiene país, o si su país tiene departamentos para elegir. Una dirección del exterior no tiene departamento que elegir, así que ya no la muestra
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-16 — gl143-moneda-montos Los montos que no son en pesos dicen su moneda

- **Los montos en otra moneda llevan la moneda adelante** («USD 6,00»): el último pago y el saldo en la vista general del contacto, la columna Monto de la pestaña Facturas, y los productos, descuentos y totales del detalle de la factura. El último pago decía «$6,00» para una factura en dólares, y se leía como pesos (it/utopia-crm-ladiaria#143)
- **Los montos en pesos se ven igual que antes**
- **Las suscripciones en otra moneda ya no muestran la línea «Precio: No hay precios en esta moneda»**: la moneda está en la línea de abajo
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-12 — gl130-ficha-extra-actions La ficha del contacto admite botones de un paquete de customización

- **La barra de botones de la ficha** (Nueva actividad, Nueva incidencia…) **tiene un lugar nuevo al final**, para que un paquete de customización agregue sus propios botones. Antes había que copiar la ficha entera. La diaria lo usa para el botón «Vender producto de una única vez» (it/utopia-crm-ladiaria#130)
- Sin un paquete que lo use, la ficha se ve igual que antes
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-11 — gl126-pais-factura-y-bloque-suscripcion El detalle de la factura muestra el país de facturación

- **El detalle de la factura muestra el país de facturación** cuando la factura lo tiene, debajo de la ciudad. Se guardaba pero no se veía. Las facturas que no lo tienen (las de pesos no lo completan) no muestran un campo vacío
- **La tarjeta de la suscripción tiene un lugar nuevo, a todo el ancho**, debajo de los datos, para que un paquete de customización agregue ahí lo suyo. El que había estaba en una columna angosta, donde una tabla no entraba. La diaria lo usa para los cobros de PayPal (it/utopia-crm-ladiaria#126)
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-10 — gl123-sumas-por-moneda Ningún total de plata mezcla monedas

- **Los totales suman sólo la moneda local**: el filtro de facturas, la deuda del contacto y el listado de deudores. Lo que esté en otra moneda se muestra aparte, con su cantidad y su suma en esa moneda, y nunca se suma a los pesos. Mientras no haya facturas en otra moneda no cambia ningún número
- **La deuda en otra moneda se ve aparte** en la ficha y en las facturas del contacto
- **El listado de deudores muestra lo que se debe**: la columna de deuda y el total de abajo sumaban todas las facturas del contacto, también las pagas. Ahora suman sólo las vencidas impagas (la exportación a CSV ya lo hacía bien)
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-10 — gl122-pais-de-la-direccion Las direcciones toman el país de su departamento

- **Una dirección que se guarda sin país toma el de su departamento.** Ninguna pantalla ni integración que crea direcciones les ponía el país, así que desde que el país pasó a ser un campo propio nacían sin él (13.966 en la diaria), aunque en la ficha se viera por el departamento
- **Las direcciones que ya existían sin país se completan igual**, si tienen departamento. Las que no tienen departamento quedan como estaban
- **Una dirección que trae su país lo conserva**, como las direcciones de facturación del exterior
- Deployment: se requieren migraciones (`core`)
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-10 — gl120-moneda La suscripción y la factura tienen moneda

- **Cada suscripción y cada factura dicen en qué moneda están.** Todas las que ya existen quedan en pesos, y las nuevas también, salvo que se creen en otra. Es la base para las suscripciones en dólares por PayPal (it/utopia-crm-ladiaria#64)
- **La factura toma la moneda de su suscripción** al facturarla, y después no cambia. La moneda se ve en la ficha del contacto (resumen y tarjeta de la suscripción) y en el detalle de la factura, sólo para informar: no se edita en ninguna pantalla
- **En una suscripción en otra moneda, la ficha no muestra un precio en pesos**: dice que no hay precios en esa moneda
- **Una suscripción en otra moneda no se factura con la facturación de siempre**: los precios de los productos están en pesos, y el CRM nunca convierte. Da un error que lo explica
- **La factura puede guardar la cotización** con la que se emitió su comprobante fiscal. Las notas de crédito ahora guardan los centavos
- Deployment: se requieren migraciones (`core` e `invoicing`)
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-10 — gl116-retirar-filtros-de-contactos Se retira la pantalla «Filtros de contactos» de Soporte

- **La entrada «Filtros de contactos» ya no está en el menú de Soporte**: era para mantener listas de Mailtrain, no para filtrar contactos, y crear o editar un filtro daba error 500. Para filtrar contactos está el filtro de contactos de la diaria
- **Los filtros guardados no se borran**: siguen en el admin, por si hace falta consultar alguno
- **Se van también los comandos que sincronizaban con Mailtrain**, que hacía tiempo que no corrían
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-06 — gl110-etiquetas-sin-datos Imprimir etiquetas ya no da error cuando no hay ninguna para imprimir

- **Un día sin etiquetas ya no da error 500**: el PDF sale con una página que dice «No hay etiquetas para imprimir». Vale para todas las pantallas de etiquetas, porque el error estaba en un solo lugar
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-06 — gl107-lectura-csv Una sola forma de leer los CSV que sube la gente

- **Las planillas de Excel se leen bien en todas las pantallas de este repo**: con «CSV» común, con «CSV UTF-8» y con punto y coma. Antes daban error 500 o se cargaban mal sin avisar
- **La lista de no llamar ya no puede guardar un número con caracteres de más**, que no coincidiría con nadie. En la copia local, la lista actual está limpia
- **Importar contactos ya no corre los datos** de una fila con más columnas que el encabezado: el nombre terminaba en el apellido
- **Imprimir etiquetas del día vuelve a aceptar la lista de excluidos**: daba error 500 con cualquier archivo
- Deployment: no se requieren migraciones. Tiene que subir antes que el cambio de `utopia-crm-ladiaria`
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-06 — gl105-csv-consultas-agrupadas Buscar contactos existentes: cualquier CSV de una planilla, y los emails en una consulta

- **Un CSV que no está en UTF-8 o con una fila corta ya no da error 500**: es lo que pasaba con el «CSV» común de Excel y con las filas con menos columnas que el encabezado
- **2.000 emails pasan de casi 3 minutos a menos de un segundo**: se buscan todos en una consulta, con la suscripción activa y la campaña en la misma
- **Los teléfonos hacen una consulta por fila en vez de tres**, pero tardan casi lo mismo: buscar los dígitos dentro del número sigue siendo lo que cuesta
- Deployment: no se requieren migraciones. No cambia lo que encuentra la pantalla
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-06 — gl106-buscar-telefono Todos los buscadores de teléfono encuentran el número con el 0 inicial y con espacios

- **`099123456` y `099 123 456` ahora encuentran a la persona** en la lista de contactos, las tareas programadas y las facturas: los números se guardan con el código de país, así que antes no coincidían
- **Una sola regla para todos**, también para «Buscar contactos existentes»: limpia lo escrito y prueba con y sin los ceros iniciales, si quedan al menos 7 dígitos. Así `0123` sigue buscando documentos y no todos los números con `123`
- **Un valor sin dígitos no encuentra a nadie**: un `+` en un buscador de teléfono devolvía a todos los que tienen teléfono
- Deployment: no se requieren migraciones. Tiene que subir antes que el cambio de `utopia-crm-ladiaria`
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-06 — gl105-telefono-cero-inicial Buscar contactos existentes encuentra los teléfonos escritos con el 0 inicial

- **Un número escrito `099…` ahora encuentra a la persona**: los teléfonos se guardan con el código de país, así que antes no coincidía y la persona aparecía como si fuera un contacto nuevo. Se busca con y sin el 0, para seguir encontrando los números viejos guardados con el 0
- **Los ceros iniciales no cuentan para el mínimo de 7 dígitos**: sin ellos, `0000000` quedaría vacío y coincidiría con todos los contactos
- Las instrucciones de la pantalla dejan de pedir que se escriba sin el 0
- Deployment: no se requieren migraciones. Cambia qué encuentra la pantalla
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-06 — gl105-telefonos-minimo-digitos Buscar contactos existentes: mínimo de 7 dígitos para los teléfonos e instrucciones corregidas

- **Un teléfono con menos de 7 dígitos ya no se busca**: un `N/A` o un guion en el CSV coincidían con todos los contactos de la base y los cargaban en memoria. Ahora esos valores aparecen en una tabla aparte, para corregirlos, y no entre los que no tienen coincidencia
- **El CSV «UTF-8» de Excel funciona**: antes no reconocía la primera columna y daba todas las filas como sin coincidencia
- **Las instrucciones dicen lo que la pantalla hace**: el número con el 0 inicial en general no se encuentra, la columna va en minúsculas, y la lista de sin coincidencia no se puede subir tal cual a la importación. También se corrigen erratas de la traducción
- Deployment: no se requieren migraciones. Cambia qué busca la pantalla
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-05 — gl104-sacar-finished-list Se saca la lista vieja de estados de cierre de los settings

- **`ISSUE_STATUS_FINISHED_LIST` sale de los settings del repo**: qué estados son de cierre lo decide la casilla «Terminal» del admin, y nada más la leía salvo la migración que marcó los estados
- **Una instalación que todavía no migró no pierde sus estados de cierre**: la migración conserva el valor por defecto que tenía esa lista, y sigue respetando la lista de quien la tenga en su configuración
- Deployment: no se requieren migraciones nuevas
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-05 — gl103-contador-finalizadas El CSV de deudores cuenta bien las incidencias finalizadas

- **La columna de incidencias de facturación finalizadas del CSV de deudores mostraba las abiertas**: las dos columnas salían con el mismo número. Ahora cuenta las que están en un estado de cierre
- Se saca el contador equivalente por subcategoría, que tenía el mismo error y nadie usaba
- Deployment: no se requieren migraciones. Cambia el número de esa columna
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-05 — gl102-test-import-tipo-documento El test de importar contactos no depende de un paquete de customización

- **El test del tipo de documento inválido ya no falla con un paquete instalado que tipifica documentos**: comprueba que el tipo inválido no se crea, en vez de que el contacto quede sin tipo
- Sólo cambia un test
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-05 — gl95-bloquear-desmarcar-estado Un estado de cierre con incidencias no se puede desmarcar

- **La casilla «Terminal» no se puede desmarcar mientras el estado tenga incidencias**: hacerlo reabría todas y les borraba la fecha de cierre, y volver a marcarla les ponía la de ese día. Para desmarcarlo, primero hay que pasarlas a otro estado
- **Marcar la casilla no cambia**: cierra con la fecha de hoy las incidencias sin fecha y sigue pidiendo confirmar
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-05 — gl101-filtro-incobrables-pagas Filtro de facturas: incobrables pagas o debitadas

- **Nueva opción en el filtro de estado de facturas** para encontrar las facturas dadas por incobrables que igual se cobraron, por pago o por débito. Deja afuera las anuladas, porque esa plata puede no haber quedado
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-05 — gl99-fecha-cierre-regla La fecha de cierre de una incidencia siempre acompaña al estado

- **Una incidencia en estado terminal tiene fecha de cierre, y cualquier otra no**: cerrarla pone la de hoy, pasar de un estado terminal a otro la conserva y reabrirla, desde donde sea, la borra. Antes reabrirla dejaba la fecha puesta, y la incidencia quedaba oculta en la consola de comunidad
- **La consola de comunidad decide por el estado**, como el resto del sistema: la fecha dice cuándo se cerró, no si está cerrada
- Deployment: no se requieren migraciones. Hay que normalizar los datos antes, porque el próximo guardado aplica la regla a las incidencias viejas
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-04 — gl96-cerrar-alta-suscripcion-admin Las suscripciones ya no se pueden crear desde el admin

- **La pantalla de alta de suscripciones del admin queda cerrada para todos, superusuarios incluidos**: las suscripciones se crean desde el contacto, y esa pantalla se salteaba ese flujo y armaba un desplegable con todas las direcciones de la base
- **El formulario del admin ya no puede listar todas las direcciones**. Editar una suscripción sigue igual, con las direcciones de su contacto
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-04 — gl96-sacar-admin-invoiceitem Los ítems de factura ya no tienen una pantalla propia en el admin

- **Se saca la pantalla de ítems de factura del admin**: armaba un desplegable con todas las facturas y otro con todas las suscripciones, y abrirla dejó sin memoria al servidor de producción, con errores 502 para otros usuarios durante unos segundos
- **Los ítems se siguen viendo y editando dentro de su factura**, como se hacía siempre. Nada usaba la pantalla que se saca
- Deployment: no se requieren migraciones. Los enlaces viejos a esa pantalla responden 404
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-04 — gl87-estados-terminales Qué estados de incidencia son de cierre se decide desde el admin, y renombrarlos ya no rompe nada

- **Cada estado de incidencia tiene una casilla «Terminal» en el admin**, que reemplaza a la lista `ISSUE_STATUS_FINISHED_LIST` de la configuración de cada servidor. La puede cambiar sólo quien tiene un permiso propio. La migración marca sola los estados que ya estaban en la lista de cada instalación
- **Marcar o desmarcar un estado con incidencias pide confirmar con el número**, y en el mismo paso las cierra con la fecha de hoy o las reabre. El historial de cada incidencia dice quién lo hizo. Los estados de los que dependen los cierres automáticos y los de las incidencias nuevas no pueden cambiar de lado
- **Renombrar un estado o una subcategoría ya no le cambia el slug**, que antes rompía sin aviso todo lo que lo busca por slug. El admin tampoco deja repetir un nombre, ni usar uno que sólo se diferencie en mayúsculas, tildes o signos
- Deployment: **se requiere migración** (`support/0044`), y **la lista tiene que seguir en la configuración cuando corre**. Después se puede sacar. Una customización que lea la lista pasa a leer el campo nuevo después de migrar
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-11-04 — gl92-primera-interaccion-no-encontrado El cambio de turno por «No encontrado» sólo en la primera interacción

- **El cambio de turno automático de la consola de ventas se afina**: un contacto pasa al otro turno sólo si la **primera interacción** con él en la campaña es un «No encontrado». Antes bastaba con que fuera el primer «No encontrado», así que contactos agendados, o con un «Llamar más tarde» previo, cambiaban de turno al no contestar
- Cuenta como interacción cualquier actividad anterior del contacto en esa campaña, de cualquier tipo y de cualquier vendedor. Por eso un contacto de la cola de actividades (agendas, «Llamar más tarde») ya no cambia de turno nunca
- Lo demás sigue igual: la llamada queda registrada como «No encontrado», el aviso al vendedor, los botones de turno según la hora y el setting que lo apaga
- Deployment: **no se requieren migraciones**
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-10-30 — gl35-cleanup-desmapeo-nl Se quita el envío de newsletters del CRM a la web, que estaba apagado

- **Se quita el envío completo de newsletters del CRM a la web**, el que reemplazaba las newsletters de la persona en la web por las del CRM cada vez que se guardaba un contacto. Desde el 2026-06-30 la web es la que manda en las newsletters y el CRM las lee y edita a demanda, así que ese envío estaba apagado por configuración y no hacía nada
- **Se va también el setting que lo apagaba**, `WEB_UPDATE_USER_NEWSLETTERS_ENABLED`. Si una instalación lo tiene en su configuración, queda sin efecto y se puede borrar
- Guardar un contacto sigue sincronizando con la web sus otros datos, igual que antes. La lectura y edición de newsletters contra la web no cambia
- **Para otras instalaciones:** una customización que importe la función quitada tiene que dejar de hacerlo en el mismo deploy
- Deployment: **no se requieren migraciones**
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-10-29 — gl72-cambio-de-turno La consola de ventas cambia de turno según la hora

- **El primer «No encontrado» de un contacto en una campaña lo pasa al otro turno**: en el turno de la mañana, como «Mover a la tarde», y en el de la tarde, como «Mover a la mañana». Así la siguiente llamada la hace el otro turno. Fuera de los dos turnos, y a partir del segundo «No encontrado», todo sigue como antes. La llamada queda registrada como «No encontrado», y el vendedor ve un aviso que dice que el contacto se pasó de turno
- **Durante un turno sólo se ofrece pasar al otro**: a la mañana se ve «Mover a la tarde» y a la tarde, «Mover a la mañana». Fuera de los turnos, los dos
- **Un contacto que se pasó de turno por su primer «No encontrado» no cuenta como contactado** en las estadísticas de campañas y vendedores, porque nadie atendió. Los que se mueven a mano siguen contando
- Funciona con exactamente dos turnos cargados (el que empieza primero es la mañana). El cambio automático se apaga con un setting nuevo, que viene prendido
- Deployment: **no se requieren migraciones**; sí **recompilar traducciones** (`compilemessages -l es`)
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-10-28 — gl71-cotizaciones-bcu Tabla de cotizaciones diarias

- **Nueva tabla de cotizaciones**, una por moneda y día, para las futuras facturas en moneda extranjera. Para una fecha se usa la cotización del día hábil anterior: la última publicada antes de esa fecha, así que fines de semana y feriados se saltean solos, sin calendario. Si la última es demasiado vieja, se rechaza con un error claro
- **Un comando nuevo la carga todos los días** desde una fuente que pone cada instalación por setting (en la diaria, el Banco Central del Uruguay, desde su paquete de customización). Trae varios días de una, así que se pone al día si un día falla. Nunca pisa una cotización que ya está: si no coincide con la fuente, avisa
- Una cotización se puede cargar a mano desde el admin como respaldo. Sin configurar monedas, el comando no hace nada
- Deployment: **se requieren migraciones** (`invoicing.0032_exchangerate`) y **recompilar traducciones** (`compilemessages -l es`). Para usarlo, configurar las monedas y la fuente, y agregar el comando al cron, antes de la facturación
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-10-27 — gl65-remove-billing Se quita el modelo Billing, que no se usaba

- **Se quita `Billing`, las "corridas de facturación"**, de cuando se facturaba a mano agrupando las facturas de cada corrida. Hoy se factura por día y el modelo no se usa más. También se van el vínculo de cada factura con su corrida, la vista que listaba las facturas de una corrida (ninguna URL la enrutaba) y los permisos de "billing" de la fixture de grupos
- **Las facturas no se borran**: el vínculo era opcional, y quitarlo elimina la columna, no filas
- **Para otras instalaciones:** si una customización tiene un modelo con FK a `Billing`, hay que borrarlo **antes** de migrar, y su migración tiene que declarar `run_before` sobre `invoicing.0031_remove_billing`. Si no, en una base nueva esa migración corre después y falla
- Deployment: **se requieren migraciones** (`invoicing.0031_remove_billing`)
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-10-26 — gl63-close-invoicing-issues-subcategorias El cierre automático de incidencias de cobranza vuelve a cerrar

- **El cierre automático nocturno de incidencias de facturación no cerraba ninguna**: comparaba la lista de subcategorías contra el estado de la incidencia, así que no encontraba nada. Ahora filtra por subcategoría, como dice el setting
- **Distingue a quien pagó de quien tiene la deuda dada por perdida.** Si la última factura saldada está paga o debitada, la incidencia se cierra como resuelta, igual que antes. Si es incobrable, se cierra con el estado que diga un setting nuevo (por ejemplo "no resuelto") y una nota que lo explica; sin el setting, queda abierta
- **El comando acepta `--dry-run`**, para ver qué cerraría sin cerrar nada. La primera corrida puede cerrar de una vez todo lo que se acumuló mientras no funcionaba
- Deployment: **no se requieren migraciones**; sí **recompilar traducciones** (`compilemessages -l es`), porque hay textos nuevos. Conviene correr el comando con `--dry-run` antes de la primera corrida del cron
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-10-26 — gl60-consola-vendedor-no-consolidados La consola del vendedor lista más de una subcategoría de "nunca pagó"

- **La consola del vendedor puede listar, junto con las incidencias de "nunca pagó", otras subcategorías que sean variantes de lo mismo** (por ejemplo, el no consolidado que debe 2 facturas o más). Antes, cuando una incidencia pasaba a la variante, desaparecía de la consola aunque siguiera asignada al vendedor
- Con más de una subcategoría, la página muestra una columna con la subcategoría de cada incidencia
- Se configura con un setting nuevo, opcional: sin él, todo sigue igual que antes
- Deployment: **no se requieren migraciones**
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-10-26 — gl61-contraste-link-aviso El link del aviso de "No entregado" se lee

- **El número de la incidencia que frena, en el aviso amarillo de nueva incidencia, ahora se ve oscuro y en negrita.** Antes salía blanco sobre amarillo y casi no se leía
- Deployment: **no se requieren migraciones**; sí **recompilar traducciones** (`compilemessages -l es`), porque cambia el texto del aviso
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-10-26 — gl61-logistica-no-entregado-abierto No se crean incidencias de logística mientras hay un "No entregado" abierto

- **Si el contacto tiene abierta una incidencia de servicio "No entregado", no se le puede crear una de logística.** Esa incidencia la crea el sistema cuando una suscripción pasa a una ruta especial: mientras está abierta, el diario no llega a propósito, y un "No llegó" no corresponde
- **El formulario avisa antes de que la persona cargue nada**: muestra un aviso con el link a la incidencia que lo frena y deja el botón de crear desactivado. Si igual se manda, el formulario lo rechaza con un error y conserva todo lo cargado
- Se prende con un setting nuevo, apagado por defecto: sin él, todo sigue igual que antes
- Deployment: **no se requieren migraciones**; sí **recompilar traducciones** (`compilemessages -l es`), porque hay textos nuevos, y prender el setting en la instalación que lo quiera
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-10-22 — gl57-csv-legible La planilla del cierre de agendas perdidas se lee sin conocer el sistema

- **La planilla que genera el cierre de agendas perdidas muestra los nombres de los estados y las resoluciones**, en el idioma de la instalación, en vez de sus códigos (2, 4, `SC`, `LS`). Antes había que tener una tabla al lado para entenderla
- **Las columnas de cómo está el contacto hoy van juntas y antes de las de cómo queda después del cierre.** Antes se intercalaban, y una fila parecía decir que el contacto ya estaba finalizado
- **Dos columnas nuevas para auditar: si el vendedor es interno y si la campaña está activa.** El encabezado también se traduce, y el archivo se abre bien en Excel, con los acentos
- **El resumen por pantalla también usa los nombres de los estados** en vez de los números
- Deployment: **no se requieren migraciones**; sí **recompilar traducciones** (`compilemessages -l es`), porque hay textos nuevos
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-10-22 — gl58-cierre-agendas-cron El cierre de agendas perdidas puede correr todos los días por cron

- **El cierre de agendas perdidas acepta un plazo en días además de una fecha fija**, para poder programarlo como rutina diaria: "cerrar todo lo que tenga más de 30 días". Sigue sin tener valor por defecto, para que nadie cierre agendas por accidente
- **La nota que deja en cada agenda cerrada ya no menciona el ticket original**: dice sólo que se cerró automáticamente por agenda perdida y la fecha
- **El cierre de agendas y la creación de repartos del día pueden correr en silencio**: con el nivel de detalle en cero no imprimen nada en una corrida normal, así el mail del cron llega sólo cuando algo falla. El cierre de agendas igual avisa si encuentra agendas sin estado de campaña, porque es una anomalía
- Deployment: **no se requieren migraciones**; sí **recompilar traducciones** (`compilemessages -l es`), porque cambia el texto de la nota
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-10-20 — gl19-pais-telefonos Los teléfonos de otro país muestran de qué país son

- **La ficha del contacto muestra los teléfonos de otro país en formato internacional y con la bandera del país.** Antes se veían en formato nacional y perdían el código de país: un celular argentino se leía como si fuera uruguayo. Los números del país local (el que configura la instalación) se siguen viendo como siempre
- **El botón "Llamar" ya no aparece en los números de otro país**, en la consola del vendedor, las rutas especiales y la vista de la incidencia: marcaba el número como si fuera local. Ahí también se muestra el número con su bandera
- Los números que el sistema no reconoce como válidos y el teléfono laboral (texto libre) se siguen viendo como antes, con el botón
- Deployment: **no se requieren migraciones** ni recompilar traducciones (no hay textos nuevos)
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-10-20 — gl45-whatsapp-callcenter Punto de extensión para sumar acciones de venta en la consola del vendedor

- **La consola del vendedor tiene un punto de extensión vacío en la columna "Acciones de Venta"**, debajo de Vender / Enviar promo y antes de Programar. Un paquete de customización puede sumar botones propios ahí sin copiar la plantilla
- Los botones de resultado de la llamada ya no están adentro del formulario de la consola, para que lo que se agregue pueda tener sus propios formularios (HTML no permite anidarlos). Siguen funcionando igual: mandan el formulario por JavaScript, y la fecha y la hora de Programar se le asocian con el atributo `form`
- Sin un paquete que lo use, la consola se ve exactamente igual que antes
- Deployment: **no se requieren migraciones** ni recompilar traducciones (no hay textos nuevos)
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-10-08 — gl21-contact-detail-extra-tabs Puntos de extensión para sumar pestañas a la ficha del contacto

- **La ficha del contacto tiene ahora dos puntos de extensión vacíos**: uno para agregar pestañas a la barra y otro para agregar sus paneles. Un paquete de customización puede sumar pestañas propias sin tocar el base ni copiar la plantilla entera
- Las pestañas agregadas aparecen después de "Mensajes de WhatsApp" y antes de "Facturas", que sigue siendo la última
- Sin un paquete que los use, la ficha se ve exactamente igual que antes
- Deployment: **no se requieren migraciones** ni recompilar traducciones (no hay textos nuevos)
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-10-06 — assign-sellers-filters Filtros y columnas nuevas en la asignación de contactos a vendedores

- **La lista de campañas para asignar contactos a vendedores muestra por defecto sólo las campañas activas.** Antes aparecían todas las que tuvieran algún contacto sin vendedor, incluidas cientos de campañas viejas. El filtro se puede cambiar para ver las inactivas o todas
- **Se agregó un filtro por nombre de campaña**, y tres columnas nuevas: si la campaña está activa o inactiva, su fecha de comienzo y su fecha de fin
- La página carga mucho más rápido: antes hacía tres consultas por cada campaña de la lista y ahora resuelve todos los conteos juntos
- Deployment: **no se requieren migraciones**; sí **recompilar traducciones** (`compilemessages -l es`), porque hay textos nuevos
- **Author:** Tanya Tree + Claude Opus 5.5

## 2026-09-15 — fix/invoice-admin-amount-required El admin ya no deja guardar una factura sin importe

- **Desde el admin se podía guardar una factura con el importe vacío.** El campo acepta nulos en la base (hay facturas viejas sin importe), y el formulario del admin heredaba eso. En la diaria, una factura editada así entró al archivo que se manda a la red de cobranza, que rechazó el archivo **entero** durante cinco días: ninguna factura nueva quedó disponible para pagar
- **Ahora el admin exige el importe al guardar**, con el mensaje estándar de campo obligatorio. Un importe de cero se sigue aceptando: hay facturas legítimas en cero
- No cambia el modelo ni ningún otro camino que cree facturas (facturación, altas por API); sólo el formulario del admin, y también aplica a los paquetes de customización que extienden ese admin
- Deployment: **no se requieren migraciones** ni recompilar traducciones (no hay textos nuevos)
- **Author:** Tanya Tree + Claude Opus 5

## 2026-09-11 — t1178 (seguimiento) La aclaración de comisión aparecía en ventas parciales que no la necesitaban

- Toda venta parcial ya validada mostraba el aviso "los componentes ya no dan esa cifra", incluso cuando el desglose la explicaba perfectamente: un `0 + 0 + 0 + 105` al lado de un total de 105. La comparación se hacía contra la previsión de comisión —que para una parcial vale 0 por definición— en vez de contra la suma de los componentes que la pantalla muestra
- Ahora el aviso aparece sólo cuando los componentes **realmente** no dan la cifra liquidada, que es el caso para el que se escribió: la venta se liquidó a un precio y el catálogo cambió después
- Deployment: **no se requieren migraciones**; sí **recompilar traducciones** (`compilemessages -l es`), porque el texto del aviso cambió
- **Author:** Tanya Tree + Claude Opus 5

## 2026-09-10 — t1178 La comisión de una venta ya validada se muestra como quedó, no como se recalcularía

- **La pantalla de detalle de un registro de venta mostraba 0 en ventas ya comisionadas.** Una venta parcial que se decide comisionar al validarla (marcando "Puede comisionarse") guarda la comisión y se la paga al vendedor, pero el detalle seguía mostrando el cálculo previo, que para una parcial da 0 por definición. El resultado era una pantalla diciendo "0 (Tarjeta de crédito) + 0 (1 productos) + 0 (1) + 105 (productos específicos) = 0" mientras el listado y la liquidación decían 105. La plata siempre estuvo bien calculada: lo que mentía era la pantalla
- **Ahora, una vez validada la venta, las dos pantallas informan la cifra que se le liquida al vendedor**, y el título pasa a decir "Comisión liquidada" en lugar de "Comisión calculada". Antes de validar no cambia nada: se sigue viendo la previsión
- **El total pasa a mostrarse destacado y el desglose queda debajo como referencia**, en vez de una sola línea que terminaba en un `=`. Cuando el desglose no explica la cifra, la pantalla ahora **dice por qué**: si el monto se ingresó a mano al validar, si el registro está marcado como no comisionable, si es una parcial que todavía no comisiona, o si los componentes cambiaron desde que se validó
- **Se empezó a guardar si una comisión fue ingresada a mano.** Antes esa información se perdía al validar, y desde afuera un monto escrito a mano era indistinguible de un precio que cambió después: la pantalla no tenía cómo saberlo y por eso no podía explicar nada
- Se eliminó una línea de la validación que intentaba marcar el registro como comisionable con el nombre del campo mal escrito y por lo tanto no hacía nada; el valor ya venía correcto del formulario
- Deployment: **requiere migración** (`support.0042`, agrega un campo con valor por defecto; no reescribe datos existentes) y **recompilar traducciones** (`compilemessages -l es`). Las ventas validadas antes de este cambio no quedan marcadas como sobreescritas aunque lo hayan sido: de esas no se guardó el dato
- **Author:** Tanya Tree + Claude Opus 5

## 2026-09-08 — desync/validacion-y-activacion Validar la venta es lo que le da acceso web a la persona

- **Validar una venta pasa a ser la puerta del acceso a la web.** Hasta ahora un alta hecha por el call center no se veía en el sitio hasta el batch de la madrugada; ahora, en el momento en que un manager valida, la persona puede leer. Se eligió la validación y no el alta a propósito: un alta recién hecha todavía puede ser un duplicado, y dar el acceso antes de que alguien la mire se lo termina dando a la cuenta web equivocada. Cada instalación decide qué propagar, con el setting `SUBSCRIPTION_VALIDATED_HOOK`; **si no está configurado no pasa nada**, y si falla la propagación la validación queda guardada igual
- **Se ordenó quién tiene que validarse y quién no.** Las altas que entran por la web no tienen vendedor, ni comisión, ni nada que un manager pueda mirar: nacen validadas y no ensucian más la cola de registros de ventas. Que una suscripción nazca validada ya no impide comisionarle a alguien —el caso real es el vendedor que refiere a una persona que después compra sola—, y hacerlo no pisa la marca de que la validó el sistema
- **Una suscripción gratuita (obsequio o staff) no reporta forma de pago ni paga comisión.** Antes el panel le mostraba la forma de pago de la suscripción y le calculaba comisión sobre una venta que no movió plata. Ahora lee N/A y 0, y en la pantalla de validación los campos de comisión quedan **bloqueados**, no sólo escondidos: un pedido armado a mano tampoco consigue comisión. La validación sigue haciendo falta, porque es lo que deja constancia de la venta y lo que activa a la persona en la web
- **El estado de validación se ve desde la ficha del contacto en todos los tipos de suscripción.** Los obsequios y las promos no mostraban nada, así que entraban en la cola pero no había cómo validarlos desde ahí. Y el caso "ya está todo en orden" —validada y con registro— se veía igual que "no se cargó nada": ahora muestra una chapita con quién validó y cuándo, o "por el sistema" cuando fue automático
- **Registros de ventas** sale del menú de gestión de campañas y pasa al menú principal, para managers, con la cantidad pendiente de validar al lado
- Deployment: **no se requieren migraciones**. Para encender la activación web hay que configurar `SUBSCRIPTION_VALIDATED_HOOK`, y conviene hacerlo **después** de cortar la cola vieja de validaciones
- **Author:** Tanya Tree + Claude Opus 5

## 2026-09-08 — t1176 Sacar a un contacto de una campaña ya no deja agendas colgando

- Cuando se sacaba a un contacto de una campaña (el borrado masivo por CSV), se borraba su estado de campaña pero **no sus agendas**: la llamada pendiente seguía apareciendo en la cola del vendedor para una campaña de la que el contacto ya no formaba parte. Peor: al resolverla, la consola marcaba la actividad como hecha **antes** de verificar el estado de campaña, así que el vendedor veía el error "el contacto ya no está en esta campaña" y la agenda quedaba cerrada igual, sin haber quedado registrada en ningún lado. Ahora el borrado masivo limpia también esas agendas, y la consola verifica primero y no toca nada si el contacto ya salió
- La cola de agendas del vendedor deja fuera las actividades de contactos que ya no están en la campaña, así que las que quedaron de antes no se ofrecen más para trabajar
- Se corrigió el error 500 al abrir una venta desde un link viejo de la consola (una pestaña abierta, el botón "atrás"): el link lleva el número del estado de campaña y, si ese estado ya fue borrado, la pantalla reventaba. Ahora avisa y vuelve a la lista de campañas. El mismo aviso existía para las agendas pero nunca se llegaba a mostrar, porque la respuesta se descartaba
- Deployment: **no se requieren migraciones**
- **Author:** Tanya Tree + Claude Opus 5

## 2026-09-04 — t1175 Cierre forzado de agendas perdidas

- Las agendas viejas que nadie volvió a trabajar dejaban al contacto colgado para siempre: seguía en la cola del vendedor y, sobre todo, **quedaba bloqueado para todas las campañas activas**, porque tener una actividad pendiente lo saca de la cola de "no contactados" de cualquier campaña. Un comando nuevo las cierra en tanda, y el estado de campaña queda marcado con una resolución nueva, **"Finalizado por agenda perdida"**, para que se sepa que el cierre fue automático y no de un vendedor
- El contacto no cambia de balde: a quien se le había hablado queda como **finalizado con contacto**, y sólo quien nunca atendió queda como finalizado sin contacto. Esto importa porque mandarlos a todos al mismo lado habría metido en el listado de "inubicables" a gente con la que sí se habló, y hundido los porcentajes históricos de todas esas campañas. Las ventas ya registradas nunca se pisan
- El comando pide la fecha de corte sin default —nadie cierra agendas por accidente—, tiene modo de prueba que no escribe nada y puede volcar a un CSV las filas que va a tocar, para revisarlas antes de ejecutar. El CSV y el modo de prueba son independientes: pedir el CSV **no** frena la corrida, así que cuando se corre en serio el comando avisa antes de escribir cuántas agendas va a cerrar. La fecha pactada de cada agenda se conserva, igual que la fecha de última acción del contacto
- Se reemplazó el comando viejo `close_old_pending_activities_and_campaign_status`, que hacía lo mismo de forma destructiva: cerraba **todo** como "sin contacto" sin mirar lo que ya estaba resuelto y, cuando se corrió en producción el 2025-07-01, **pisó 181 ventas**. Ahora aborta con un mensaje que apunta al nuevo. Reparar esas 181 ventas queda para otro ticket
- **El número ahora se ve.** El panel de estadísticas de campaña suma una fila "Finalizado por agenda perdida", y tanto ese panel como la exportación de todas las campañas se pueden filtrar por resolución (antes sólo por vendedor y estado); en el admin la resolución pasa a ser columna y filtro. El desglose de resoluciones del panel dejó de estar hardcodeado en la vista y en el template: ahora se declara en un solo lugar, así que agregar una resolución nueva es una línea y aparece sola. De paso, las siete consultas que contaban resolución por resolución son ahora una sola
- Deployment: **se requieren migraciones** (`core.0122` y `support.0041`, sólo choices), hay que correr `populate_seller_console_actions` después de migrar (si no, el comando aborta) y `compilemessages` para que la etiqueta se vea en español
- **Author:** Tanya Tree + Claude Opus 5

## 2026-08-27 — t1157-cola-takeover Cola de takeovers de email para el call center

- Cuando alguien quiere usar un email que en la web pertenece a otra cuenta suya sin vincular, el call center se trababa y **no se podía guardar nada** de la ficha: ni el teléfono, ni la dirección, ni lo que el operador acabara de corregir. Ahora el email es lo único que no se aplica —el resto del contacto se guarda— y queda anotado un pedido para resolverlo aparte. Sin el pedido, el conflicto no dejaba ningún rastro: nadie sabía que había existido
- El pedido lo resuelve alguien con el permiso `core.can_takeover_email` desde una pantalla nueva, que muestra las dos cuentas web y qué pasaría al aprobar antes de decidir. **El operador que archiva el pedido no puede aprobarlo, y es a propósito:** aprobar puede borrar una cuenta web. Escribir la URL de la pantalla a mano da 403
- Encolar es **opt-in por vista**: cada pantalla que quiere archivar pedidos lo declara. Todo lo demás —tareas nocturnas, comandos, importaciones— se comporta exactamente como antes, así que una carga masiva no llena la cola
- Al aprobar, las newsletters de las dos cuentas se unen en la que queda —nunca se pierden— y recién después se borra la vieja. Rechazar no toca nada. Un takeover hecho a mano deja el mismo rastro auditable que uno venido de la cola
- Se corrigieron cinco cadenas de traducción al español que habían quedado marcadas `fuzzy` con la traducción de otra cadena parecida, y por eso salían sin traducir
- Deployment: **se requiere migración** (`core.0121`), y hay que correr `compilemessages` o la pantalla se ve en inglés. El aviso a los revisores se configura con `EMAIL_TAKEOVER_NOTIFY_RECIPIENTS` y `EMAIL_TAKEOVER_NOTIFY_BASE_URL`; sin destinatarios cae en `mail_managers`
- **Author:** Tanya Tree + Claude Opus 5

## 2026-08-24 — fix/upload_do_not_call_numbers Reemplazo atómico de la lista de "no llame"

- La subida de la lista de "no llame" borraba los números en una transacción e insertaba los nuevos en otra. Si dos subidas se pisaban (un doble clic en el botón, un reenvío del formulario) la segunda podía chocar con lo que la primera estaba insertando y fallar con un error de clave duplicada; y si el insert fallaba por cualquier motivo, la lista quedaba **vacía**, con lo que el call center pasaba a poder llamar a todo el mundo. Ahora el borrado y la inserción ocurren en una sola transacción: o entra la lista nueva completa, o queda la anterior intacta
- Un archivo con números repetidos, filas vacías o valores demasiado largos abortaba la carga entera. Ahora esas filas se descartan y la pantalla informa cuántos números se cargaron y cuántas filas se ignoraron. Un archivo del que no sale ningún número válido no borra nada
- Mejoró el tiempo de carga (de 7,0 s a 4,7 s con un archivo de 512.734 números) y el consumo de memoria, y dos subidas simultáneas ahora se serializan en vez de pisarse
- La herramienta pasa a estar restringida a superusuarios y al grupo Admins, porque destruye la lista completa; los accesos del menú de Gestión de Campañas y del sidebar se ocultan al resto. La pantalla se reescribió: tenía textos de "información complementaria de direcciones" por un copy-paste y no explicaba que reemplaza la lista entera. Además ahora permite elegir cuántas filas de encabezado saltear y acepta archivos en latin-1
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 5

## 2026-07-03 — t1160 Mejoras al flujo de direcciones y georreferenciación

- `address_1` y `address_2` pasan a ser obligatorios en el formulario de direcciones (agregar y editar), porque los operarios se estaban olvidando de cargarlos
- Editar una dirección pasa a ser un flujo de un solo paso: buscador de sugerencias + checkbox de "cargar manualmente", igual que agregar dirección, sin depender de la pantalla de normalizar dirección para el caso común (esa pantalla se sigue usando para el georef masivo y como acceso directo desde la ficha del contacto)
- Se corrigieron varios bugs donde una dirección quedaba marcada como verificada con coordenadas que ya no correspondían al texto cargado (al editar el texto sin rehacer la búsqueda, o al tildar "no encuentro la dirección"), y un error no manejado en normalizar dirección que expulsaba al usuario con un mensaje confuso cuando la sugerencia elegida no tenía departamento
- En la ficha de contacto (pestaña resumen), una dirección con "necesita georreferenciación" ya no oculta el botón para normalizarla
- El servicio de georreferenciación (Uruguay) ahora tiene timeout y manejo de errores de red para no colgarse cuando el servicio no responde, con un interruptor dinámico vía el admin (`Variable` "georef_services_enabled") que se puede apagar a mano o que se apaga solo tras 3 fallos consecutivos
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Sonnet 5

## 2026-06-29 — desmapeo-newsletters (t1158) El CMS pasa a ser la fuente de verdad de las newsletters

- El CRM dejó de mantener su espejo de newsletters como verdad: ahora las lee y edita a demanda contra el CMS. En la ficha de contacto, en el formulario de edición y en la consola de vendedores las newsletters se cargan por AJAX desde el CMS, y los cambios se guardan uno por uno (alta/baja puntual) directo en el CMS, sin pisar el resto
- Se apagó el envío destructivo de newsletters del CRM al CMS (el que en cada guardado de contacto reemplazaba la lista completa). Queda detrás de una opción de configuración para poder prenderlo/apagarlo
- Se eliminó el diálogo de "newsletters por defecto" al crear suscripciones: ahora las aplica el CMS al crear la cuenta. Se retiraron además los mapeos de newsletters que ya no se usan
- El filtro de contactos por newsletter queda temporalmente sin datos nuevos (sigue leyendo el espejo viejo) hasta un proceso futuro de repoblado; el espejo no se borró
- Deployment: no se requieren migraciones. Hay que desplegar en la misma ventana los cambios del CMS y poner `WEB_UPDATE_USER_NEWSLETTERS_ENABLED = False` en producción (ver el pre-deploy checklist del frente)
- **Author:** Tanya Tree + Claude Opus 4.8

## 2026-06-19 — feature/export-all-campaigns-status Exportación CSV de estado de contactos en todas las campañas

- Se agregó una nueva herramienta en el menú de Gestión de Campañas para descargar por CSV el estado de los contactos (ContactCampaignStatus) de todas las campañas a la vez, con los mismos filtros que la vista de estadísticas por campaña. Cada fila es un estado de contacto, así que un mismo contacto puede aparecer varias veces si pertenece a más de una campaña
- Por defecto la vista no devuelve nada: hay que elegir una "fecha de asignado (desde)" para que filtre y exporte, evitando descargar todo el histórico. El resto de los filtros (campaña, vendedor, estado) son opcionales y si no se elige campaña se incluyen todas
- Se corrigió el cálculo de "Veces contactado", que venía mostrando 0 casi siempre porque leía un campo del modelo que nunca se persiste. Ahora se calcula contando las llamadas completadas registradas para ese contacto en esa campaña, tanto en la vista nueva como en la vista de estadísticas por campaña existente
- Deployment: no se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 4.8

## 2026-06-16 — t1156 Infraestructura de reporte de errores: logging y soporte de Sentry

- Se agregó configuración de logging que mantiene el comportamiento por defecto de Django: los errores no atrapados se mandan por email a los `ADMINS` y todo se escribe en la salida estándar para que el log de uWSGI lo capture. No se crean archivos de log en disco
- Se incorporó `sentry-sdk` como dependencia y se documentó en el `local_settings_sample.py` cómo inicializar Sentry (solo en producción) para que los errores del CRM lleguen al panel de Sentry
- Se documentaron las nuevas variables de configuración: `ADMINS`/`MANAGERS`, las de Sentry y la lista de destinatarios de errores de alta de suscripción por MercadoPago (la lógica que las usa vive en utopia-crm-ladiaria)
- Deployment: requiere instalar la nueva dependencia (`pip install -r requirements.txt`); no se requieren migraciones. Sentry y los destinatarios se configuran en `local_settings.py` de cada ambiente
- **Author:** Tanya Tree + Claude Opus 4.8

## 2026-06-15 — t1154 Reasignación masiva de estado de incidencias

- Desde el listado de incidencias ahora se puede cambiar el estado de varias incidencias a la vez: se seleccionan con casillas por fila y una casilla que marca todas las visibles de la página
- Cuando la página está toda seleccionada, aparece la opción de extender la selección a todas las incidencias del filtro (estilo Gmail); esa opción solo se ofrece y solo se acepta cuando el filtro tiene un estado y una subcategoría elegidos, para evitar reasignar absolutamente todas las incidencias por accidente
- Antes de aplicar, una pantalla de confirmación muestra cuántas incidencias se van a tocar, el desglose por estado actual y el rango de fechas (la más vieja y la más nueva)
- La herramienta es solo para superusuarios y el grupo Admins; cada cambio queda registrado en el log de administración (estado anterior → nuevo)
- No se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 4.8

## 2026-06-09 — t1151 La consola de vendedores siempre registra una actividad y agenda con la acción correcta

- Al resolver un contacto nuevo desde la consola, ahora siempre se crea un registro de actividad — incluso para acciones como "No interesado", "No llamar" o "Logística", y aunque el campo de notas quede vacío. Antes estas acciones cerraban el estado de campaña sin dejar ningún registro de actividad
- El único caso que no deja actividad es el botón "Omitir y pasar al siguiente contacto", que simplemente saltea el contacto sin registrar resolución
- Al agendar, la actividad pendiente futura (la llamada agendada) ahora queda con la acción de consola "Agendar"; antes nacía sin acción. Cuando el vendedor atiende esa llamada, la acción se sobreescribe con la resolución real elegida
- No se requieren migraciones
- **Author:** Tanya Tree + Claude Opus 4.8

## 2026-05-11 — t1144 Ranking de productos y métricas de conversión en estadísticas de campaña

- La vista de estadísticas de campaña ahora muestra los productos vendidos ordenados de mayor a menor, filtrando los que no tienen ventas; la antigua tabla plana sin orden fue reemplazada
- La tarjeta "Producto más vendido" fue expandida a un ranking con podio visual (trofeo dorado, medalla plateada, medalla bronce para los primeros tres) y lista simple para el resto
- Se agregaron dos nuevas tarjetas en la columna lateral: total de productos vendidos y promedio de productos por suscriptor con éxito (resolución S2)
- La tarjeta "Conversión de la base" ahora muestra un gráfico de dona (doughnut) junto al texto usando Chart.js, ya incluido en AdminLTE
- Se corrigió un N+1: el conteo de ventas por producto pasó de N queries individuales a una sola query con GROUP BY
- No se requieren migraciones
- **Author:** Tanya Tree + Claude Sonnet 4.6

## 2026-05-08 — t1143 Fix seller takeover in ValidateSalesRecord and SalesRecordCreate

- Validating a sale with "can be commissioned" no longer overwrites the seller of every type-S product on the subscription — the update now applies only to products explicitly listed in that specific SalesRecord
- This prevented a silent data-integrity bug: after a product change or additional-product flow, validating the partial SalesRecord could reassign another seller's products to the validating seller
- The fix applies to both `ValidateSubscriptionSalesRecord` and `SalesRecordCreateView`; both shared the same overly broad bulk-update
- Two regression tests added to `tests/test_product_change_seller.py` to lock this behaviour
- No migrations required
- **Author:** Tanya Tree + Claude Sonnet 4.6

## 2026-04-29 — t1132 Seller attendance tracking for call center staff

- New `Shift`, `AbsenceReason`, `AttendanceRecord`, and `SellerAttendance` models allow daily attendance and absence tracking for call center sellers
- Two new boolean fields on `Seller`: `call_center` marks who is subject to attendance tracking; `shift` (FK) links to a configurable `Shift` with start and end times editable from the admin
- A new "Seller Attendance" view under Campaign Management lets managers consult daily attendance and admins/superusers record it; statuses are Present or Absent, with a required justified/unjustified reason for absences
- `BreadcrumbsMixin` in `core/mixins.py` now has full docstring explaining usage and the `@cached_property` / plain-method / `get_context_data` interaction
- Migrations required; load `support/fixtures/shifts.json` after migrating to seed the two default shifts (Matutino 09:00–17:00, Vespertino 17:00–21:00)
- **Author:** Tanya Tree + Claude Sonnet 4.6

## v0.5.0 (2026-04-29)

## 2026-04-24 — t1126 SalesRecord creation for product change, additional product, and retention flows

- Product change, additional product, and retention discount views now always create a `SalesRecord` (type PARTIAL) so sales appear in the manager sales filter — they were previously invisible there
- In the ladiaria `edit_subscription` view, multiple products added in one session now produce a single PARTIAL `SalesRecord` instead of one per product
- The validate-sale form (`can_be_commissioned` checkbox) now defaults to checked for all sale types; an explanatory note was added so managers understand the commission implications
- Fixed an `AttributeError` bug: `SalesRecord.TYPES.PARTIAL` corrected to `SalesRecord.SALE_TYPE.PARTIAL` in `book_additional_product`
- No migrations required
- **Author:** Tanya Tree + Claude Sonnet 4.6

## 2026-04-08 — t0243 Canceled invoices report view in invoicing app

- A new `CanceledInvoicesReportView` is available in the base CRM, replacing the function view that previously existed only in the ladiaria customisation layer
- Access is restricted to the Admins group, the Finances group, and superusers
- A date-range form renders a CSV download of canceled invoices with prefetched line items and credit notes to avoid slow queries on large datasets
- All column headers are marked for translation
- No migrations required
- **Author:** Tanya Tree + Claude Sonnet 4.6

## 2026-04-07 — t1093 added_products field on Subscription

- Added `added_products` M2M field to `Subscription` (mirrors `unsubscription_products` on the departing subscription)
- Extended `add_product()` with an optional `track_as_added=False` parameter; when `True`, the product is also recorded in `added_products`
- `book_additional_product()` and `product_change()` in `support/views/subscriptions.py` now pass `track_as_added=True` for genuinely new products (copied products are unaffected)
- **Migration:** `0118_subscription_added_products`
- **Author:** Tanya Tree + Claude Sonnet 4.6

## 2026-04-06 — t1091 Campaign status edit for managers and admins

- Managers, Admins, and superusers can now edit the campaign status (status, resolution, and resolution reason) of a contact directly from the contact detail page
- A dedicated edit view shows the campaign info read-only alongside a small form restricted to the editable fields
- Non-authorised staff see the campaigns tab as before — no change to their experience
- No migrations required
- **Author:** Tanya Tree + Claude Sonnet 4.6

## 2026-04-06 — t1088 Campaign statistics: count sold products only

- Campaign statistics detail view now counts only products registered as sold via SalesRecord, not all products currently on the subscription linked to the campaign
- CSV export of campaign statistics fixed with the same approach, accumulating products across multiple sale records per contact when present
- No migrations required
- **Author:** Tanya Tree + Claude Sonnet 4.6

## 2026-04-01 - t1082 Bugfix

- Reactivate subscription was not marking it as active
- No migration required

## 2026-03-31 — t1081 Invoice detail view UX improvements

- Improved layout and readability of the invoice detail view
- No migrations required

## 2026-03-26 — t1071 Campaign statistics rate redefinitions

- Redefined campaign statistics rates and centralised contacted statuses logic
- No migrations required

## 2026-03-25 — t1069 Open issues panel in seller console + safe message fixes

- Added open issues summary panel to the seller console
- Fixed safe message rendering issues
- No migrations required

## 2026-03-24 — t1065 Email bounce warnings

- Added email bounce warnings to contact views and forms
- No migrations required

## 2026-03-23 — t1063 Do-not-call warnings

- Added do-not-call warnings to phone fields across views
- No migrations required

## 2026-03-23 — t1062 Subscription reactivation improvements

- Fixed billing date shift on reactivation; added payment method editing
- No migrations required

## 2026-03-20 — t1060 Contact detail overview UX and performance

- Redesigned overview tab with compact layout and expand/collapse functionality
- Optimized contact detail view queries
- No migrations required

## 2026-03-10 — t1052 Campaign statistics CSV export

- Added CSV export to the campaign statistics detail view with optimized queries
- No migrations required

## 2026-03-06 — Issue confirmation messages

- Added confirmation dialogs to issue state-change actions
- No migrations required

## 2026-03-05 — t1047 Issue detail view UX refinements

- Follow-up UX improvements to the issue detail view redesign
- No migrations required

## 2026-03-04 — t1044 Issue detail view redesign + date_modified field

- Redesigned issue detail view with compact layout
- Added `date_modified` field to the Issue model
- Migrations required

## 2026-03-02 — Seller console scheduled activity fixes

- Fixed scheduled activity display and date filtering in the seller activities page
- No migrations required

## 2026-02-27 — Seller console "Not found" button

- Added "Not found" action to the seller console with visual indicators
- No migrations required

## 2026-02-23 — t1034 Community manager dashboard and assignment

- Added community manager dashboard with issue assignment and team overview
- Improved issue assignment with status handling and optimized saves
- No migrations required

## 2026-02-10 — t1030 Community management console

- Added community management console with permission-based access and temporal issue grouping
- Migrations required

## 2026-02-06 — t1026 Invoice filter view modernization

- Modernized invoice filter view with additional contact search fields and improved UI
- No migrations required

## 2026-01-28 — t1017 Issue resolution field integration

- Added IssueResolution model with dynamic subcategory-based filtering and admin interface
- Migrations required

## 2026-01-26 — Subscription route change with special route automation

- Added individual subscription route change system with automatic issue creation for special routes
- Migrations required

## 2026-01-21 — Issue next action date automation and filtering

- Added automatic next_action_date setting on status change
- Added advanced filtering and sortable columns to issue management
- No migrations required

## 2026-01-19 — Address merge functionality

- Added side-by-side address merge with field selection
- No migrations required

## 2025-12-29 — Campaign editing in sales validation

- Allowed campaign editing within the sales validation workflow
- No migrations required

## 2025-12-18 — t990 Subscription reactivation feature

- Added subscription reactivation workflow from the contact detail view
- No migrations required

## 2025-12-17 — t989 Fix contact update field clearing

- Fixed a bug where updating a contact incorrectly cleared unrelated fields
- No migrations required

## 2025-12-16 — t988 Corporate/affiliate subscriptions

- Added support for corporate and affiliate subscription types
- Migrations required

## 2025-12-16 — Sales record filter enhancements

- Improved filtering options in the sales record view
- No migrations required

## 2025-12-11 — Campaign resolution tracking

- Added resolution tracking to campaign outcomes
- No migrations required

## 2025-12-08 — Campaign statistics filterview enhancement

- Improved filtering and display in the campaign statistics view
- No migrations required

## 2025-12-04 — Retention discount product addition

- Extended retention discounts to support adding products
- No migrations required

## 2025-12-01 — Retention discount management

- Added retention discount management to the subscription workflow
- Migrations required

## 2025-11-28 — Invoice expiration date logic correction

- Fixed incorrect expiration date calculation for invoices
- No migrations required

## 2025-11-27 — Never-paid issues dedicated page

- Added a dedicated page for contacts with unpaid issues
- No migrations required

## 2025-11-26 — Sales record breadcrumbs and template blocks

- Improved breadcrumb navigation and template block structure in sales record views
- No migrations required

## 2025-11-14 — Bulk delete campaign status

- Added bulk delete for campaign status records
- No migrations required

## 2025-11-13 — Phone matching plus symbol flexibility

- Phone number matching now handles leading `+` symbols correctly
- No migrations required

## 2025-11-12 — Free subscription management

- Added management interface for free subscriptions
- No migrations required

## 2025-11-10 — Contact list CSV export, UI enhancements, issue forms modernization

- Added CSV export to the contact list with optimized queries
- Modernized issue forms UI
- Added email uniqueness validation in promo forms
- Contact list UI enhancements
- No migrations required

## 2025-11-06 — Phone number checking functionality

- Added phone number format checking across contact forms
- No migrations required

## 2025-11-05 — Fix seller preservation in subscription products

- Fixed a bug where seller assignment was lost when modifying subscription products
- No migrations required

## 2025-11-04 — Choices modernization + populate SubscriptionProduct original_datetime

- Modernized Django choices usage across models
- Added management command to backfill `original_datetime` on SubscriptionProduct records
- No migrations required

## 2025-10-31 — Contact detail UI improvements + import contacts enhancements

- Multiple UI improvements to the contact detail view
- Email protection added to import contacts flow
- Updated promo view and subscription UI
- No migrations required

## 2025-10-30 — Product model and subscription form fixes

- Fixed various issues in the product model and subscription form
- No migrations required

## 2025-10-29 — Subscription form UI improvements

- UI polish and usability improvements to the subscription form
- No migrations required

## 2025-10-28 — Import contacts enhancements

- Improved import contacts functionality and documentation
- No migrations required

## 2025-10-21 — Modernize views, optimize performance, seller console UI

- Modernized several views and improved query performance
- UI improvements to the seller console and templates
- No migrations required

## 2025-10-16 — Fix test failures (history and import)

- Fixed failing tests related to contact history and import functionality
- No migrations required

---

## version 0.4.7 (2023-12-31)

- Email validation using a better python module.
- Migration fixes.
- Import contacts fixes.
- Address management fixes.
- Many other minor fixes and improvements.

## version 0.4.6 (2023-10-17)

- First "tagged" release, this "first" version number was set to the same version number that Utopia-CMS will release today, we will use this convention to know better the compatibility of both systems (api calls, custom sync scripts, etc).
- The most important change in this commit is the settings improvements, removing unnecessary settings, adding others that are used in code without specifing a default value, and updating samples files accordingly.
