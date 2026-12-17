# Copyright 2026 Xtendoo Corporation
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).
from odoo.tests import tagged
from odoo.tests.common import HttpCase, TransactionCase


@tagged("post_install", "-at_install")
class TestPickingBarcode(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.product = cls.env["product.product"].create(
            {"name": "Producto escaneo", "barcode": "8400000099991", "default_code": "ESC-1"}
        )

    def test_search_by_barcode(self):
        res = self.env["stock.picking"].get_product_by_barcode("8400000099991")
        self.assertTrue(res["success"])
        self.assertEqual(res["product"]["id"], self.product.id)

    def test_search_by_internal_reference(self):
        res = self.env["stock.picking"].get_product_by_barcode(" ESC-1 ")
        self.assertTrue(res["success"])
        self.assertEqual(res["product"]["id"], self.product.id)

    def test_unknown_code(self):
        res = self.env["stock.picking"].get_product_by_barcode("0000000000000")
        self.assertFalse(res["success"])
        self.assertIn("0000000000000", res["message"])

    def test_empty_code(self):
        self.assertFalse(self.env["stock.picking"].get_product_by_barcode("")["success"])

    def test_form_view_uses_barcode_controller(self):
        arch = self.env["stock.picking"].get_view(
            self.env.ref("stock.view_picking_form").id, "form"
        )["arch"]
        self.assertIn('js_class="picking_barcode_form"', arch)


@tagged("post_install", "-at_install")
class TestPickingBarcodeTour(HttpCase):
    def test_scan_adds_and_sums_lines(self):
        user_vals = {}
        if "require_attendance" in self.env["res.users"]._fields:
            # Evita el asistente de asistencia de luis_botello_login al entrar.
            user_vals["require_attendance"] = False
        self.env["res.users"].create(
            {
                **user_vals,
                "name": "Escaneo Tour",
                "login": "scan_tour",
                "password": "scan_tour_pwd_2026",
                "group_ids": [
                    (6, 0, self.env.ref("base.group_user").ids
                     + self.env.ref("base.group_system").ids
                     + self.env.ref("stock.group_stock_manager").ids)
                ],
            }
        )
        self.env["product.product"].create(
            {
                "name": "Producto tour escaneo",
                "barcode": "8400000099991",
                "is_storable": True,
            }
        )
        warehouse = self.env["stock.warehouse"].search([], limit=1)
        picking_type = warehouse.int_type_id
        picking = self.env["stock.picking"].create(
            {
                "picking_type_id": picking_type.id,
                "location_id": warehouse.lot_stock_id.id,
                "location_dest_id": warehouse.lot_stock_id.id,
            }
        )
        self.start_tour(
            f"/odoo/action-stock.action_picking_tree_all/{picking.id}",
            "xtendoo_picking_barcode_tour",
            login="scan_tour",
        )
        move = picking.move_ids
        self.assertEqual(len(move), 1)
        self.assertEqual(move.product_uom_qty, 2.0)

    def test_scan_sums_quantity_when_confirmed(self):
        self.env["res.users"].create(
            {
                "name": "Escaneo Tour 2",
                "login": "scan_tour2",
                "password": "scan_tour_pwd_2026",
                "group_ids": [
                    (6, 0, self.env.ref("base.group_user").ids
                     + self.env.ref("base.group_system").ids
                     + self.env.ref("stock.group_stock_manager").ids)
                ],
            }
        )
        product = self.env["product.product"].create(
            {
                "name": "Producto tour confirmado",
                "barcode": "8400000099991",
                "is_storable": True,
            }
        )
        warehouse = self.env["stock.warehouse"].search([], limit=1)
        picking = self.env["stock.picking"].create(
            {
                "picking_type_id": warehouse.int_type_id.id,
                "location_id": warehouse.lot_stock_id.id,
                "location_dest_id": warehouse.lot_stock_id.id,
                "move_ids": [
                    (
                        0,
                        0,
                        {
                            "product_id": product.id,
                            "product_uom_qty": 5.0,
                            "product_uom": product.uom_id.id,
                            "location_id": warehouse.lot_stock_id.id,
                            "location_dest_id": warehouse.lot_stock_id.id,
                        },
                    )
                ],
            }
        )
        picking.action_confirm()
        self.assertEqual(picking.state, "confirmed")
        self.start_tour(
            f"/odoo/action-stock.action_picking_tree_all/{picking.id}",
            "xtendoo_picking_barcode_confirmed_tour",
            login="scan_tour2",
        )
        move = picking.move_ids
        self.assertEqual(len(move), 1)
        self.assertEqual(move.product_uom_qty, 5.0)
        self.assertEqual(move.quantity, 2.0)
