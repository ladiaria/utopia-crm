# Reglas de precio

Las reglas de precio (`core.models.PriceRule`) convierten los productos que **lleva** una suscripción en los productos
que **se cobran y se facturan**. Hacen dos tipos de cosas:

- **Juntar productos en otro con su propio precio.** Una suscripción lleva un producto por cada día de semana; cuando
  tiene exactamente 2, 3 o 5, una regla los reemplaza por un producto «2 días», «3 días» o «5 días», que es el que se
  cobra. Ninguna suscripción lleva el producto que los junta.
- **Agregar un producto, casi siempre un descuento.** Una regla cuenta cuántos productos tiene la suscripción y le
  agrega un descuento porcentual por cantidad.

Las aplica `core.utils.process_products`. Cada campo de la ficha del admin tiene su texto de ayuda; esta página es el
algoritmo completo, con diagramas y ejemplos. Versión en inglés: [price_rules.md](../en/price_rules.md).

## Dónde se aplican

`process_products(input_product_dict)` recibe `{str(product_id): ejemplares}` y devuelve `{product_id: ejemplares}`
(las claves vuelven como enteros). La llaman:

| Quién | Para qué |
|---|---|
| `Subscription.product_summary` | La facturación (`calc_price_from_products`) y toda pantalla que muestra el precio de una suscripción |
| `support.views.api_dynamic_prices` | El precio que se muestra al vender o al cambiar productos |

Por eso un cambio en una regla vale **desde la próxima factura de todas las suscripciones a las que se aplica**, y en
el momento en los precios que se muestran al vender. Las facturas ya hechas no cambian.

## El algoritmo

```mermaid
flowchart TD
    start(["Productos que lleva la suscripción"]) --> loop{"Siguiente regla activa,<br/>por orden (la más baja primero)"}
    loop -- "no quedan reglas" --> rest["Agregar los productos<br/>que ninguna regla sacó"] --> out(["Productos que se cobran"])
    loop --> block{"¿La suscripción tiene un producto<br/>de «Productos que la frenan»,<br/>o una regla anterior armó uno?"}
    block -- sí --> loop
    block -- no --> bundle{"¿Los productos de la suscripción<br/>son exactamente uno de los<br/>«Paquetes que la saltean»?"}
    bundle -- sí --> loop
    bundle -- no --> count["Contar productos<br/>(según «Qué cuenta»)"]
    count --> wild{"«Qué cuenta»"}
    wild -- "Uno de los que busca, más otro" --> any{"¿Más de un producto,<br/>y al menos uno<br/>de la lista?"}
    any -- sí --> add["Agregar el producto resultante"] --> loop
    any -- no --> loop
    wild -- "vacío, o todos los productos" --> cmp{"¿La cuenta cumple<br/>«Comparación» + «Cuántos»?"}
    cmp -- no --> loop
    cmp -- sí --> mode{"«Qué hace»"}
    mode -- "Los reemplaza" --> replace["Sacar todos los productos que busca,<br/>poner el producto resultante"] --> loop
    mode -- "Agrega" --> add
    mode -- "Reemplaza uno" --> crash["Error: el precio<br/>no se puede calcular"]
```

Paso a paso, para cada regla activa por `priority` ascendente (las que no tienen van al final: PostgreSQL ordena los
`NULL` al final):

1. **¿Está frenada?** Si algún producto de `products_not_pool` está entre los productos que le quedan a la suscripción,
   o entre los que ya pusieron en la salida las reglas anteriores, la regla se saltea.
2. **¿Es un paquete a saltear?** Si los productos que le quedan a la suscripción son exactamente (como multiconjunto)
   los de uno de los paquetes de `ignore_product_bundle`, la regla se saltea.
3. **Contar.** Qué se cuenta depende de `wildcard_mode`:
   - **Vacío:** los productos que quedan y están en `products_pool`.
   - **`pool_or_any` («Todos los productos de la suscripción»)**: `products_pool` **no se usa**. Cuenta todos los
     productos que quedan, salvo:
     - los que tienen `has_implicit_discount` («Fuera de los descuentos generales»);
     - los de tipo «Otro» (`O`), tengan o no el tilde (it/utopia-crm-ladiaria#90);
     - un descuento (`D` o `P`) con `target_product`: el descuento no cuenta, y saca a su producto objetivo de la
       cuenta. Si el objetivo no está entre los que quedan pero lo armó una regla anterior (un descuento sobre «5
       días»), la cuenta baja uno.

     Después suma uno por cada producto armado por una regla anterior de «Los reemplaza» cuyo producto resultante no
     es un descuento ni está fuera de los descuentos generales: un paquete cuenta como **un** producto.
   - **`pool_and_any` («Uno de los que busca, más cualquier otro producto»)**: si la suscripción traía más de un
     producto (contados antes de cualquier regla) y al menos uno de los que quedan está en la lista, agrega el producto
     resultante, con los ejemplares del primer producto que lleva la suscripción. No mira `amount_to_pick`,
     `amount_to_pick_condition` ni `mode`. Pasa a la regla siguiente.
4. **Comparar.** `eq` («Exactamente»): cuenta == `amount_to_pick`. `gt` («Más de»): cuenta > `amount_to_pick`. Si no
   se cumple, pasa a la regla siguiente.
5. **Actuar**, según `mode`:
   - **1, «Los reemplaza»**: pone `resulting_product` en la salida, con los ejemplares del primer producto contado, y
     saca **todos** los productos de `products_pool` de los que quedan, así las reglas siguientes no los ven.
   - **3, «Agrega»**: pone `resulting_product` en la salida, con los ejemplares del primer producto que lleva la
     suscripción. No saca nada.
   - **2, «Reemplaza uno»**: **no funciona.** Indexa un `Product` como si fuera una tupla
     (`products_in_list_and_pool[0][1]`) y tira `TypeError` apenas una regla así se cumple. No usarlo.
6. Después de la última regla, se agregan a la salida todos los productos que quedan.

La salida es un diccionario: si dos reglas arman el mismo producto resultante, aparece una sola vez.

## Lo que pasa después: un solo descuento porcentual por factura

`calc_price_from_products` calcula el precio de la salida. De los descuentos porcentuales (`P`) sin producto objetivo
se queda **sólo con el último que encuentra**, y lo que arman las reglas va antes que los productos que quedan. Así
que si la suscripción ya lleva un descuento porcentual propio sin objetivo, gana ése y el descuento por cantidad que
agregó una regla no se aplica.

## Los campos

| Campo | En el admin | Qué hace |
|---|---|---|
| `active` | Activo | Sólo se aplican las reglas activas |
| `priority` | Orden | El orden en que se revisan, la más baja primero; vacío va al final. No tiene que ver con la prioridad de facturación del producto |
| `notes` | Notas | Para las personas; el código no las lee |
| `wildcard_mode` | Qué cuenta | Vacío, `pool_or_any` o `pool_and_any`: ver el paso 3 |
| `products_pool` | Productos que busca | Lo que se cuenta cuando «Qué cuenta» está vacío; no se usa con `pool_or_any` |
| `amount_to_pick_condition` | Comparación | `eq` (Exactamente) o `gt` (Más de) |
| `amount_to_pick` | Cuántos | El número contra el que se compara |
| `mode` | Qué hace | 1 Los reemplaza, 3 Agrega; 2 Reemplaza uno no funciona |
| `resulting_product` | Producto resultante | Lo que arma la regla. Obligatorio en los modos 1 y 3: sin él, `process_products` falla |
| `products_not_pool` | Productos que la frenan | Paso 1 |
| `ignore_product_bundle` | Paquetes que la saltean | Paso 2 |
| `choose_one_product` | Producto a reemplazar | Sólo para el modo 2, que no funciona |

## Ejemplo: las reglas de un diario

Las reglas que usa la diaria (seis, todas activas). Los productos de cada día son `lun` … `vie`; los que los juntan,
`2-dias`, `3-dias` y `5-dias`; los descuentos por cantidad, `cant-2` (8 %) y `cant-3+` (10 %).

| Orden | Qué cuenta | Productos que busca | Condición | Qué hace | Producto resultante |
|---|---|---|---|---|---|
| 1 | Vacío | `lun` … `vie` | Exactamente 5 | Los reemplaza | `5-dias` |
| 2 | Vacío | `lun` … `vie` | Exactamente 3 | Los reemplaza | `3-dias` |
| 3 | Vacío | `lun` … `vie` | Exactamente 2 | Los reemplaza | `2-dias` |
| 4 | Todos los productos | (ninguno) | Más de 3 | Agrega | `cant-3+` |
| 5 | Todos los productos | (decorativa) | Exactamente 2 | Agrega | `cant-2` |
| 6 | Todos los productos | (decorativa) | Más de 2 | Agrega | `cant-3+` |

La regla 4 sobra: cada vez que se cumple (4 o más), también se cumple la 6 (3 o más), que agrega el mismo producto.

```mermaid
flowchart LR
    subgraph carries["La suscripción lleva"]
        lun & mar & mie & jue & vie
        digital
    end
    subgraph bundle["Reglas 1–3: juntan los días"]
        five["5-dias"]
    end
    subgraph qty["Reglas 4–6: cuentan productos"]
        c["5-dias + digital<br/>= 2 productos"]
    end
    lun & mar & mie & jue & vie --> five
    five --> c
    digital --> c
    c --> res(["Se cobra: 5-dias, digital, cant-2 (8 %)"])
```

Ejemplos, verificados corriendo `process_products` con estas reglas:

| La suscripción lleva | Regla que se cumple | Se cobra |
|---|---|---|
| `lun`, `jue` | 3 | `2-dias` |
| `lun`, `mie`, `vie` | 2 | `3-dias` |
| `lun` … `vie` | 1 | `5-dias` |
| `jue` | ninguna (1 día) | `jue` a su propio precio |
| `lun` … `jue` | ninguna de 1–3 (4 días); 4 y 6 cuentan 4 productos | cada día a su propio precio, más `cant-3+` |
| `digital` | ninguna | `digital` |
| `digital`, `fin-de-semana` | 5 | los dos, más `cant-2` |
| `lun` … `vie`, `digital`, `lento` | 1, después 6 (3 productos: no son más de 3, así que la 4 no) | `5-dias`, los dos, más `cant-3+` |
| `digital`, `fin-de-semana`, descuento con objetivo `digital` | ninguna: `digital` no cuenta, queda 1 producto | los dos, más el descuento |
| `lun` … `vie`, `digital`, descuento con objetivo `5-dias` | 1; `5-dias` no cuenta, queda 1 producto | `5-dias`, `digital`, el descuento |
| `digital`, un producto fuera de los descuentos generales | ninguna: 1 producto | los dos |

Un solo día de semana, o cuatro, no cumple ninguna regla de las que juntan: cada día se cobra a su propio precio, así
que el precio de cada día importa.

## Trampas

- **El orden importa.** Las reglas por cantidad van después de las que juntan: antes, cinco días contarían como cinco
  productos.
- **`products_pool` es decorativa con `pool_or_any`.** El admin la sigue mostrando; la ayuda lo dice.
- **Un descuento sin objetivo cuenta como un producto con `pool_or_any`**, salvo que esté fuera de los descuentos
  generales. Como se aplica un solo descuento porcentual sin objetivo por factura, casi nunca cambia el precio.
- **Ejemplares.** El producto resultante lleva los ejemplares de un producto (el primero contado, o el primero que
  lleva la suscripción), no una suma.
- **`resulting_product` admite vacío, pero en la práctica es obligatorio** en los modos 1 y 3.
- **Sin uso en la diaria** (contado en producción el 2026-12-03): el modo 2, `pool_and_any`, `choose_one_product`,
  `products_not_pool` e `ignore_product_bundle`. Están documentados tal como se comporta el código, no como opciones
  recomendadas.
