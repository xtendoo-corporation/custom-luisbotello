{
    'name': 'Luis Botello - Último proveedor primero',
    'version': '19.0.1.0.0',
    'category': 'Inventory/Purchase',
    'summary': 'Al confirmar una compra o publicar una factura de proveedor, '
               'ese proveedor pasa a ser el primero de la lista de '
               'proveedores de cada producto.',
    'author': 'Xtendoo',
    'license': 'LGPL-3',
    'depends': ['purchase'],
    'data': [
        'views/reorder_wizard_views.xml',
    ],
    'installable': True,
    'application': False,
}
