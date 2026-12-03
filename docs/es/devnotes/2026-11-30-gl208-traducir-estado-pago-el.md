# Traducir el estado «Paid on» de las facturas

- **Fecha:** 2026-11-30
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Ticket:** it/utopia-crm-ladiaria#208
- **Tipo:** Corrección de error
- **Componente:** Facturación
- **Impacto:** Texto del estado de la factura

## 🎯 Resumen

`Invoice.get_status()` armaba el texto de «paga» como `_("Paid on {}".format(self.payment_date))`. La fecha se
metía en el texto **antes** de buscar la traducción, así que la búsqueda era por `Paid on 2026-11-28`, no encontraba
ningún `msgid` y devolvía el texto en inglés. La entrada `Paid on {}` del `.po` nunca se usaba.

Apareció en un reporte del área de datos: las facturas cobradas por MercadoPago (o por cualquier débito automático)
siempre tienen `payment_date`, así que decían «Paid on AAAA-MM-DD», mientras que las pagas sin fecha decían «Pago».
Parecían dos estados distintos, y eso hizo que un error aparte en un reporte CSV de ladiaria (que contaba sólo `paid`,
no `debited`) pareciera un problema del estado.

## ✨ Cambios

### 1. Traducir primero y formatear después

**Archivo:** `invoicing/models.py`

```python
return _("Paid on {}").format(self.payment_date)
```

### 2. Redacción en español

**Archivo:** `locale/es/LC_MESSAGES/django.po`

`Paid on {}` se traduce «Pago el {}» en vez de «Pago en {}»: con una fecha, «el» es la preposición natural en
español.

## 📁 Archivos modificados

- **`invoicing/models.py`**: `Invoice.get_status()`
- **`locale/es/LC_MESSAGES/django.po`**: la traducción de `Paid on {}`
- **`CHANGELOG.md`**: entrada de este cambio

## 🧪 Pruebas manuales

1. **Caso feliz:**
   - Compilar las traducciones (`python manage.py compilemessages -l es`) y abrir un contacto con una factura
     cobrada por MercadoPago
   - **Verificar:** su estado dice «Pago el AAAA-MM-DD»
2. **Caso borde:**
   - Abrir una factura paga sin fecha de pago
   - **Verificar:** su estado sigue diciendo «Pago»
3. **El estado no cambia:**
   - Facturas anuladas, incobrables, vencidas y pendientes
   - **Verificar:** se ven como antes

## 📝 Notas de despliegue

- Sin migraciones
- Compilar las traducciones al deployar, como con cualquier cambio en el `.po`

## 🎓 Decisiones de diseño

- **Sólo este texto:** el base tiene otras llamadas `_("...".format(...))` con el mismo problema (por ejemplo
  `"{} months"` en `core/models.py`, mensajes en `support/views/seller_console.py`). Quedan para un cambio aparte, así
  éste sigue siendo chico.

---

- **Fecha:** 2026-11-30
- **Autor:** Tanya Tree + Claude Opus 5.5
- **Rama:** gl208-paid-on-traduccion
- **Tipo:** Corrección de error
- **Módulos afectados:** invoicing, locale
