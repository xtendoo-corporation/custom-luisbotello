/** @odoo-module **/

import { registry } from "@web/core/registry";
import { formView } from "@web/views/form/form_view";
import { FormController } from "@web/views/form/form_controller";
import { useService } from "@web/core/utils/hooks";
import { onMounted, onWillUnmount } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";

const MOVES_FIELD = "move_ids";

export class PickingBarcodeFormController extends FormController {
    setup() {
        super.setup();
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.barcodeBuffer = "";
        this.lastKeyTime = 0;
        this.barcodeTimeout = null;
        this.maxTimeBetweenKeys = 150;
        this.minBarcodeLength = 3;
        this.scanQueue = Promise.resolve();
        this.boundKeydownHandler = this.onKeyDown.bind(this);

        onMounted(() => {
            document.addEventListener("keydown", this.boundKeydownHandler, true);
        });
        onWillUnmount(() => {
            document.removeEventListener("keydown", this.boundKeydownHandler, true);
            if (this.barcodeTimeout) {
                clearTimeout(this.barcodeTimeout);
            }
        });
    }

    _isEditableTarget(target) {
        const tag = target && target.tagName ? target.tagName.toLowerCase() : null;
        return (
            tag === "input" ||
            tag === "textarea" ||
            tag === "select" ||
            !!(target && target.isContentEditable)
        );
    }

    _resetBuffer() {
        this.barcodeBuffer = "";
        this.lastKeyTime = 0;
    }

    onKeyDown(ev) {
        const target = ev.target || document.activeElement;
        // Si el usuario está escribiendo en un campo, se respeta (p. ej. buscar a mano).
        if (this._isEditableTarget(target)) {
            return;
        }
        if (["Shift", "Control", "Alt", "Meta", "CapsLock", "Escape"].includes(ev.key)) {
            return;
        }
        if (ev.key.length > 1 && ev.key !== "Enter" && ev.key !== "Tab") {
            return;
        }
        if (ev.ctrlKey || ev.altKey || ev.metaKey) {
            return;
        }

        if (ev.key === "Enter" || ev.key === "Tab") {
            if (this.barcodeTimeout) {
                clearTimeout(this.barcodeTimeout);
                this.barcodeTimeout = null;
            }
            if (this.barcodeBuffer.length >= this.minBarcodeLength) {
                ev.preventDefault();
                ev.stopPropagation();
                const barcode = this.barcodeBuffer;
                this._resetBuffer();
                this.processBarcode(barcode);
                return;
            }
            this._resetBuffer();
            return;
        }

        const now = Date.now();
        if (this.lastKeyTime > 0 && now - this.lastKeyTime > this.maxTimeBetweenKeys) {
            this.barcodeBuffer = "";
        }
        this.barcodeBuffer += ev.key;
        this.lastKeyTime = now;

        if (this.barcodeTimeout) {
            clearTimeout(this.barcodeTimeout);
        }
        this.barcodeTimeout = setTimeout(() => {
            this.barcodeTimeout = null;
            if (this.barcodeBuffer.length >= this.minBarcodeLength) {
                const barcode = this.barcodeBuffer;
                this._resetBuffer();
                this.processBarcode(barcode);
            } else {
                this._resetBuffer();
            }
        }, this.maxTimeBetweenKeys + 50);
    }

    _getMovesList(record) {
        return record.data[MOVES_FIELD];
    }

    _getRelationalValueId(value) {
        if (!value) {
            return false;
        }
        if (Array.isArray(value)) {
            return value[0];
        }
        return value.id ?? value.resId ?? false;
    }

    _playErrorBeep() {
        try {
            const ctx = new (window.AudioContext || window.webkitAudioContext)();
            const osc = ctx.createOscillator();
            osc.frequency.value = 220;
            osc.connect(ctx.destination);
            osc.start();
            osc.stop(ctx.currentTime + 0.25);
        } catch {
            // Sin audio disponible: el aviso visual basta.
        }
    }

    /**
     * Las lecturas se encolan: si el lector dispara varias seguidas ninguna se
     * pierde y se procesan en orden (la segunda suma sobre la línea de la primera).
     */
    processBarcode(barcode) {
        barcode = (barcode || "").trim();
        if (barcode.length < this.minBarcodeLength) {
            return this.scanQueue;
        }
        this.scanQueue = this.scanQueue.then(() => this._processBarcode(barcode));
        return this.scanQueue;
    }

    async _processBarcode(barcode) {
        try {
            const record = this.model.root;
            if (!record) {
                return;
            }
            if (["done", "cancel"].includes(record.data.state)) {
                this._playErrorBeep();
                this.notification.add(
                    _t("No se puede escanear en un traslado hecho o cancelado."),
                    { type: "warning", title: _t("Traslado no editable") }
                );
                return;
            }
            const result = await this.orm.call("stock.picking", "get_product_by_barcode", [], {
                barcode,
            });
            if (!result.success) {
                this._playErrorBeep();
                this.notification.add(result.message, {
                    type: "warning",
                    title: _t("Producto no encontrado"),
                });
                return;
            }
            await this.addProductToMoves(record, result.product);
        } catch (error) {
            console.error("Error al procesar el código de barras:", error);
        }
    }

    /**
     * En borrador solo existe la Demanda (la columna Cantidad está oculta y se
     * rellena al confirmar), así que se suma ahí. Con el traslado ya confirmado
     * se suma a la Cantidad, que es lo que se mueve realmente.
     */
    _getQtyField(record) {
        return !record.isNew && record.data.state !== "draft"
            ? "quantity"
            : "product_uom_qty";
    }

    async addProductToMoves(record, product, qty = 1.0) {
        const moves = this._getMovesList(record);
        if (!moves || typeof moves.addNewRecord !== "function") {
            this.notification.add(
                _t("No se pudieron preparar las líneas del traslado para añadir el producto."),
                { type: "warning", title: _t("Líneas no disponibles") }
            );
            return null;
        }
        const qtyField = this._getQtyField(record);
        const existing = (moves.records || []).find(
            (line) => this._getRelationalValueId(line.data.product_id) === product.id
        );
        if (existing) {
            const newQty = (existing.data[qtyField] || 0) + qty;
            await existing.update({ [qtyField]: newQty });
            this.notification.add(
                _t("Cantidad actualizada: %(qty)s x %(product)s", {
                    qty: newQty,
                    product: product.display_name,
                }),
                { type: "success" }
            );
            return existing;
        }
        const line = await moves.addNewRecord({ mode: "edit", position: "bottom" });
        await line.update({
            product_id: { id: product.id, display_name: product.display_name },
        });
        await line.update({ [qtyField]: qty });
        this.notification.add(_t("Añadido: %s", product.display_name), { type: "success" });
        return line;
    }
}

registry.category("views").add("picking_barcode_form", {
    ...formView,
    Controller: PickingBarcodeFormController,
});
