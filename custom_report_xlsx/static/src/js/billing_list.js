/** @odoo-module **/

import { Component, onWillStart, useRef, useEffect, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

export class BillingListReportBackend extends Component {
    static template = "custom_report_xlsx.BillingListReportBackend";

    setup() {
        this.orm = useService("orm");
        this.reportContainer = useRef("reportContainer");

        this.state = useState({
            html: "",
            isLoading: true,
        });

        const action = this.props.action || {};
        const ctx = action.context || {};
        const params = action.params || {};
        this.activeId = Number(
            ctx.active_id ||
            (ctx.active_ids && ctx.active_ids[0]) ||
            params.active_id ||
            params.id ||
            action.res_id ||
            0
        ) || false;
        this.model = ctx.active_model || "billing.list.report";
        this.odooContext = ctx;

        // Use an arrow function to ensure `this` stays bound to the component instance
        onWillStart(async () => {
            if (params.download) {
                await this.export();
                this.state.isLoading = false;
            } else {
                await this.loadHtml();
            }
        });

        useEffect(
            () => {
                if (this.reportContainer.el && this.state.html) {
                    this.reportContainer.el.innerHTML = this.state.html;
                }
            },
            () => [this.state.html, this.state.isLoading]
        );
    }

    async loadHtml() {
        this.state.isLoading = true;
        if (!this.activeId) {
            this.state.html = "";
            this.state.isLoading = false;
            return;
        }
        const result = await this.orm.call(
            this.model,
            "get_html",
            [{ active_id: this.activeId, model: this.model }],
            { context: this.odooContext }
        );
        this.state.html = result.html || "";
        this.state.isLoading = false;
    }

    async export() {
        if (!this.activeId) {
            throw new Error("Cannot export the Billing List: the report wizard ID is missing.");
        }
        const content = await this.orm.call(
            this.model,
            "get_xlsx_data",
            [],
            { context: { ...this.odooContext, active_id: this.activeId } }
        );
        const binary = window.atob(content);
        const bytes = new Uint8Array(binary.length);
        for (let index = 0; index < binary.length; index++) {
            bytes[index] = binary.charCodeAt(index);
        }
        const url = URL.createObjectURL(
            new Blob([bytes], {
                type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            })
        );
        const link = document.createElement("a");
        link.href = url;
        link.download = "Billing List Report.xlsx";
        document.body.appendChild(link);
        link.click();
        link.remove();
        URL.revokeObjectURL(url);
    }
}

registry.category("actions").add("billing_lists_report_backend", BillingListReportBackend);
