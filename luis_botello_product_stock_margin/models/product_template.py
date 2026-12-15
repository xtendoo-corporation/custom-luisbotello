from odoo import api, fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    margin_amount = fields.Monetary(
        string='Margen',
        compute='_compute_margin',
        currency_field='currency_id',
        groups='luis_botello_permisions.group_show_margin',
        help="Precio de venta menos coste.",
    )
    margin_percent = fields.Float(
        string='Margen (%)',
        compute='_compute_margin',
        digits=(16, 2),
        groups='luis_botello_permisions.group_show_margin',
        help="Margen sobre el precio de venta: (precio - coste) / precio.",
    )

    seller_partner_ids = fields.Many2many(
        'res.partner',
        string='Proveedores',
        compute='_compute_seller_partner_ids',
        help="Proveedores de la pestaña Compra de la ficha del producto.",
    )

    @api.depends('seller_ids.partner_id')
    def _compute_seller_partner_ids(self):
        for product in self:
            product.seller_partner_ids = product.seller_ids.partner_id

    @api.depends('list_price', 'standard_price')
    @api.depends_context('company')
    def _compute_margin(self):
        for product in self:
            amount = product.list_price - product.standard_price
            product.margin_amount = amount
            product.margin_percent = (
                amount / product.list_price * 100.0 if product.list_price else 0.0
            )

    def action_view_stock_by_warehouse(self):
        """Stock de las variantes (interno y en tránsito), agrupado por almacén."""
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(
            'luis_botello_product_stock_margin.action_stock_by_warehouse')
        # Internas, y también las de tránsito que cuelgan de un almacén
        # (p. ej. «Furgón de tránsito»), para ver lo que va en camino.
        action['domain'] = [
            ('product_tmpl_id', '=', self.id),
            '|',
            ('location_id.usage', '=', 'internal'),
            '&',
            ('location_id.usage', '=', 'transit'),
            ('location_id.warehouse_id', '!=', False),
        ]
        return action
