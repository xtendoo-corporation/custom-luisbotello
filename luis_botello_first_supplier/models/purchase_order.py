from odoo import models


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    def _add_supplier_to_product(self):
        super()._add_supplier_to_product()
        for order in self:
            partner = order.partner_id.parent_id or order.partner_id
            lines = order.order_line.filtered(
                lambda l: not l.display_type and l.product_id)
            lines.product_id.product_tmpl_id.sudo()._promote_seller(partner)
