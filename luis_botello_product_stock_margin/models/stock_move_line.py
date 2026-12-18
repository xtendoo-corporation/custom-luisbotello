from odoo import _, models
from odoo.exceptions import UserError


class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    def _get_related_invoices(self):
        """Facturas (de proveedor o de cliente) del pedido que originó el movimiento."""
        self.ensure_one()
        move = self.move_id
        invoice_lines = move.purchase_line_id.invoice_lines
        if 'sale_line_id' in move._fields:
            invoice_lines |= move.sale_line_id.invoice_lines
        return invoice_lines.move_id.filtered(
            lambda m: m.move_type != 'entry' and m.state != 'cancel')

    def action_view_related_invoice(self):
        """Abre la factura relacionada con el movimiento (lista si hay varias)."""
        self.ensure_one()
        invoices = self._get_related_invoices()
        if not invoices:
            raise UserError(_(
                "No hay ninguna factura relacionada con el movimiento %s.",
                self.reference or self.display_name))
        action = {
            'type': 'ir.actions.act_window',
            'name': _("Facturas"),
            'res_model': 'account.move',
            'context': {'create': False},
        }
        if len(invoices) == 1:
            action.update(view_mode='form', res_id=invoices.id)
        else:
            action.update(view_mode='list,form', domain=[('id', 'in', invoices.ids)])
        return action
