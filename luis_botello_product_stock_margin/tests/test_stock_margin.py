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

    def test_history_button_opens_product_moves_of_the_warehouse(self):
        wh = self.env['stock.warehouse'].search([], limit=1)
        other_wh = self.env['stock.warehouse'].create(
            {'name': 'Otro almacén', 'code': 'OTW'})
        quants = self.env['stock.quant'].with_context(inventory_mode=True)
        for warehouse, qty in ((wh, 5.0), (other_wh, 3.0)):
            quants.create({
                'product_id': self.product.id,
                'location_id': warehouse.lot_stock_id.id,
                'inventory_quantity': qty,
            }).action_apply_inventory()
        quant = self.env['stock.quant'].search([
            ('product_id', '=', self.product.id),
            ('location_id', '=', wh.lot_stock_id.id)])
        action = quant.action_view_history_by_warehouse()
        self.assertEqual(action['res_model'], 'stock.move.line')
        lines = self.env['stock.move.line'].search(action['domain'])
        self.assertTrue(lines)
        self.assertEqual(lines.product_id, self.product)
        self.assertEqual(sum(lines.mapped('quantity')), 5.0)
        self.assertIn(self.product.display_name, action['name'])

    def test_history_button_in_warehouse_list(self):
        view = self.env.ref(
            'luis_botello_product_stock_margin.view_stock_by_warehouse_list')
        buttons = etree.fromstring(view.arch).xpath('//button')
        self.assertEqual(
            [b.get('name') for b in buttons], ['action_view_history_by_warehouse'])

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
