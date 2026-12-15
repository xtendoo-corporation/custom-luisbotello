# Copyright 2026 Xtendoo Corporation
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html).
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class StockPicking(models.Model):
    _inherit = "stock.picking"

    is_transit_outbound = fields.Boolean(
        string="Salida hacia tránsito",
        compute="_compute_is_transit_outbound",
        help="El albarán saca mercancía de un almacén hacia la ubicación de tránsito.",
    )
    transit_dest_warehouse_id = fields.Many2one(
        "stock.warehouse",
        string="Almacén destino",
        compute="_compute_transit_dest_warehouse_id",
        inverse="_inverse_transit_dest_warehouse_id",
        store=True,
        readonly=False,
        help="Almacén que recibirá la mercancía. Al validar la salida se crea "
        "automáticamente su recepción desde tránsito.",
    )
    transit_state = fields.Selection(
        [("in_transit", "En camino"), ("delivered", "Entregado")],
        string="Estado del envío",
        compute="_compute_transit_state",
        store=True,
        help="En camino: la mercancía salió del origen y aún no se ha recibido.\n"
        "Entregado: el almacén destino ya validó la recepción.",
    )

    @api.depends("location_id.usage", "location_dest_id.usage")
    def _compute_is_transit_outbound(self):
        for picking in self:
            picking.is_transit_outbound = (
                picking.location_dest_id.usage == "transit"
                and picking.location_id.usage != "transit"
            )

    @api.depends("next_picking_type_id")
    def _compute_transit_dest_warehouse_id(self):
        for picking in self:
            next_type = picking.next_picking_type_id
            if next_type.default_location_src_id.usage == "transit":
                picking.transit_dest_warehouse_id = next_type.warehouse_id
            else:
                picking.transit_dest_warehouse_id = False

    def _inverse_transit_dest_warehouse_id(self):
        for picking in self:
            warehouse = picking.transit_dest_warehouse_id
            if not warehouse:
                continue
            picking.next_picking_type_id = picking._get_transit_receipt_type(warehouse)

    @api.depends(
        "state",
        "location_id.usage",
        "location_dest_id.usage",
        "child_picking_ids.state",
    )
    def _compute_transit_state(self):
        for picking in self:
            from_transit = picking.location_id.usage == "transit"
            to_transit = picking.location_dest_id.usage == "transit"
            state = False
            if from_transit and not to_transit:
                # Tramo de recepción: lo que falta por recibir está en camino.
                if picking.state == "done":
                    state = "delivered"
                elif picking.state in ("waiting", "confirmed", "assigned"):
                    # Un borrador (p. ej. un traslado nuevo) aún no ha enviado nada.
                    state = "in_transit"
            elif to_transit and not from_transit and picking.state == "done":
                # Tramo de salida ya enviado: depende de su(s) recepción(es).
                receipts = picking.child_picking_ids.filtered(
                    lambda c: c.state != "cancel"
                )
                if receipts:
                    if all(r.state == "done" for r in receipts):
                        state = "delivered"
                    else:
                        state = "in_transit"
            picking.transit_state = state

    def _get_transit_receipt_type(self, warehouse):
        """Operación «Tránsito → <almacén>» que recibe lo enviado por este albarán."""
        self.ensure_one()
        domain = [
            ("code", "=", "internal"),
            ("warehouse_id", "=", warehouse.id),
            ("default_location_src_id.usage", "=", "transit"),
        ]
        if self.location_dest_id:
            domain.append(("default_location_src_id", "=", self.location_dest_id.id))
        types = self.env["stock.picking.type"].search(domain)
        # Si hay varias (p. ej. una a caducados) se usa la que entra al stock principal.
        preferred = types.filtered(
            lambda t: t.default_location_dest_id == warehouse.lot_stock_id
        )
        return (preferred or types)[:1]

    def action_send_to_warehouse(self):
        """Un solo paso: deja lista la recepción en el almacén destino y valida la salida."""
        for picking in self:
            if not picking.is_transit_outbound:
                raise UserError(
                    _("%s no es una salida hacia tránsito.", picking.display_name)
                )
            warehouse = picking.transit_dest_warehouse_id
            if not warehouse:
                raise UserError(
                    _("Elige el almacén destino antes de enviar %s.", picking.display_name)
                )
            if not picking.next_picking_type_id:
                raise UserError(
                    _(
                        "El almacén %(wh)s no tiene una operación de recepción "
                        "desde tránsito configurada.",
                        wh=warehouse.display_name,
                    )
                )
            if picking.state == "draft":
                picking.action_confirm()
            if picking.state in ("confirmed", "waiting"):
                picking.action_assign()
        # Sin pantallas intermedias: lo que falte se queda en un pendiente.
        return self.with_context(skip_backorder=True).button_validate()
