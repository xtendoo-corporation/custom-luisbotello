{
    'name': 'Luis Botello - Beneficio TPV por periodo',
    'version': '19.0.1.2.0',
    'category': 'Point of Sale/Reporting',
    'summary': 'Informe de beneficio (margen) del TPV agrupado por periodo.',
    'author': 'Xtendoo',
    'license': 'AGPL-3',
    'depends': ['point_of_sale'],
    'data': [
        'views/pos_order_report_views.xml',
    ],
    'assets': {
        # La vista pivot de Odoo 19 está en el bundle lazy: el parche debe ir ahí,
        # si no falla la carga de módulos JS en todo el backend.
        'web.assets_backend_lazy': [
            'luis_botello_pos_margin_report/static/src/pivot/pivot_model.js',
        ],
    },
    'installable': True,
    'application': False,
}
