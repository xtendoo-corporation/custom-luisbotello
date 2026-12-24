{
    'name': 'Luis Botello - Observaciones al pagar facturas de proveedor',
    'version': '19.0.1.0.0',
    'category': 'Accounting',
    'summary': 'Campo «Observaciones» en el asistente de pago que se guarda '
               'en las facturas pagadas.',
    'author': 'Xtendoo',
    'license': 'LGPL-3',
    'depends': ['account'],
    'data': [
        'views/account_payment_register_views.xml',
        'views/account_move_views.xml',
    ],
    'installable': True,
    'application': False,
}
