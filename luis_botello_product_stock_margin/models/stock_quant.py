from odoo import models


class StockQuant(models.Model):
    _inherit = 'stock.quant'

    def action_view_history_by_warehouse(self):
        """Historial de movimientos del producto de esta línea en su almacén."""
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id(
            'stock.stock_move_line_action')
        if self.warehouse_id:
            place = [
                '|',
                ('location_id.warehouse_id', '=', self.warehouse_id.id),
                ('location_dest_id.warehouse_id', '=', self.warehouse_id.id),
            ]
            place_name = self.warehouse_id.name
        else:
            place = [
                '|',
                ('location_id', '=', self.location_id.id),
                ('location_dest_id', '=', self.location_id.id),
            ]
            place_name = self.location_id.display_name
        action['domain'] = [('product_id', '=', self.product_id.id)] + place
        action['name'] = self.env._(
            "Histórico: %(product)s - %(place)s",
            product=self.product_id.display_name, place=place_name)
        return action
