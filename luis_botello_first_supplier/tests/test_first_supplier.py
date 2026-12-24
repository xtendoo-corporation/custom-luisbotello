from odoo import Command, fields
from odoo.tests.common import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestFirstSupplier(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Partner = cls.env['res.partner']
        cls.vendor_a = Partner.create({'name': 'Proveedor A'})
        cls.vendor_b = Partner.create({'name': 'Proveedor B'})
        cls.vendor_c = Partner.create({'name': 'Proveedor C'})
        cls.product = cls.env['product.product'].create({
            'name': 'Producto test',
            'seller_ids': [
                Command.create({'partner_id': cls.vendor_a.id, 'price': 1,
                                'sequence': 1}),
                Command.create({'partner_id': cls.vendor_b.id, 'price': 2,
                                'sequence': 2}),
            ],
        })

    def _first(self, product=None):
        product = product or self.product
        return product.seller_ids.sorted(
            lambda s: (s.sequence, s.id))[:1].partner_id

    def _order(self, partner, product=None):
        product = product or self.product
        return self.env['purchase.order'].create({
            'partner_id': partner.id,
            'order_line': [Command.create({
                'product_id': product.id, 'product_qty': 1,
                'price_unit': 5.0})],
        })

    def _bill(self, partner, move_type='in_invoice', product=None):
        product = product or self.product
        return self.env['account.move'].create({
            'move_type': move_type,
            'partner_id': partner.id,
            'invoice_date': fields.Date.today(),
            'invoice_line_ids': [Command.create({
                'product_id': product.id, 'quantity': 1,
                'price_unit': 7.0, 'tax_ids': []})],
        })

    def test_confirm_order_promotes_existing_seller(self):
        self.assertEqual(self._first(), self.vendor_a)
        self._order(self.vendor_b).button_confirm()
        self.assertEqual(self._first(), self.vendor_b)
        self.assertEqual(len(self.product.seller_ids), 2)

    def test_confirm_order_new_seller_goes_first(self):
        self._order(self.vendor_c).button_confirm()
        self.assertEqual(self._first(), self.vendor_c)
        self.assertEqual(len(self.product.seller_ids), 3)

    def test_previous_first_stays_second(self):
        self._order(self.vendor_b).button_confirm()
        ordered = self.product.seller_ids.sorted(
            lambda s: (s.sequence, s.id)).partner_id
        self.assertEqual(ordered, self.vendor_b | self.vendor_a)
        self.assertEqual(ordered[1], self.vendor_a)

    def test_post_bill_promotes_existing_seller(self):
        self._bill(self.vendor_b).action_post()
        self.assertEqual(self._first(), self.vendor_b)

    def test_post_bill_new_seller_created_first_with_price(self):
        self._bill(self.vendor_c).action_post()
        self.assertEqual(self._first(), self.vendor_c)
        new = self.product.seller_ids.filtered(
            lambda s: s.partner_id == self.vendor_c)
        self.assertEqual(new.price, 7.0)

    def test_refund_does_not_reorder(self):
        self._bill(self.vendor_b, 'in_refund').action_post()
        self.assertEqual(self._first(), self.vendor_a)

    def test_draft_bill_and_draft_order_do_not_reorder(self):
        self._bill(self.vendor_b)
        self._order(self.vendor_b)
        self.assertEqual(self._first(), self.vendor_a)

    def test_all_lines_of_seller_move_together(self):
        self.product.seller_ids = [Command.create({
            'partner_id': self.vendor_b.id, 'price': 1.5, 'min_qty': 10,
            'sequence': 3})]
        self._order(self.vendor_b).button_confirm()
        ordered = self.product.seller_ids.sorted(
            lambda s: (s.sequence, s.id)).partner_id
        self.assertEqual(ordered, self.vendor_b + self.vendor_b + self.vendor_a)


@tagged('post_install', '-at_install')
class TestReorderWizard(TestFirstSupplier):

    def _reset_order(self):
        """Deja A primero y B segundo, como antes de cualquier compra."""
        sellers = self.product.seller_ids
        sellers.filtered(lambda s: s.partner_id == self.vendor_a).sequence = 1
        sellers.filtered(lambda s: s.partner_id == self.vendor_b).sequence = 2

    def _wizard(self):
        return self.env['first.supplier.reorder.wizard'].create({})

    def test_simulation_does_not_modify(self):
        self._order(self.vendor_b).button_confirm()
        self._reset_order()
        wizard = self._wizard()
        wizard.action_simulate()
        self.assertEqual(wizard.state, 'simulated')
        line = wizard.line_ids.filtered(
            lambda l: l.template_id == self.product.product_tmpl_id)
        self.assertEqual(line.new_partner_id, self.vendor_b)
        self.assertEqual(line.current_partner_id, self.vendor_a)
        self.assertEqual(self._first(), self.vendor_a)

    def test_apply_reorders(self):
        self._order(self.vendor_b).button_confirm()
        self._reset_order()
        wizard = self._wizard()
        wizard.action_simulate()
        wizard.action_apply()
        self.assertEqual(wizard.state, 'done')
        self.assertEqual(self._first(), self.vendor_b)

    def test_apply_requires_simulation(self):
        with self.assertRaises(Exception):
            self._wizard().action_apply()

    def test_already_first_and_no_history_untouched(self):
        other = self.env['product.product'].create({
            'name': 'Sin historial',
            'seller_ids': [
                Command.create({'partner_id': self.vendor_a.id, 'sequence': 1}),
                Command.create({'partner_id': self.vendor_b.id, 'sequence': 2}),
            ],
        })
        self._order(self.vendor_b).button_confirm()  # ya queda B primero
        wizard = self._wizard()
        wizard.action_simulate()
        templates = wizard.line_ids.template_id
        self.assertNotIn(self.product.product_tmpl_id, templates)
        self.assertNotIn(other.product_tmpl_id, templates)

    def test_last_purchase_wins_by_date(self):
        old = self._order(self.vendor_a)
        old.button_confirm()
        new = self._order(self.vendor_b)
        new.button_confirm()
        old.date_approve = '2020-01-01'
        self._reset_order()
        wizard = self._wizard()
        wizard.action_simulate()
        line = wizard.line_ids.filtered(
            lambda l: l.template_id == self.product.product_tmpl_id)
        self.assertEqual(line.new_partner_id, self.vendor_b)

    def test_missing_seller_not_created(self):
        self._order(self.vendor_c).button_confirm()
        self.product.seller_ids.filtered(
            lambda s: s.partner_id == self.vendor_c).unlink()
        wizard = self._wizard()
        wizard.action_simulate()
        wizard.action_apply()
        self.assertNotIn(self.vendor_c, self.product.seller_ids.partner_id)
