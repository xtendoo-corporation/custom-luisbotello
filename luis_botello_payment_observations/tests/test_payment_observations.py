from odoo import Command, fields
from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestPaymentObservations(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env['res.partner'].create({'name': 'Proveedor test'})
        cls.product = cls.env['product.product'].create({'name': 'Prod test'})

    def _bill(self, price=100.0):
        bill = self.env['account.move'].create({
            'move_type': 'in_invoice',
            'partner_id': self.partner.id,
            'invoice_date': fields.Date.today(),
            'invoice_line_ids': [Command.create({
                'product_id': self.product.id,
                'quantity': 1,
                'price_unit': price,
                'tax_ids': [],
            })],
        })
        bill.action_post()
        return bill

    def _pay(self, bills, note, amount=None):
        wizard_model = self.env['account.payment.register'].with_context(
            active_model='account.move', active_ids=bills.ids)
        vals = {'observaciones_pago': note}
        if amount:
            vals['amount'] = amount
        wizard = wizard_model.create(vals)
        wizard.action_create_payments()

    def test_note_saved_on_bill(self):
        bill = self._bill()
        self._pay(bill, 'Pagado por transferencia')
        self.assertIn('Pagado por transferencia', bill.observaciones_pago)
        self.assertEqual(bill.payment_state, 'paid')

    def test_note_saved_on_all_selected_bills(self):
        bills = self._bill() | self._bill(50.0)
        self._pay(bills, 'Pago conjunto')
        for bill in bills:
            self.assertIn('Pago conjunto', bill.observaciones_pago)

    def test_notes_accumulate(self):
        bill = self._bill()
        self._pay(bill, 'Primer plazo', amount=40.0)
        self._pay(bill, 'Segundo plazo')
        self.assertIn('Primer plazo', bill.observaciones_pago)
        self.assertIn('Segundo plazo', bill.observaciones_pago)

    def test_no_note_leaves_field_empty(self):
        bill = self._bill()
        self._pay(bill, False)
        self.assertFalse(bill.observaciones_pago)

    def test_field_in_views(self):
        wiz = self.env['account.payment.register'].get_view(
            self.env.ref('account.view_account_payment_register_form').id,
            'form')
        self.assertIn('observaciones_pago', wiz['arch'])
        move = self.env['account.move'].get_view(
            self.env.ref('account.view_move_form').id, 'form')
        self.assertIn('observaciones_pago', move['arch'])
