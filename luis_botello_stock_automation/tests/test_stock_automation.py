from odoo.tests.common import TransactionCase

class TestStockAutomation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super(TestStockAutomation, cls).setUpClass()
        cls.stock_location = cls.env.ref('stock.stock_location_stock')
        cls.customer_location = cls.env.ref('stock.stock_location_customers')
        cls.picking_type_internal = cls.env.ref('stock.picking_type_internal')

        cls.product = cls.env['product.product'].create({
            'name': 'Test Product',
            'type': 'consu',
        })

    def test_picking_automation_header(self):
        """Test que crea un albarán hijo basado en el tipo de operación de la cabecera."""
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.picking_type_internal.id,
            'location_id': self.stock_location.id,
            'location_dest_id': self.customer_location.id,
            'next_picking_type_id': self.picking_type_internal.id,
        })
        self.env['stock.move'].create({
            'product_id': self.product.id,
            'product_uom_qty': 10,
            'product_uom': self.product.uom_id.id,
            'picking_id': picking.id,
            'location_id': self.stock_location.id,
            'location_dest_id': self.customer_location.id,
        })
        picking.action_confirm()
        picking.action_assign()
        picking.move_ids.quantity = 10
        picking.button_validate()

        # Verificar que se ha creado un nuevo albarán
        next_picking = self.env['stock.picking'].search([('origin', '=', picking.name)])
        self.assertTrue(next_picking, "Debería haberse creado un albarán hijo")
        self.assertEqual(next_picking.picking_type_id, self.picking_type_internal)
        self.assertEqual(next_picking.move_ids.product_id, self.product)
        self.assertEqual(next_picking.move_ids.product_uom_qty, 10)

    def test_picking_automation_line(self):
        """Test que crea un albarán hijo basado en el tipo de operación de la línea."""
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.picking_type_internal.id,
            'location_id': self.stock_location.id,
            'location_dest_id': self.customer_location.id,
        })
        self.env['stock.move'].create({
            'product_id': self.product.id,
            'product_uom_qty': 5,
            'product_uom': self.product.uom_id.id,
            'picking_id': picking.id,
            'location_id': self.stock_location.id,
            'location_dest_id': self.customer_location.id,
            'next_picking_type_id': self.picking_type_internal.id,
        })
        picking.action_confirm()
        picking.action_assign()
        picking.move_ids.quantity = 5
        picking.button_validate()

        # Verificar que se ha creado un nuevo albarán
        next_picking = self.env['stock.picking'].search([('origin', '=', picking.name)])
        self.assertTrue(next_picking, "Debería haberse creado un albarán hijo")
        self.assertEqual(next_picking.move_ids.product_uom_qty, 5)



class TestLocationsReadonlyViews(TransactionCase):
    """Ubicaciones origen/destino de solo lectura en 'Información adicional'."""

    def _check(self, xmlid):
        model = 'stock.move' if 'view_move_form' in xmlid else 'stock.move.line'
        res = self.env[model].get_view(self.env.ref(xmlid).id, 'form')
        from lxml import etree
        tree = etree.fromstring(res['arch'])
        group = tree.xpath("//group[@name='additional_info_grp']")
        self.assertTrue(group, "Debe existir el grupo Información adicional")
        for fname in ('location_id', 'location_dest_id'):
            nodes = group[0].xpath(".//field[@name='%s']" % fname)
            self.assertTrue(nodes, "%s debe estar en Información adicional" % fname)
            self.assertIn(nodes[0].get('readonly'), ('1', 'True'))

    def test_stock_move_form(self):
        self._check('stock.view_move_form')

    def test_stock_move_line_form(self):
        self._check('stock.view_move_line_form')


class TestPickingLocationsReadonly(TransactionCase):
    def test_picking_form_locations_readonly_in_extra_page(self):
        from lxml import etree
        self.env.user.group_ids = [(4, self.env.ref('stock.group_stock_multi_locations').id)]
        res = self.env['stock.picking'].get_view(self.env.ref('stock.view_picking_form').id, 'form')
        tree = etree.fromstring(res['arch'])
        for fname in ('location_id', 'location_dest_id'):
            main = tree.xpath("//sheet/group//group/field[@name='%s']" % fname)
            self.assertFalse(main,
                             "%s no debe estar en la cabecera" % fname)
            nodes = tree.xpath("//page[@name='extra']//field[@name='%s']" % fname)
            self.assertTrue(nodes, "%s debe estar en Info adicional" % fname)
            self.assertIn(nodes[0].get('readonly'), ('1', 'True'))

    def test_picking_form_locations_hidden_in_internal(self):
        from lxml import etree
        self.env.user.group_ids = [(4, self.env.ref('stock.group_stock_multi_locations').id)]
        res = self.env['stock.picking'].get_view(self.env.ref('stock.view_picking_form').id, 'form')
        tree = etree.fromstring(res['arch'])
        for fname in ('location_id', 'location_dest_id'):
            node = tree.xpath("//page[@name='extra']//field[@name='%s']" % fname)[0]
            self.assertIn("'internal'", node.get('invisible'))
