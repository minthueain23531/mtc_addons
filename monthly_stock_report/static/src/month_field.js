/** @odoo-module **/

import { Component } from "@odoo/owl";
import { useDateTimePicker } from "@web/core/datetime/datetime_hook";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

class MonthlyStockReportMonthField extends Component {
    static template = "monthly_stock_report.MonthField";
    static props = { ...standardFieldProps };

    setup() {
        const thisField = this;
        const picker = useDateTimePicker({
            target: "month-button",
            get pickerProps() {
                return {
                    value: thisField.value,
                    type: "date",
                    minPrecision: "months",
                    maxPrecision: "years",
                };
            },
            onApply: (value) => this.props.record.update({
                [this.props.name]: value && value.startOf("month"),
            }),
        });
        this.openPicker = () => picker.open(0);
    }

    get value() {
        return this.props.record.data[this.props.name];
    }

    get label() {
        return this.value ? this.value.toLocaleString({ month: "long", year: "numeric" }) : "";
    }
}

registry.category("fields").add("monthly_stock_report_month", {
    component: MonthlyStockReportMonthField,
    supportedTypes: ["date"],
});
