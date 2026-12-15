# Copyright 2026 Xtendoo Corporation
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestTransitSimple(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Warehouse = cls.env["stock.warehouse"]
        cls.wh_a = Warehouse.create({"name": "Origen TS", "code": "OTS"})
        cls.wh_b = Warehouse.create({"name": "Destino TS", "code": "DTS"})
        cls.transit = cls.env["stock.location"].create(
            {"name": "Tránsito TS", "usage": "transit"}
        )
        PickingType = cls.env["stock.picking.type"]
        cls.type_out = PickingType.create(
            {
                "name": "A a tránsito",
                "code": "internal",
                "sequence_code": "OTSTR",
                "warehouse_id": cls.wh_a.id,
                "default_location_src_id": cls.wh_a.lot_stock_id.id,
                "default_location_dest_id": cls.transit.id,
            }
        )
        cls.type_in_b = PickingType.create(
            {
                "name": "Tránsito a B",
                "code": "internal",
                "sequence_code": "DTSIN",
                "warehouse_id": cls.wh_b.id,
                "default_location_src_id": cls.transit.id,
                "default_location_dest_id": cls.wh_b.lot_stock_id.id,
            }
        )
        # Una segunda operación hacia una sububicación (no debe elegirse)
        cls.sub_b = cls.env["stock.location"].create(
            {"name": "Caducados", "location_id": cls.wh_b.lot_stock_id.id}
        )
        PickingType.create(
            {
                "name": "Tránsito a B caducados",
                "code": "internal",
                "sequence_code": "DTSCAD",
                "warehouse_id": cls.wh_b.id,
                "default_location_src_id": cls.transit.id,
                "default_location_dest_id": cls.sub_b.id,
            }
        )
        cls.product = cls.env["product.product"].create(
            {"name": "Producto TS", "is_storable": True}
        )
        cls.env["stock.quant"]._update_available_quantity(
            cls.product, cls.wh_a.lot_stock_id, 10
        )

    def _outbound(self, warehouse=None, qty=4):
        picking = self.env["stock.picking"].create(
            {
                "picking_type_id": self.type_out.id,
                "location_id": self.wh_a.lot_stock_id.id,
                "location_dest_id": self.transit.id,
                "transit_dest_warehouse_id": warehouse.id if warehouse else False,
                "move_ids": [
                    (
                        0,
                        0,
                        {
                            "product_id": self.product.id,
                            "product_uom_qty": qty,
                            "product_uom": self.product.uom_id.id,
                            "location_id": self.wh_a.lot_stock_id.id,
                            "location_dest_id": self.transit.id,
                        },
                    )
                ],
            }
        )
        return picking

    def test_destination_sets_next_type(self):
        picking = self._outbound(self.wh_b)
        self.assertEqual(picking.next_picking_type_id, self.type_in_b)
        self.assertTrue(picking.is_transit_outbound)

    def test_next_type_reflects_warehouse(self):
        picking = self._outbound()
        picking.next_picking_type_id = self.type_in_b
        self.assertEqual(picking.transit_dest_warehouse_id, self.wh_b)

    def test_send_requires_destination(self):
        picking = self._outbound()
        with self.assertRaises(UserError):
            picking.action_send_to_warehouse()

    def test_send_only_for_transit_outbound(self):
        picking = self._outbound(self.wh_b)
        receipt_type = self.env["stock.picking.type"].search(
            [("warehouse_id", "=", self.wh_a.id), ("code", "=", "incoming")], limit=1
        )
        picking.picking_type_id = receipt_type
        picking.location_dest_id = self.wh_a.lot_stock_id
        with self.assertRaises(UserError):
            picking.action_send_to_warehouse()

    def test_full_flow_ribbon(self):
        out = self._outbound(self.wh_b, qty=4)
        self.assertFalse(out.transit_state, "Sin enviar no hay ribbon")
        out.action_send_to_warehouse()
        self.assertEqual(out.state, "done")
        receipt = out.child_picking_ids
        self.assertEqual(len(receipt), 1)
        self.assertEqual(receipt.picking_type_id, self.type_in_b)
        self.assertEqual(receipt.location_dest_id, self.wh_b.lot_stock_id)
        self.assertEqual(receipt.state, "assigned")
        # Enviado, aún sin recibir: ambos extremos «En camino»
        self.assertEqual(out.transit_state, "in_transit")
        self.assertEqual(receipt.transit_state, "in_transit")
        # B valida la recepción
        receipt.button_validate()
        self.assertEqual(receipt.state, "done")
        self.assertEqual(receipt.transit_state, "delivered")
        self.assertEqual(out.transit_state, "delivered")
        stock_b = self.env["stock.quant"]._get_available_quantity(
            self.product, self.wh_b.lot_stock_id
        )
        self.assertEqual(stock_b, 4)

    def test_cancelled_receipt_not_delivered(self):
        out = self._outbound(self.wh_b)
        out.action_send_to_warehouse()
        out.child_picking_ids.action_cancel()
        # Sin recepción viva no se da por entregado ni se inventa «en camino»
        self.assertFalse(out.transit_state)

    def test_partial_send_keeps_rest_pending(self):
        out = self._outbound(self.wh_b, qty=6)
        out.action_confirm()
        out.action_assign()
        out.move_ids.quantity = 2
        out.action_send_to_warehouse()
        self.assertEqual(out.state, "done")
        backorder = self.env["stock.picking"].search([("backorder_id", "=", out.id)])
        self.assertTrue(backorder, "Lo no enviado queda como pendiente")
        self.assertEqual(sum(out.child_picking_ids.move_ids.mapped("product_uom_qty")), 2)

    def test_validate_button_hidden_on_transit_outbound(self):
        """En las salidas a tránsito solo queda «Enviar»; «Validar» se oculta."""
        arch = self.env["stock.picking"].get_view(view_type="form")["arch"]
        self.assertEqual(arch.count("or is_transit_outbound"), 2)
        self.assertIn('name="action_send_to_warehouse"', arch)

    def test_draft_receipt_leg_has_no_ribbon(self):
        """Un traslado nuevo «Tránsito → almacén» en borrador no está «en camino»."""
        draft = self.env["stock.picking"].create(
            {
                "picking_type_id": self.type_in_b.id,
                "location_id": self.transit.id,
                "location_dest_id": self.wh_b.lot_stock_id.id,
            }
        )
        self.assertEqual(draft.state, "draft")
        self.assertFalse(draft.transit_state)
