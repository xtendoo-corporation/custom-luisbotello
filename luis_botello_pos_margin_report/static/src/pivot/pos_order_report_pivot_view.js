import { registry } from "@web/core/registry";
import { PivotModel } from "@web/views/pivot/pivot_model";
import { pivotView } from "@web/views/pivot/pivot_view";

/**
 * Pivot of the POS orders analysis. The Excel export also sends the field and
 * the record id of each row, so the server can write the product code in its
 * own column (see controllers/pivot.py).
 */
export class PosOrderReportPivotModel extends PivotModel {
    exportData() {
        const data = super.exportData(...arguments);
        const groupBys = this.metaData.fullRowGroupBys.map((groupBy) => groupBy.split(":")[0]);
        data.product_code_column = true;
        this.getTable().rows.forEach((row, index) => {
            if (row.indent > 0 && data.rows[index]) {
                data.rows[index].field = groupBys[row.indent - 1];
                data.rows[index].res_id = row.groupId[0][row.indent - 1];
            }
        });
        return data;
    }
}

export const posOrderReportPivotView = {
    ...pivotView,
    Model: PosOrderReportPivotModel,
};

registry.category("views").add("pos_order_report_pivot", posOrderReportPivotView);
