# Sólo administradores y managers pueden quitarle el email a un contacto, también en la pantalla de edición

- **Fecha:** 2026-12-04
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** CRM-5
- **Tipo:** Corrección de error
- **Componente:** Core Forms (formularios de contacto)
- **Impacto:** Pantalla de edición del contacto, admin de contactos

## 🎯 Resumen

Desde octubre de 2025, `ContactAdminForm` sólo permite quitarle el email a un contacto que ya tiene uno a los
superusuarios y a los grupos `Managers` y `Admins`. En diciembre de 2025 la pantalla de edición del contacto
(`ContactUpdateView`) pasó de ese formulario a `ContactUpdateForm`, que no tenía la regla, así que cualquier usuario
del staff podía quitar un email ahí.

Así esquivaban los vendedores el control de email repetido: a un contacto nuevo de una persona que ya tenía otro no se
le podía poner su email, entonces se lo quitaban al contacto viejo y se lo ponían al nuevo, en vez de pedir la fusión.
El resultado son dos contactos de la misma persona, y la cuenta web sigue atada al viejo, porque quitar un email no se
envía al sistema web. En la diaria eso hacía fallar la activación instantánea en la web al validar la venta, hasta que
el proceso nocturno corregía el vínculo al día siguiente.

Este cambio lleva la regla a un mixin que usan los dos formularios de contacto, y hace que los dos mensajes digan qué
hacer en su lugar: pedirle a un administrador que fusione los dos contactos.

## ✨ Cambios

### 1. `EmailRemovalMixin`

**Archivo:** `core/forms.py`

La lista de roles (`ROLES_ALLOWED_TO_REMOVE_EMAIL`) y el control pasan de `ContactAdminForm` a un nuevo
`EmailRemovalMixin`:

- `user_can_remove_email()`: superusuario, o miembro de alguno de los roles permitidos. Toma el usuario de
  `self.request`; sin request, nadie puede.
- `validate_email_removal(cleaned_data)`: agrega el error en `email` cuando el contacto ya está guardado, tenía email,
  el nuevo viene vacío y el usuario no puede quitarlo.

El control lee `self.instance.email` dentro de `clean()`, antes de que `_post_clean()` copie los datos del formulario
a la instancia, así que todavía es el valor guardado.

### 2. Los dos formularios de contacto lo usan

**Archivo:** `core/forms.py`

- `ContactAdminForm` (admin y alta de contacto): mismo comportamiento que antes, ahora a través del mixin.
- `ContactUpdateForm` (pantalla de edición, a través de `ContactAdminFormWithNewsletters`): incorpora la regla. La
  vista ya le pasaba `request` al formulario.

### 3. Mensajes que piden la fusión

**Archivos:** `core/forms.py`, `locale/es/LC_MESSAGES/django.po`

- Al quitar sin permiso: «Sólo los administradores y los managers pueden quitarle el email a un contacto que ya tiene
  uno. Si este contacto y otro son la misma persona, no le pases el email de uno al otro: pedile a un administrador que
  los fusione.» Hasta ahora este mensaje no tenía traducción al español.
- Email que ya tiene otro contacto (`ContactUpdateForm.clean_email`): el mensaje agrega «Si es la misma persona, no le
  quites el email a ese contacto: pedile a un administrador que fusione los dos», antes del enlace al otro contacto.

## 📁 Archivos modificados

- **`core/forms.py`** — `EmailRemovalMixin`, los dos formularios lo usan, el mensaje de email repetido
- **`locale/es/LC_MESSAGES/django.po`** — los dos mensajes
- **`CHANGELOG.md`** — la entrada

## 📁 Archivos creados

- **`tests/test_contact_email_removal.py`** — la pantalla de edición (un vendedor no puede quitar el email, un manager
  sí, un vendedor sigue editando el resto y guarda un contacto que nunca tuvo email, el mensaje de email repetido pide
  la fusión) y los roles del formulario del admin

## 🧪 Pruebas manuales

1. **Un vendedor no puede quitar el email:**
   - Entrar con un usuario que sólo esté en `Sellers`, abrir un contacto con email y editarlo.
   - Vaciar el email y guardar.
   - **Verificar:** el formulario muestra el error bajo el email, pidiendo la fusión, y el contacto conserva su email.
2. **Un manager sí puede:**
   - Los mismos pasos con un usuario de `Managers`.
   - **Verificar:** el contacto se guarda sin email.
3. **Un email que tiene otro contacto (caso borde):**
   - Como vendedor, ponerle a un contacto el email de otro.
   - **Verificar:** el error nombra al otro contacto, pide la fusión y enlaza a él.
4. **Un contacto sin email (caso borde):**
   - Como vendedor, editar el nombre de un contacto que nunca tuvo email y guardar.
   - **Verificar:** se guarda; la regla sólo aplica al quitar un email que ya existía.

## 📝 Notas de despliegue

- Sin migraciones.
- Compilar las traducciones (`compilemessages`).
- Quién puede quitar un email se sigue definiendo en `EmailRemovalMixin.ROLES_ALLOWED_TO_REMOVE_EMAIL`. En la diaria,
  fusionar contactos es un permiso de «Administradores GDC»; los supervisores que lo tienen también están en `Managers`.

## 🎓 Decisiones de diseño

- **Un mixin, no una copia.** La regla ya se perdió una vez por vivir en un solo formulario; que los dos usen el mismo
  código evita que vuelva a pasar.
- **El mensaje dice qué hacer.** Bloquear solamente empujaría a los vendedores al siguiente atajo. La salida es la
  fusión, que sólo algunos usuarios pueden hacer, así que el mensaje dice que la pidan.

---

- **Fecha:** 2026-12-04
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Rama:** crm-5-vaciar-email-solo-managers
- **Tipo:** Corrección de error
- **Módulos afectados:** core, locale
