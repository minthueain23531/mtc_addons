import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";
import { useState } from "@odoo/owl";
import { AccountReportFilters } from "@account_reports/components/account_report/filters/filters";

patch(AccountReportFilters.prototype, {
    setup() {
        super.setup();
        // Initialize with order_type_ids from controller options or empty array
        this.orderTypeState = useState({
            selected: this.controller.options.order_type_ids || [],
        });

        // Ensure available_order_types exists
        if (!this.controller.options.available_order_types) {
            this.controller.options.available_order_types = [];
        }
    },

    get hasOrderTypeFilter() {
        return 'order_type' in this.controller.options;
    },

    get selectedOrderTypeName() {
        if (!this.orderTypeState.selected.length) {
            return _t("All Order Types");
        }

        if (this.orderTypeState.selected.length === 1) {
            const orderType = this.controller.options.available_order_types.find(
                ot => ot.id === this.orderTypeState.selected[0]
            );
            return orderType ? orderType.display_name || orderType.name : _t("Selected");
        }
        return _t("%s selected", this.orderTypeState.selected.length);
    },

    onOrderTypeSelected(records) {
        this.orderTypeState.selected = records.map(r => r.resId);
        this._setFilterValue('order_type_ids', this.orderTypeState.selected);
        this.controller.update({ order_type_ids: this.orderTypeState.selected });
    },

    getMultiRecordSelectorProps(modelName, fieldName) {
        return {
            resModel: modelName,
            update: (resIds) => {
                this.orderTypeState.selected = resIds;
                this._setFilterValue(fieldName, resIds);
                this.controller.update({ [fieldName]: resIds });
            },
            domain: [], // Add domain if needed (e.g., [('active', '=', true)])
            context: {}, // Add context if needed
            value: this.orderTypeState.selected,
        };
    },
});