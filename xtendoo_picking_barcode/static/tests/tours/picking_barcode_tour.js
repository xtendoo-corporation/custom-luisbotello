import { registry } from "@web/core/registry";

function scan(barcode) {
    for (const key of barcode) {
        document.body.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
    }
    document.body.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
}

registry.category("web_tour.tours").add("xtendoo_picking_barcode_tour", {
    steps: () => [
        {
            content: "Esperar a que cargue el formulario del traslado",
            trigger: ".o_form_view .o_field_x2many_list_row_add",
        },
        {
            content: "Escanear el producto por primera vez",
            trigger: ".o_form_view",
            run: () => scan("8400000099991"),
        },
        {
            content: "Aparece una línea con demanda 1",
            trigger: ".o_form_view .o_data_row:has([name='product_uom_qty'] input:value(1))",
        },
        {
            content: "Escanear el mismo producto otra vez",
            trigger: ".o_form_view",
            run: () => scan("8400000099991"),
        },
        {
            content: "La misma línea pasa a demanda 2 (no se crea otra)",
            trigger: ".o_form_view .o_data_row:has([name='product_uom_qty'] input:value(2))",
        },
        {
            content: "Solo hay una línea",
            trigger: ".o_form_view .o_list_renderer:not(:has(.o_data_row:nth-child(2)))",
        },
        {
            content: "Guardar el traslado",
            trigger: ".o_form_button_save",
            run: "click",
        },
        {
            content: "El traslado queda guardado",
            trigger: ".o_form_status_indicator_buttons.invisible:not(:visible)",
        },
    ],
});

registry.category("web_tour.tours").add("xtendoo_picking_barcode_confirmed_tour", {
    steps: () => [
        {
            content: "Esperar a que cargue el traslado confirmado",
            trigger: ".o_form_view .o_data_row [name='quantity']",
        },
        {
            content: "Escanear el producto de la línea existente",
            trigger: ".o_form_view",
            run: () => scan("8400000099991"),
        },
        {
            content: "Escanear de nuevo el mismo producto",
            trigger: ".o_form_view .o_data_row:has([name='quantity']:contains('1.00'))",
            run: () => scan("8400000099991"),
        },
        {
            content: "La cantidad pasa a 2 en la misma línea",
            trigger: ".o_form_view .o_data_row:has([name='quantity']:contains('2.00'))",
        },
        {
            content: "Guardar el traslado",
            trigger: ".o_form_button_save",
            run: "click",
        },
        {
            content: "El traslado queda guardado",
            trigger: ".o_form_status_indicator_buttons.invisible:not(:visible)",
        },
    ],
});
