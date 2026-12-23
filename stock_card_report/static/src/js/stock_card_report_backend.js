/** @odoo-module **/

import { Component, onWillStart, useRef, useEffect, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

export class StockCardReportBackend extends Component {
    static template = "stock_card_report.StockCardReportBackend";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.reportContainer = useRef("reportContainer");

        this.state = useState({
            html: "",
            isLoading: true,
        });

        const ctx = this.props.action.context || {};
        this.activeId = ctx.active_id || (this.props.action.params && this.props.action.params.active_id);
        this.model = ctx.active_model || "report.stock.card.report";
        this.odooContext = ctx;

        onWillStart(async () => {
            await this.loadHtml();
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
        try {
            const result = await this.orm.call(
                this.model,
                "get_html",
                [this.odooContext],
                { context: this.odooContext }
            );
            this.state.html = (result && result.html) || "";
        } catch (error) {
            console.error("Failed to load Stock Card HTML report", error);
        } finally {
            this.state.isLoading = false;
        }
    }

    async print() {
        if (!this.activeId) {
            return;
        }
        const action = await this.orm.call(
            this.model,
            "print_report",
            [[this.activeId], "qweb-pdf"],
            { context: this.odooContext }
        );
        return this.action.doAction(action);
    }

    async export() {
        if (!this.activeId) {
            return;
        }
        const action = await this.orm.call(
            this.model,
            "print_report",
            [[this.activeId], "xlsx"],
            { context: this.odooContext }
        );
        return this.action.doAction(action);
    }

    onContentClick(ev) {
        if (ev.target.closest(".o_stock_card_reports_print")) {
            ev.preventDefault();
            this.print();
        } else if (ev.target.closest(".o_stock_card_reports_export")) {
            ev.preventDefault();
            this.export();
        }
    }
}

// Register the backend action in the registry
registry.category("actions").add("stock_card_report_backend", StockCardReportBackend);
