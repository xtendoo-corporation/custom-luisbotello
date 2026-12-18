from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestScanSumsQuantity(TransactionCase):
    """Escanear dos veces el mismo producto debe sumar la cantidad, no crear otra línea.

    Este módulo no debe sobrescribir el comportamiento de los módulos de escaneo del
    POS convencional (regresión: forzaba una línea nueva por escaneo).
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.config = cls.env['pos.config'].create({'name': 'TPV discount_line test'})
        cls.config.open_ui()
        cls.session = cls.config.current_session_id
        cls.product = cls.env['product.product'].create({
            'name': 'Producto escaneo test',
            'barcode': '8400000099991',
            'available_in_pos': True,
            'sale_ok': True,
            'list_price': 10.0,
            'taxes_id': [(5, 0, 0)],
        })
        cls.order = cls.env['pos.order'].with_context(skip_completeness_check=True).create({
            'session_id': cls.session.id,
            'config_id': cls.config.id,
            'company_id': cls.config.company_id.id,
            'partner_id': cls.config.company_id.partner_id.id,
            'pricelist_id': cls.config.pricelist_id.id,
            'amount_tax': 0.0,
            'amount_total': 0.0,
            'amount_paid': 0.0,
            'amount_return': 0.0,
        })

    def _lines(self):
        return self.order.lines.filtered(lambda l: l.product_id == self.product)

    def test_add_product_by_barcode_sums_quantity(self):
        if not hasattr(self.order, 'add_product_by_barcode'):
            self.skipTest('pos_conventional_order_barcode no instalado')
        self.assertTrue(self.order.add_product_by_barcode(barcode=self.product.barcode)['success'])
        self.assertTrue(self.order.add_product_by_barcode(barcode=self.product.barcode)['success'])
        self.assertEqual(len(self._lines()), 1)
        self.assertEqual(self._lines().qty, 2.0)

    def test_scanner_sums_quantity(self):
        if not hasattr(self.order, '_apply_scanned_barcode'):
            self.skipTest('pos_conventional_barcode_scanner no instalado')
        self.order._apply_scanned_barcode(self.product.barcode)
        self.order._apply_scanned_barcode(self.product.barcode)
        self.assertEqual(len(self._lines()), 1)
        self.assertEqual(self._lines().qty, 2.0)
