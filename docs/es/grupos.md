# Grupos y permisos

Los grupos por defecto y sus permisos se declaran en el código y los aplica `manage.py sync_groups`. Versión en inglés:
[groups.md](../en/groups.md).

## Dónde se declaran

Cualquier app instalada puede tener un módulo `group_permissions.py`:

```python
GROUP_PERMISSIONS = {
    "Managers": ["core.can_merge_contacts", "support.can_offboard_seller"],
    "Sellers": [],
}
```

Los del base están en `core/group_permissions.py`. El comando encuentra el módulo de cada app de `INSTALLED_APPS` y los
suma, así que un paquete de personalización declara sólo lo que agrega, sin ningún setting.

## El comando

```bash
python manage.py sync_groups --dry-run   # muestra qué haría
python manage.py sync_groups
```

- Crea los grupos que no existen y le da a cada uno los permisos declarados que le faltan.
- **Nunca saca** un permiso dado a mano en el admin, salvo con `--strict`. Antes, probar `--strict --dry-run`, que lista
  lo que sacaría. Los grupos que nadie declara no se tocan.
- Si un permiso declarado no existe (un error de tipeo, un modelo borrado, falta correr `migrate`), avisa y lo saltea.
- Se corre a mano, después de `migrate`: Django crea los permisos al final de `migrate`, así que una migración de datos
  en la misma corrida no los encuentra. No está atado a `post_migrate`, para que las bases de test arranquen sin grupos.

## Cambiar quién tiene un permiso

- **Para dárselo a un grupo:** agregarlo a la lista, deployar, `migrate`, `sync_groups`. Sin migración de datos.
- **Para sacarlo:** borrarlo de la lista **y** del grupo en el admin. Si se saca sólo en el admin, la próxima corrida lo
  vuelve a dar.
