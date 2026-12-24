from odoo import models


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _post(self, soft=True):
        posted = super()._post(soft=soft)
        for move in posted.filtered(lambda m: m.move_type == 'in_invoice'):
            move._promote_bill_suppliers()
        return posted

    def _promote_bill_suppliers(self):
        self.ensure_one()
        partner = self.partner_id.parent_id or self.partner_id
        if not partner:
            return
        for line in self.invoice_line_ids.filtered(
                lambda l: l.display_type == 'product' and l.product_id):
            template = line.product_id.product_tmpl_id
            price = line.price_unit
            if line.product_uom_id and line.product_uom_id != template.uom_id:
                price = line.product_uom_id._compute_price(
                    price, template.uom_id)
            template.sudo()._promote_seller(partner, {
                'min_qty': 1.0,
                'price': price,
                'currency_id': self.currency_id.id,
                'discount': line.discount,
                'delay': 0,
            })
