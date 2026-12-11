from odoo import api, fields, models


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    dest_location_names = fields.Char(
        string='Receipt Location',
        compute='_compute_dest_location_names',
        help="Warehouse location(s) where this purchase is received: the "
             "destination set on the lines or, if none, the default "
             "destination of the operation type.",
    )

    @api.depends(
        'order_line.dest_location_id',
        'picking_type_id.default_location_dest_id',
    )
    def _compute_dest_location_names(self):
        for order in self:
            locations = order.order_line.filtered(
                lambda l: not l.display_type
            ).dest_location_id
            if not locations:
                locations = order.picking_type_id.default_location_dest_id
            order.dest_location_names = ', '.join(
                locations.mapped('complete_name'))
