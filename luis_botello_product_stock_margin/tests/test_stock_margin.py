from lxml import etree

from odoo.tests import tagged
from odoo.addons.base.tests.common import BaseCommon


@tagged('post_install', '-at_install')
class TestStockMargin(BaseCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.product = cls.env['product.product'].create({
            'name': 'Producto margen',
            'is_storable': True,
            'list_price': 20.0,
            'standard_price': 15.0,
        })

    def test_margin(self):
        tmpl = self.product.product_tmpl_id
        self.assertAlmostEqual(tmpl.margin_amount, 5.0)
        self.assertAlmostEqual(tmpl.margin_percent, 25.0)
        tmpl.list_price = 0.0
        self.assertEqual(tmpl.margin_percent, 0.0)

    def test_stock_by_warehouse_action(self):
        wh = self.env['stock.warehouse'].search([], limit=1)
        self.env['stock.quant'].with_context(inventory_mode=True).create({
            'product_id': self.product.id,
            'location_id': wh.lot_stock_id.id,
            'inventory_quantity': 7.0,
        }).action_apply_inventory()
        action = self.product.product_tmpl_id.action_view_stock_by_warehouse()
        quants = self.env['stock.quant'].search(action['domain'])
        self.assertEqual(sum(quants.mapped('quantity')), 7.0)
        self.assertEqual(quants.warehouse_id, wh)

    def test_stock_by_warehouse_quantities_next_to_group_name(self):
        """Las cantidades van justo tras el almacén para verse junto al nombre del grupo."""
        view = self.env.ref(
            'luis_botello_product_stock_margin.view_stock_by_warehouse_list')
        names = [n.get('name') for n in etree.fromstring(view.arch).iter('field')]
        self.assertEqual(
            names[:4],
            ['warehouse_id', 'quantity', 'reserved_quantity', 'available_quantity'])

    def test_margin_restricted_to_margin_group(self):
        """El margen deja deducir el coste: solo para «Mostrar Márgenes y Costes»."""
        group = 'luis_botello_permisions.group_show_margin'
        fields_ = self.env['product.template']._fields
        self.assertEqual(fields_['margin_amount'].groups, group)
        self.assertEqual(fields_['margin_percent'].groups, group)
        view = self.env.ref(
            'luis_botello_product_stock_margin.product_template_form_view_margin')
        self.assertIn(group, view.arch_db)

    def test_sellers_optional_column(self):
        """La lista de productos ofrece la columna Proveedores (todos) como opcional."""
        tmpl = self.product.product_tmpl_id
        self.assertFalse(tmpl.seller_partner_ids)
        vendors = self.env['res.partner'].create([
            {'name': 'Proveedor A'}, {'name': 'Proveedor B'}])
        for vendor in vendors:
            self.env['product.supplierinfo'].create({
                'partner_id': vendor.id,
                'product_tmpl_id': tmpl.id,
                'price': 1.0,
            })
        self.assertEqual(tmpl.seller_partner_ids, vendors)
        view = self.env['product.template'].get_view(
            self.env.ref('product.product_template_tree_view').id, 'list')
        arch = view['arch']
        self.assertIn('seller_partner_ids', arch)
        self.assertIn('optional="hide"', arch.split('seller_partner_ids')[1].split('/>')[0])
        self.assertLess(arch.index('seller_partner_ids'), arch.index('name="list_price"'))
