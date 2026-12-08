# Elegir una dirección sugerida ya no da error cuando el servicio de georreferenciación no responde

- **Fecha:** 2026-12-07
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-17 (Plane)
- **Tipo:** Corrección de error
- **Componente:** Support (pantallas de direcciones), util (georreferenciación)
- **Impacto:** Experiencia de usuario, Confiabilidad

## 🎯 Resumen

El 2026-12-07 a las 15:32, elegir una sugerencia en «Nueva dirección» dio un 500
(`TypeError: string indices must be integers, not 'str'` en `seleccionar_sugerencia`). El endpoint `candidates` de
`direcciones.ide.uy` dio timeout cuatro veces en tres minutos, mientras `find` respondía. `seleccionar_sugerencia`
consultaba los dos: sin sugerencias, `buscar_direccion` tenía un `KeyError` al armar su DataFrame y devolvía el string
`"Error al crear el dataframe de sugerencias"`, que quien la llamaba leía como el diccionario de la dirección. El arreglo
saca la consulta redundante a `candidates`, hace que `buscar_direccion` distinga «el servicio no respondió» de «no
existe esa calle», y hace que las tres pantallas de direcciones lo digan en vez de romperse.

## ✨ Cambios

### 1. `buscar_direccion` consulta sólo «find»

**Archivo:** `util/location_utils.py`

Antes recibía la respuesta del autocompletado, consultaba `find`, cruzaba los dos DataFrames y filtraba el cruce. Todo
lo que usaba del cruce (calle, localidad, departamento, sus ids, coordenadas) ya está en la respuesta de `find`, y la
pantalla manda por POST el id de calle, el id de localidad y el número de puerta de la sugerencia elegida. Por eso la
firma nueva es `buscar_direccion(sug_num_calle, sug_num_localidad, sug_num_portal, obs)`, sin pandas:

- `None`: `find` no respondió (timeout, error de red, respuesta distinta de 200). `_georef_get` ya lo registra en el log
  y cuenta el fallo.
- `{}`: `find` respondió, pero no hay nada con esa calle y esa localidad.
- Si no, el diccionario de la dirección. Entre las filas con la calle y la localidad elegidas, la que tiene el número de
  puerta elegido trae sus coordenadas; si no hay ninguna (el servicio responde la puerta más cercana, marcada
  «Aproximado»), la dirección mantiene el número elegido y queda con `latitud`/`longitud` en `None`.

Ya nunca devuelve un string. `_coordenada_valida` toma `None`, `0.0` y `NaN` como «sin coordenada».

### 2. `seleccionar_sugerencia` avisa cuando el servicio no responde

**Archivo:** `util/location_utils.py`

Su diccionario suma la clave `servicio_caido`: `True` cuando `buscar_direccion` devolvió `None`. Las coordenadas vuelven
como floats redondeados a 6 decimales, o `None`; antes pasaban por un f-string y `float()`, así que una coordenada que
faltaba se volvía `nan` y llegaba a los campos ocultos del formulario. Se saca la llamada rota `logger.info(lng, lat)`:
dejaba una traza «--- Logging error ---» en el log cada vez que se elegía una sugerencia con coordenadas, y parecía un
error de la vista.

### 3. Las pantallas

**Archivo:** `support/location.py`

- `agregar_direccion` y `editar_direccion`: con `servicio_caido`, un mensaje de error (`SERVICIO_CAIDO`, «El servicio de
  direcciones no respondió…») y vuelta a la pantalla, en vez de culpar al departamento de la sugerencia. El mensaje del
  departamento queda para una calle que el servicio no conoce.
- `normalizar_direccion`: con `servicio_caido`, el mismo mensaje, sin sumarle encima el aviso «esta sugerencia no tiene
  valores de georreferenciación».

## 📁 Archivos modificados

- **`util/location_utils.py`** — `buscar_direccion` reescrita sólo sobre `find`; `_coordenada_valida`;
  `seleccionar_sugerencia` con `servicio_caido`, sin `nan` y sin la llamada rota al log
- **`support/location.py`** — `SERVICIO_CAIDO` y su manejo en las tres pantallas
- **`tests/test_address_form.py`** — `TestChooseSuggestion`: servicio caído, puerta exacta con coordenadas, puerta
  cercana sin coordenadas, calle desconocida
- **`CHANGELOG.md`**

## 📚 Detalles técnicos

- Los tests nuevos fallan con el código viejo: tres con el mismo `TypeError` que en producción, y el cuarto porque el
  código viejo hacía dos consultas.
- Verificado contra el servicio real: para puertas que existen (Avenida Agraciada 3509, Doctor Luis Alberto Surraco
  2407), el código viejo y el nuevo devuelven la misma dirección, las mismas coordenadas y el mismo punto. Para una puerta
  que no existe (Surraco 2273, Agraciada 3500), el código viejo devolvía coordenadas `nan` y el nuevo, `None`.
- `buscar_alternativas_normalizadas` (la lista de sugerencias de «Normalizar») sigue usando `autocompletar_direccion` sin
  `informar_caida`: con el servicio caído muestra «no hay sugerencias». No se rompe; queda fuera de alcance.

## 🧪 Pruebas manuales

1. **Caso normal:** en un contacto, «Nueva dirección», buscar «Avenida Agraciada 3509» y elegir la sugerencia de
   Montevideo. **Verificar:** el formulario se completa con Montevideo y el mapa muestra el punto.
2. **Puerta que el servicio no tiene:** buscar «Doctor Luis Alberto Surraco 2273» y elegirla. **Verificar:** la
   dirección mantiene el 2273, sin mapa, y «guardar sin georreferenciar» la guarda.
3. **Servicio caído:** poner en `SERVICIO_BUSQUEDA_DIRECCION` una dirección que no responda (por ejemplo,
   `http://10.255.255.1/find`) y elegir una sugerencia. **Verificar:** después del timeout, el mensaje «El servicio de
   direcciones no respondió» y el formulario vacío, no un 500.

## 📝 Notas de despliegue

- No se requieren migraciones.
- No hay cambios de configuración.

## 🚀 Mejoras futuras

- Usar las coordenadas «Aproximado» de la puerta más cercana, marcadas como aproximadas, en vez de ninguna.
- Que la lista de sugerencias de «Normalizar» avise cuando el servicio no responde.

---

- **Fecha:** 2026-12-07
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-17-direccion-ide-caida
- **Tipo de cambio:** Corrección de error
- **Módulos afectados:** Support, util
