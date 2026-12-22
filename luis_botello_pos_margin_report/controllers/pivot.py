import io
import json
from copy import copy

from werkzeug.datastructures import FileStorage

from odoo import http
from odoo.http import request

from odoo.addons.web.controllers.pivot import TableExporter

INDENT = '     '
CODE_HEADER = 'Código'


def add_product_code_column(jdata, codes_by_product):
    """Devuelve ``jdata`` con el código de producto en la columna A y el
    nombre de la fila en la columna B. Si no hay filas de producto, no cambia nada.

    En las filas que no son de producto (totales, otras agrupaciones) el código
    queda vacío.
    """
    rows = jdata.get('rows', [])
    if not any(row.get('field') == 'product_id' and row.get('res_id') for row in rows):
        return jdata
    new_rows = []
    for row in rows:
        code = ''
        if row.get('field') == 'product_id':
            code = codes_by_product.get(row.get('res_id'), '')
        new_rows.append({
            'title': code,
            'indent': 0,
            'values': [{
                'value': f"{row['indent'] * INDENT}{row['title']}",
                'is_bold': row['indent'] == 0,
            }] + row['values'],
        })
    jdata = dict(jdata)
    jdata['rows'] = new_rows
    jdata['col_group_headers'] = [
        [{'title': '', 'width': 1, 'height': 1, 'is_bold': False}] + header_row
        for header_row in jdata['col_group_headers']]
    jdata['measure_headers'] = [
        {'title': 'Producto', 'is_bold': True}] + jdata['measure_headers']
    return jdata


class PosPivotExporter(TableExporter):

    @http.route()
    def export_xlsx(self, data, **kw):
        jdata = json.load(data) if isinstance(data, FileStorage) else json.loads(data)
        # Solo el pivote del análisis de pedidos TPV (js_class
        # pos_order_report_pivot) marca la exportación con product_code_column.
        if not (jdata and jdata.get('product_code_column')):
            return super().export_xlsx(json.dumps(jdata), **kw)
        product_ids = {
            row['res_id'] for row in jdata.get('rows', [])
            if row.get('field') == 'product_id' and row.get('res_id')}
        products = request.env['product.product'].with_context(
            active_test=False).browse(product_ids)
        codes = {product.id: product.default_code or '' for product in products}
        new_jdata = add_product_code_column(jdata, codes)
        response = super().export_xlsx(json.dumps(new_jdata), **kw)
        if new_jdata is not jdata:
            self._set_code_header(response, len(new_jdata['col_group_headers']))
        return response

    @staticmethod
    def _set_code_header(response, header_rows):
        """Pone "Código" en la cabecera de la columna A, con el estilo de la B."""
        import openpyxl  # noqa: PLC0415
        workbook = openpyxl.load_workbook(io.BytesIO(response.get_data()))
        sheet = workbook.active
        row = header_rows + 1  # la fila de medidas va tras las de columnas
        cell, ref = sheet.cell(row=row, column=1), sheet.cell(row=row, column=2)
        cell.value = CODE_HEADER
        cell._style = copy(ref._style)
        output = io.BytesIO()
        workbook.save(output)
        response.set_data(output.getvalue())
