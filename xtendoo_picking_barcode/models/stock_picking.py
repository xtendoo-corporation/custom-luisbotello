# Copyright 2026 Xtendoo Corporation
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).
from odoo import _, api, models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    @api.model
    def get_product_by_barcode(self, barcode):
        """Resuelve un código escaneado (código de barras o referencia interna)."""
        barcode = (barcode or "").strip()
        Product = self.env["product.product"]
        product = Product.browse()
        if barcode:
            product = Product.search([("barcode", "=", barcode)], limit=1)
            if not product:
                product = Product.search([("default_code", "=", barcode)], limit=1)
        if not product:
            return {
                "success": False,
                "message": _("No se encontró ningún producto con el código: %s", barcode),
            }
        return {
            "success": True,
            "product": {"id": product.id, "display_name": product.display_name},
        }
