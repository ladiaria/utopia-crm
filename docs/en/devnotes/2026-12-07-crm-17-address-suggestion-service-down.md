# Choosing an address suggestion no longer crashes when the georeferencing service does not answer

- **Date:** 2026-12-07
- **Author:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-17 (Plane)
- **Type:** Bug Fix
- **Component:** Support (address screens), util (georeferencing)
- **Impact:** User Experience, Reliability

## 🎯 Summary

On 2026-12-07 at 15:32, choosing a suggestion on "Nueva dirección" answered a 500
(`TypeError: string indices must be integers, not 'str'` in `seleccionar_sugerencia`). The `candidates` endpoint of
`direcciones.ide.uy` timed out four times in three minutes, while `find` answered. `seleccionar_sugerencia` asked both:
with no suggestions, `buscar_direccion` hit a `KeyError` building its DataFrame and returned the string
`"Error al crear el dataframe de sugerencias"`, which the caller read as the address dict. The fix drops the redundant
`candidates` request, makes `buscar_direccion` tell "the service did not answer" from "no such street", and has the
three address screens say so instead of crashing.

## ✨ Changes

### 1. `buscar_direccion` asks only "find"

**File:** `util/location_utils.py`

It used to receive the autocomplete answer, ask `find`, merge both DataFrames and filter the merge. Everything it used
from the merge (street, locality, department, their ids, coordinates) is already in the `find` answer, and the screen
POSTs the street id, locality id and door number of the chosen suggestion. So the new signature is
`buscar_direccion(sug_num_calle, sug_num_localidad, sug_num_portal, obs)`, with no pandas:

- `None`: `find` did not answer (timeout, network error, non-200). `_georef_get` already logs it and counts the failure.
- `{}`: `find` answered, but nothing with that street and locality.
- Otherwise the address dict. Among the rows with the chosen street and locality, the one with the chosen door number
  brings its coordinates; if there is none (the service answers the nearest door, marked "Aproximado"), the address
  keeps the chosen number and has `latitud`/`longitud` `None`.

It never returns a string any more. `_coordenada_valida` treats `None`, `0.0` and `NaN` as no coordinate.

### 2. `seleccionar_sugerencia` says when the service is down

**File:** `util/location_utils.py`

Its dict gets a `servicio_caido` key: `True` when `buscar_direccion` returned `None`. Coordinates come back as floats
rounded to 6 decimals, or `None`; they used to go through an f-string and `float()`, so a missing coordinate became
`nan` and reached the form's hidden inputs. The broken `logger.info(lng, lat)` call is gone: it logged a
"--- Logging error ---" traceback every time a suggestion with coordinates was chosen, which looked like a view error.

### 3. The screens

**File:** `support/location.py`

- `agregar_direccion` and `editar_direccion`: with `servicio_caido`, an error message (`SERVICIO_CAIDO`, "El servicio
  de direcciones no respondió…") and back to the screen, instead of blaming the suggestion's department. The department
  message stays for a street the service does not know.
- `normalizar_direccion`: with `servicio_caido`, the same message, and the "this suggestion has no georeferencing"
  warning is not added on top.

## 📁 Files Modified

- **`util/location_utils.py`** — `buscar_direccion` rewritten over `find` only; `_coordenada_valida`;
  `seleccionar_sugerencia` with `servicio_caido`, no `nan`, no broken log call
- **`support/location.py`** — `SERVICIO_CAIDO` and its handling in the three screens
- **`tests/test_address_form.py`** — `TestChooseSuggestion`: service down, exact door with coordinates, nearby door
  without coordinates, unknown street
- **`CHANGELOG.md`**

## 📚 Technical Details

- The new tests fail on the old code: three of them with the same `TypeError` as production, and the fourth because the
  old code made two requests.
- Checked against the real service: for doors that exist (Avenida Agraciada 3509, Doctor Luis Alberto Surraco 2407),
  the old and the new code return the same address, coordinates and point. For a door that does not exist (Surraco
  2273, Agraciada 3500), the old code returned `nan` coordinates and the new one `None`.
- `buscar_alternativas_normalizadas` (the "Normalizar" suggestion list) still uses `autocompletar_direccion` without
  `informar_caida`: with the service down it shows "no suggestions found". Not a crash, out of scope.

## 🧪 Manual Testing

1. **Happy path:** on a contact, "Nueva dirección", search "Avenida Agraciada 3509" and choose the Montevideo
   suggestion. **Verify:** the form fills in with Montevideo and the map shows the point.
2. **Door the service does not have:** search "Doctor Luis Alberto Surraco 2273" and choose it. **Verify:** the address
   keeps 2273, no map, and "save without georeferencing" saves it.
3. **Service down:** set `SERVICIO_BUSQUEDA_DIRECCION` to an address that does not answer (e.g.
   `http://10.255.255.1/find`) and choose a suggestion. **Verify:** after the timeout, the message "El servicio de
   direcciones no respondió" and the empty form, not a 500.

## 📝 Deployment Notes

- No database migrations required.
- No configuration changes.

## 🚀 Future Improvements

- Use the "Aproximado" coordinates of the nearest door, marked as approximate, instead of none.
- Have the "Normalizar" suggestion list say when the service is down.

---

- **Date:** 2026-12-07
- **Author:** Tanya Tree + Claude Opus 5.5
- **Branch:** crm-17-direccion-ide-caida
- **Type:** Bug Fix
- **Modules affected:** Support, util
