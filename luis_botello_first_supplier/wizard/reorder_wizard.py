from odoo import _, fields, models
from odoo.exceptions import UserError


class FirstSupplierReorderWizard(models.TransientModel):
    _name = 'first.supplier.reorder.wizard'
    _description = 'Reordenar proveedores según la última compra'

    state = fields.Selection(
        [('draft', 'Inicio'), ('simulated', 'Simulado'), ('done', 'Aplicado')],
        default='draft', readonly=True)
    summary = fields.Text(readonly=True)
    line_ids = fields.One2many(
        'first.supplier.reorder.wizard.line', 'wizard_id', string='Cambios',
        readonly=True)

    def _reopen(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def action_simulate(self):
        """Calcula los cambios sin modificar ningún producto."""
        self.ensure_one()
        self.line_ids.unlink()
        templates = self.env['product.template']
        last = templates._get_last_purchase_partners()
        vals, already_first, not_in_list = [], 0, 0
        for template in templates.browse(list(last)).exists():
            partner, date, source = last[template.id]
            sellers = template.seller_ids.sorted(
                lambda s: (s.sequence, -s.min_qty, s.price, s.id))
            own = sellers.filtered(lambda s: s.partner_id == partner)
            if not own:
                not_in_list += 1
            elif sellers[:len(own)] == own:
                already_first += 1
            else:
                vals.append({
                    'wizard_id': self.id,
                    'template_id': template.id,
                    'current_partner_id': sellers[:1].partner_id.id,
                    'new_partner_id': partner.id,
                    'last_date': date,
                    'source': source,
                })
        self.env['first.supplier.reorder.wizard.line'].create(vals)
        self.write({
            'state': 'simulated',
            'summary': _(
                "Productos con compra o factura: %(total)s\n"
                "Cambiarían de primer proveedor: %(change)s\n"
                "Ya tienen como primero al último proveedor: %(first)s\n"
                "Último proveedor que no está en la ficha (no se toca): "
                "%(missing)s",
                total=len(last), change=len(vals), first=already_first,
                missing=not_in_list),
        })
        return self._reopen()

    def action_apply(self):
        """Aplica los cambios de la simulación."""
        self.ensure_one()
        if self.state != 'simulated':
            raise UserError(_("Primero hay que ejecutar la simulación."))
        for line in self.line_ids:
            line.template_id.sudo()._promote_seller(line.new_partner_id)
        self.write({
            'state': 'done',
            'summary': _("Proveedores reordenados en %s productos.",
                         len(self.line_ids)),
        })
        return self._reopen()


class FirstSupplierReorderWizardLine(models.TransientModel):
    _name = 'first.supplier.reorder.wizard.line'
    _description = 'Cambio de primer proveedor'

    wizard_id = fields.Many2one(
        'first.supplier.reorder.wizard', ondelete='cascade', required=True)
    template_id = fields.Many2one('product.template', string='Producto')
    current_partner_id = fields.Many2one(
        'res.partner', string='Primer proveedor actual')
    new_partner_id = fields.Many2one(
        'res.partner', string='Pasaría a ser el primero')
    last_date = fields.Date(string='Fecha última compra')
    source = fields.Char(string='Origen')
