from lxml import etree

from odoo import Command
from odoo.tests import tagged
from odoo.tools.safe_eval import safe_eval

from odoo.addons.point_of_sale.tests.common import TestPoSCommon


@tagged('post_install', '-at_install')
class TestReportPosOrderSupplier(TestPoSCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.vendor_a = cls.env['res.partner'].create({'name': 'Vendor A'})
        cls.vendor_b = cls.env['res.partner'].create({'name': 'Vendor B'})
        cls.Report = cls.env['report.pos.order']

    def setUp(self):
        super().setUp()
        self.config = self.basic_config
        self.open_new_session()

    def _create_product_with_vendors(self, name, sellers=()):
        product = self.create_product(name, self.categ_basic, 100)
        product.product_tmpl_id.write({'seller_ids': [
            Command.create(vals) for vals in sellers]})
        return product

    def _create_order(self, product, qty=1.0):
        amount = 100 * qty
        order = self.env['pos.order'].create({
            'session_id': self.pos_session.id,
            'lines': [Command.create({
                'name': 'OL/0001',
                'product_id': product.id,
                'price_unit': 100,
                'qty': qty,
                'tax_ids': [],
                'price_subtotal': amount,
                'price_subtotal_incl': amount,
            })],
            'amount_total': amount,
            'amount_tax': 0,
            'amount_paid': 0,
            'amount_return': 0,
        })
        self.env.flush_all()
        return order

    def _vendor_search_domain(self, value):
        """Domain the "Vendor" search field builds when ``value`` is searched."""
        view = self.Report.get_view(
            self.env.ref('point_of_sale.view_report_pos_order_search').id, 'search')
        node = etree.fromstring(view['arch']).xpath("//field[@name='supplier_id']")[0]
        return safe_eval(node.get('filter_domain'), {'raw_value': value, 'self': value})

    def test_supplier_is_main_vendor_and_rows_not_duplicated(self):
        product = self._create_product_with_vendors('Supplier product', [
            {'partner_id': self.vendor_b.id, 'sequence': 2, 'price': 4},
            {'partner_id': self.vendor_a.id, 'sequence': 1, 'price': 5},
        ])
        order = self._create_order(product)
        rows = self.Report.search([('order_id', '=', order.id)])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows.supplier_id, self.vendor_a)

    def test_field_labels(self):
        self.assertEqual(self.Report._fields['supplier_id'].string, 'Main Vendor')
        arch = self.Report.get_view(
            self.env.ref('point_of_sale.view_report_pos_order_search').id, 'search')['arch']
        node = etree.fromstring(arch)
        self.assertEqual(
            node.xpath("//field[@name='supplier_id']")[0].get('string'), 'Vendor')
        self.assertEqual(
            node.xpath("//filter[@name='group_supplier']")[0].get('string'), 'Main Vendor')

    def test_search_matches_any_vendor_position(self):
        product = self._create_product_with_vendors('Two vendors', [
            {'partner_id': self.vendor_a.id, 'sequence': 1, 'price': 5},
            {'partner_id': self.vendor_b.id, 'sequence': 2, 'price': 4},
        ])
        order = self._create_order(product)
        base = [('order_id', '=', order.id)]
        for vendor in (self.vendor_a, self.vendor_b):
            rows = self.Report.search(base + self._vendor_search_domain(vendor.id))
            self.assertEqual(len(rows), 1, vendor.name)
            # Typing the name without picking a suggestion works too.
            rows = self.Report.search(base + self._vendor_search_domain(vendor.name))
            self.assertEqual(len(rows), 1, vendor.name)
        other = self.env['res.partner'].create({'name': 'Unrelated vendor'})
        self.assertFalse(self.Report.search(base + self._vendor_search_domain(other.id)))

    def test_amounts_not_duplicated_with_several_vendor_lines(self):
        product = self._create_product_with_vendors('Price tiers', [
            {'partner_id': self.vendor_a.id, 'sequence': 1, 'min_qty': 0, 'price': 5},
            {'partner_id': self.vendor_a.id, 'sequence': 1, 'min_qty': 10, 'price': 4},
            {'partner_id': self.vendor_b.id, 'sequence': 2, 'price': 6},
        ])
        order = self._create_order(product, qty=3.0)
        domain = [('order_id', '=', order.id)] + self._vendor_search_domain(self.vendor_a.id)
        rows = self.Report.search(domain)
        self.assertEqual(len(rows), 1)
        [[qty, total]] = self.Report._read_group(
            domain, aggregates=['product_qty:sum', 'price_total:sum'])
        self.assertEqual(qty, 3)
        self.assertAlmostEqual(total, 300)
        # Grouping by main vendor keeps a single group with the real quantity.
        groups = self.Report._read_group(
            [('order_id', '=', order.id)], groupby=['supplier_id'],
            aggregates=['product_qty:sum'])
        self.assertEqual(groups, [(self.vendor_a, 3)])

    def test_product_without_vendors_still_listed(self):
        product = self._create_product_with_vendors('No vendors')
        order = self._create_order(product)
        rows = self.Report.search([('order_id', '=', order.id)])
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows.supplier_id)
        self.assertFalse(self.Report.search(
            [('order_id', '=', order.id)] + self._vendor_search_domain(self.vendor_a.id)))

    def test_vendor_lines_of_other_companies_ignored(self):
        other_company = self.env['res.company'].create({'name': 'Other company'})
        product = self._create_product_with_vendors('Multi company', [
            {'partner_id': self.vendor_a.id, 'sequence': 1, 'price': 5},
            {'partner_id': self.vendor_b.id, 'sequence': 2, 'price': 4,
             'company_id': other_company.id},
        ])
        order = self._create_order(product)
        user = self.env['res.users'].create({
            'name': 'POS report user',
            'login': 'pos_report_supplier_user',
            'company_id': order.company_id.id,
            'company_ids': [Command.set(order.company_id.ids)],
            'group_ids': [Command.set([
                self.env.ref('base.group_user').id,
                self.env.ref('point_of_sale.group_pos_user').id,
            ])],
        })
        report = self.Report.with_user(user)
        base = [('order_id', '=', order.id)]
        # Without record rules (superuser) the other company's line would match.
        self.assertEqual(
            len(self.Report.search(base + self._vendor_search_domain(self.vendor_b.id))), 1)
        self.assertEqual(len(report.search(base + self._vendor_search_domain(self.vendor_a.id))), 1)
        self.assertFalse(report.search(base + self._vendor_search_domain(self.vendor_b.id)))
