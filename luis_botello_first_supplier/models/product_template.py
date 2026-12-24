from odoo import models

MAX_SELLERS = 10


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    def _promote_seller(self, partner, line_values=None):
        """Deja al proveedor ``partner`` como primero de la lista.

        Si el producto ya lo tiene, se reordenan sus líneas (conservando su
        orden relativo) por delante del resto. Si no lo tiene y se pasa
        ``line_values``, se crea con esos valores y se pone primero.
        """
        for template in self:
            sellers = template.seller_ids.sorted(
                lambda s: (s.sequence, -s.min_qty, s.price, s.id))
            own = sellers.filtered(lambda s: s.partner_id == partner)
            if own and sellers[:len(own)] == own:
                continue
            if not own:
                if not line_values or len(sellers) > MAX_SELLERS:
                    continue
                own = self.env['product.supplierinfo'].create(
                    dict(line_values, partner_id=partner.id,
                         product_tmpl_id=template.id))
                sellers = sellers | own
            ordered = own | (sellers - own)
            for index, seller in enumerate(ordered, start=1):
                if seller.sequence != index:
                    seller.sequence = index

    def _get_last_purchase_partners(self):
        """Proveedor de la última compra confirmada o factura de proveedor
        publicada de cada producto (con fecha).

        :return: ``{product.template id: (res.partner, fecha, origen)}``
        """
        self.env.flush_all()
        companies = self.env.companies.ids
        self.env.cr.execute("""
            SELECT DISTINCT ON (tid) tid, partner, d, src FROM (
                SELECT pp.product_tmpl_id AS tid,
                       COALESCE(p.parent_id, p.id) AS partner,
                       po.date_approve::date AS d, 'compra' AS src
                  FROM purchase_order_line pol
                  JOIN purchase_order po ON po.id = pol.order_id
                  JOIN res_partner p ON p.id = po.partner_id
                  JOIN product_product pp ON pp.id = pol.product_id
                 WHERE po.state IN ('purchase', 'done')
                   AND pol.display_type IS NULL
                   AND po.company_id IN %(companies)s
                UNION ALL
                SELECT pp.product_tmpl_id,
                       COALESCE(p.parent_id, p.id),
                       am.invoice_date, 'factura'
                  FROM account_move_line aml
                  JOIN account_move am ON am.id = aml.move_id
                  JOIN res_partner p ON p.id = am.partner_id
                  JOIN product_product pp ON pp.id = aml.product_id
                 WHERE am.move_type = 'in_invoice'
                   AND am.state = 'posted'
                   AND aml.display_type = 'product'
                   AND am.company_id IN %(companies)s
            ) ev
            WHERE d IS NOT NULL
            ORDER BY tid, d DESC, src
        """, {'companies': tuple(companies)})
        Partner = self.env['res.partner']
        return {
            tid: (Partner.browse(partner), d, src)
            for tid, partner, d, src in self.env.cr.fetchall()
        }
