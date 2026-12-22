import io
import json

import openpyxl

from odoo import Command, http
from odoo.tests import HttpCase, TransactionCase, tagged

from odoo.addons.luis_botello_pos_margin_report.controllers.pivot import (
    add_product_code_column,
)
from odoo.addons.point_of_sale.tests.common import TestPoSCommon


@tagged('post_install', '-at_install')
class TestNoDefaultCode(TransactionCase):

    def test_actions_hide_default_code(self):
        for xmlid in (
            'point_of_sale.action_report_pos_order_all',
            'point_of_sale.action_report_pos_order_all_filtered',
            'luis_botello_pos_margin_report.action_luis_botello_pos_margin_report',
        ):
            action = self.env.ref(xmlid)
            self.assertIn('display_default_code', action.context, xmlid)

    def test_display_name_without_code(self):
        product = self.env['product.product'].create({
            'name': 'Producto test', 'default_code': 'REF01'})
        self.assertEqual(
            product.with_context(display_default_code=False).display_name,
            'Producto test')

    def test_read_group_by_product_without_code(self):
        product = self.env['product.product'].create({
            'name': 'Producto test', 'default_code': 'REF01'})
        Report = self.env['report.pos.order']
        for method in ('formatted_read_group', 'web_read_group'):
            Report.with_context(display_default_code=True)
            self.assertTrue(hasattr(Report, method))
        self.assertEqual(
            product.with_context(display_default_code=True).display_name,
            '[REF01] Producto test')


@tagged('post_install', '-at_install')
class TestUnitCost(TransactionCase):

    def test_unit_cost_field(self):
        field = self.env['report.pos.order']._fields['unit_cost']
        self.assertEqual(field.aggregator, 'avg')
        self.assertEqual(field.string, 'Coste unidad')

    def test_unit_cost_query(self):
        Report = self.env['report.pos.order']
        self.assertIn('unit_cost', Report._select())
        Report.search([], limit=5).read(['unit_cost', 'total_cost', 'product_qty'])


@tagged('post_install', '-at_install')
class TestProductDefaultCode(TransactionCase):

    def test_code_field_and_query(self):
        Report = self.env['report.pos.order']
        self.assertEqual(Report._fields['product_default_code'].string, 'Código de producto')
        self.assertIn('product_default_code', Report._select())
        Report.search([], limit=5).read(['product_default_code', 'product_id'])

    def test_code_column_before_product_in_list(self):
        view = self.env['report.pos.order'].get_view(
            self.env.ref('point_of_sale.report_pos_order_view_tree').id, 'list')
        arch = view['arch']
        self.assertLess(arch.index('product_default_code'), arch.index('"product_id"'))

    def test_analysis_has_list_and_pivot_rows(self):
        action = self.env.ref('point_of_sale.action_report_pos_order_all')
        self.assertIn('list', action.view_mode)
        arch = self.env['report.pos.order'].get_view(
            self.env.ref('point_of_sale.view_report_pos_order_pivot').id, 'pivot')['arch']
        self.assertIn('"product_id"', arch)
        self.assertNotIn('product_default_code', arch)


@tagged('post_install', '-at_install')
class TestPivotProductLabel(TestPoSCommon):

    def test_group_by_product_label_without_code(self):
        """El pivote recibe el nombre sin [código], aunque el contexto lo pida."""
        product = self.create_product('Producto pivote', self.categ_basic, 10)
        product.default_code = '00693'
        self.config = self.basic_config
        self.open_new_session()
        order = self.env['pos.order'].create({
            'session_id': self.pos_session.id,
            'lines': [Command.create({
                'name': 'OL/0001', 'product_id': product.id, 'price_unit': 10,
                'qty': 1.0, 'tax_ids': [], 'price_subtotal': 10, 'price_subtotal_incl': 10,
            })],
            'amount_total': 10, 'amount_tax': 0, 'amount_paid': 0, 'amount_return': 0,
        })
        self.env.flush_all()
        groups = self.env['report.pos.order'].with_context(
            display_default_code=True).formatted_read_group(
            [('order_id', '=', order.id)], ['product_id'], ['__count'])
        self.assertEqual(groups[0]['product_id'], (product.id, 'Producto pivote'))


def _export_jdata(rows, group_bys=('product_id',), flagged=True):
    jdata = {
        'model': 'report.pos.order', 'title': 'Análisis', 'measure_count': 1,
        'row_group_bys': list(group_bys),
        'col_group_headers': [[{'title': 'Total', 'width': 1, 'height': 1}]],
        'measure_headers': [{'title': 'Cantidad', 'is_bold': False}],
        'rows': rows,
    }
    if flagged:
        jdata['product_code_column'] = True
    return jdata


@tagged('post_install', '-at_install')
class TestPivotExportCode(TransactionCase):

    def test_code_in_column_a_name_in_b(self):
        rows = [
            {'title': 'Total', 'indent': 0, 'values': [{'value': 9}]},
            {'title': 'Ibuprofeno', 'indent': 1, 'field': 'product_id',
             'res_id': 7, 'values': [{'value': 5}]},
            {'title': 'Sin código', 'indent': 1, 'field': 'product_id',
             'res_id': 8, 'values': [{'value': 4}]},
        ]
        res = add_product_code_column(_export_jdata(rows), {7: '00693', 8: ''})
        self.assertEqual(
            [(row['title'], row['values'][0]['value'], row['values'][1]['value'])
             for row in res['rows']],
            [('', 'Total', 9), ('00693', '     Ibuprofeno', 5), ('', '     Sin código', 4)])
        self.assertTrue(res['rows'][0]['values'][0]['is_bold'])
        self.assertEqual(res['measure_headers'][0]['title'], 'Producto')
        self.assertEqual(len(res['col_group_headers'][0]), 2)

    def test_non_product_rows_have_empty_code(self):
        rows = [
            {'title': 'Total', 'indent': 0, 'values': [{'value': 9}]},
            {'title': 'Medicamentos', 'indent': 1, 'field': 'product_categ_id',
             'res_id': 3, 'values': [{'value': 9}]},
            {'title': 'Ibuprofeno', 'indent': 2, 'field': 'product_id',
             'res_id': 7, 'values': [{'value': 9}]},
        ]
        res = add_product_code_column(
            _export_jdata(rows, ['product_categ_id', 'product_id']), {7: 'REF7'})
        self.assertEqual([row['title'] for row in res['rows']], ['', '', 'REF7'])
        self.assertEqual(res['rows'][2]['values'][0]['value'], '          Ibuprofeno')

    def test_no_product_rows_unchanged(self):
        jdata = _export_jdata(
            [{'title': 'Total', 'indent': 0, 'values': [{'value': 1}]},
             {'title': 'Medicamentos', 'indent': 1, 'field': 'product_categ_id',
              'res_id': 3, 'values': [{'value': 1}]}],
            ['product_categ_id'])
        self.assertIs(add_product_code_column(jdata, {}), jdata)


@tagged('post_install', '-at_install')
class TestPivotExportHttp(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.users'].create({
            'name': 'Export tester', 'login': 'export_tester',
            'password': 'export_tester_pwd!1',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])],
        })
        cls.product_zeros = cls.env['product.product'].create(
            {'name': 'Aurecon spray', 'default_code': '00693'})
        cls.product_no_code = cls.env['product.product'].create({'name': 'Sin código'})

    def _export(self, jdata):
        self.authenticate('export_tester', 'export_tester_pwd!1')
        resp = self.url_open(
            '/web/pivot/export_xlsx',
            data={'data': json.dumps(jdata), 'csrf_token': http.Request.csrf_token(self)},
            allow_redirects=False)
        self.assertEqual(resp.status_code, 200)
        sheet = openpyxl.load_workbook(io.BytesIO(resp.content)).active
        return [[cell.value for cell in row] for row in sheet.iter_rows()]

    def _product_rows(self):
        return [
            {'title': 'Total', 'indent': 0, 'values': [{'value': 3}]},
            {'title': 'Aurecon spray', 'indent': 1, 'field': 'product_id',
             'res_id': self.product_zeros.id, 'values': [{'value': 2}]},
            {'title': 'Sin código', 'indent': 1, 'field': 'product_id',
             'res_id': self.product_no_code.id, 'values': [{'value': 1}]},
        ]

    def test_export_code_and_name_in_separate_cells(self):
        values = self._export(_export_jdata(self._product_rows()))
        self.assertEqual(values[1][:3], ['Código', 'Producto', 'Cantidad'])
        self.assertEqual(values[2][:3], [None, 'Total', 3])
        # Texto, no número: conserva los ceros iniciales.
        self.assertEqual(values[3][:3], ['00693', '     Aurecon spray', 2])
        self.assertIsInstance(values[3][0], str)
        self.assertEqual(values[4][:3], [None, '     Sin código', 1])

    def test_export_unchanged_without_flag(self):
        """Otros pivots (sin el js_class del análisis) exportan como el estándar."""
        values = self._export(_export_jdata(self._product_rows(), flagged=False))
        self.assertEqual(values[1][:2], [None, 'Cantidad'])
        self.assertEqual(values[3][:2], ['     Aurecon spray', 2])

    def test_export_unchanged_without_product_rows(self):
        rows = [
            {'title': 'Total', 'indent': 0, 'values': [{'value': 3}]},
            {'title': 'Medicamentos', 'indent': 1, 'field': 'product_categ_id',
             'res_id': 1, 'values': [{'value': 3}]},
        ]
        flagged = self._export(_export_jdata(rows, ['product_categ_id']))
        standard = self._export(_export_jdata(rows, ['product_categ_id'], flagged=False))
        self.assertEqual(flagged, standard)


@tagged('post_install', '-at_install')
class TestCodeNotGroupable(TransactionCase):

    def test_code_not_offered_for_grouping(self):
        info = self.env['report.pos.order'].fields_get(['product_default_code'])
        self.assertFalse(info['product_default_code']['groupable'])
        self.assertTrue(self.env['report.pos.order'].fields_get(
            ['product_id'])['product_id']['groupable'])

    def test_no_code_group_filter_in_search(self):
        for xmlid in (
            'point_of_sale.view_report_pos_order_search',
            'luis_botello_pos_margin_report.view_luis_botello_report_pos_order_margin_search',
        ):
            arch = self.env['report.pos.order'].get_view(
                self.env.ref(xmlid).id, 'search')['arch']
            self.assertNotIn("'group_by': 'product_default_code'", arch)
            self.assertNotIn('"group_by": "product_default_code"', arch)


@tagged('post_install', '-at_install')
class TestPivotView(TransactionCase):

    ASSET = '/luis_botello_pos_margin_report/static/src/pivot/pos_order_report_pivot_view.js'

    def _paths(self, bundle):
        return [path[0] for path in self.env['ir.asset']._get_asset_paths(bundle, {})]

    def test_view_in_lazy_bundle(self):
        """La vista extiende PivotModel, que vive en el bundle lazy (no en el eager)."""
        self.assertNotIn(self.ASSET, self._paths('web.assets_backend'))
        self.assertIn(self.ASSET, self._paths('web.assets_backend_lazy'))
        self.assertNotIn(
            '/luis_botello_pos_margin_report/static/src/pivot/pivot_model.js',
            self._paths('web.assets_backend_lazy'))

    def test_js_class_only_on_orders_analysis_pivot(self):
        Report = self.env['report.pos.order']
        arch = Report.get_view(
            self.env.ref('point_of_sale.view_report_pos_order_pivot').id, 'pivot')['arch']
        self.assertIn('js_class="pos_order_report_pivot"', arch)
        margin_arch = Report.get_view(self.env.ref(
            'luis_botello_pos_margin_report.view_luis_botello_report_pos_order_margin_pivot'
        ).id, 'pivot')['arch']
        self.assertNotIn('js_class', margin_arch)
