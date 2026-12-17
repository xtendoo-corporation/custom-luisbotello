# Copyright 2026 Xtendoo Corporation
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).
{
    "name": "Escaneo de códigos de barras en traslados",
    "summary": "Escanea productos en cualquier punto del albarán: cada lectura "
    "añade una línea o suma 1 a la existente, como en el TPV.",
    "version": "19.0.1.0.0",
    "author": "Xtendoo Corporation",
    "website": "https://www.xtendoo.es",
    "category": "Warehouse",
    "depends": ["stock"],
    "data": ["views/stock_picking_views.xml"],
    "assets": {
        "web.assets_backend": [
            "xtendoo_picking_barcode/static/src/js/picking_barcode_form_controller.js",
        ],
        "web.assets_tests": [
            "xtendoo_picking_barcode/static/tests/tours/picking_barcode_tour.js",
        ],
    },
    "license": "LGPL-3",
    "installable": True,
    "application": False,
}
