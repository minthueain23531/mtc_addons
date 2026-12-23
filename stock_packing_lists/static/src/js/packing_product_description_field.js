/** @odoo-module **/

import { Component, useState, xml } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { Many2OneField } from "@web/views/fields/many2one/many2one_field";

class PackingProductDescriptionField extends Component {
    static components = { Many2OneField };
    static props = Many2OneField.props;
    static template = xml`
        <div class="o_packing_product_description">
            <div class="d-flex align-items-center">
                <div class="flex-grow-1">
                    <Many2OneField t-props="props" />
                </div>
                <button t-if="props.record.data.packing_list_state !== 'done'"
                        type="button"
                        class="btn btn-link p-0 ms-1"
                        title="Click or press enter to add a description"
                        aria-label="Add a description"
                        t-on-click="toggleDescription"
                        t-on-keydown="onDescriptionKeydown">
                    <i class="fa fa-bars" />
                </button>
            </div>
            <div t-if="!state.open and props.record.data.name"
                 class="o_packing_product_description_text fst-italic text-warning text-wrap">
                <t t-esc="props.record.data.name" />
            </div>
            <textarea t-if="state.open"
                      class="o_input d-print-none border-0 fst-italic text-warning"
                      placeholder="Enter a description..."
                      rows="1"
                      t-att-value="props.record.data.name || ''"
                      t-on-change="updateDescription" />
        </div>`;

    setup() {
        this.state = useState({ open: false });
    }

    toggleDescription() {
        this.state.open = !this.state.open;
    }

    onDescriptionKeydown(event) {
        if (event.key === "Enter") {
            event.preventDefault();
            this.state.open = true;
        }
    }

    async updateDescription(event) {
        await this.props.record.update({ name: event.target.value });
    }
}

registry.category("fields").add("packing_product_description", {
    component: PackingProductDescriptionField,
    supportedTypes: ["many2one"],
});
