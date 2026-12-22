# Luis Botello - Proveedor en análisis de pedidos TPV

Añade a `report.pos.order` (Punto de venta > Informes > Análisis de pedidos):

- **Búsqueda "Proveedor"**: encuentra las ventas de los artículos que tengan ese
  proveedor en cualquier línea de `product.supplierinfo`, sea cual sea su posición.
  Las líneas de proveedor de otras compañías se ignoran (regla de registro
  estándar: compañía vacía o compañías activas).
- **Proveedor principal** (`supplier_id`): columna de lista y agrupación. Es el
  `product.supplierinfo` con menor secuencia (la variante prevalece sobre la
  plantilla). Es el proveedor **actual**, no el vigente en la fecha de venta.
- **Stock** (`stock_qty`): existencias actuales en el almacén del punto de venta.

La consulta SQL sigue dando una fila por línea de pedido: varios proveedores (o
varias tarifas del mismo proveedor) no duplican cantidades ni importes.

## Favoritos antiguos

Los filtros guardados (`ir.filters`) con un dominio sobre `supplier_id` siguen
filtrando solo por el proveedor principal. Para que busquen en todos los
proveedores hay que cambiar `supplier_id` por `product_tmpl_id.seller_ids.partner_id`
en su dominio.
