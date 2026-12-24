from odoo import fields, models


class AccountPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'

    observaciones_pago = fields.Text(
        string='Observaciones',
        help='Se guardarán en las facturas que se paguen con este asistente.',
    )

    def _create_payments(self):
        payments = super()._create_payments()
        note = (self.observaciones_pago or '').strip()
        if note:
            line = '%s: %s' % (
                fields.Date.to_string(self.payment_date), note)
            for move in self.line_ids.move_id:
                move.observaciones_pago = (
                    '%s\n%s' % (move.observaciones_pago, line)
                    if move.observaciones_pago else line)
        return payments
