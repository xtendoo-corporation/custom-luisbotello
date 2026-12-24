from odoo import fields, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    observaciones_pago = fields.Text(
        string='Observaciones de pago',
        copy=False,
        tracking=True,
        help='Observaciones escritas al registrar el pago de la factura. '
             'Si se paga varias veces, cada observación se añade a las '
             'anteriores.',
    )
