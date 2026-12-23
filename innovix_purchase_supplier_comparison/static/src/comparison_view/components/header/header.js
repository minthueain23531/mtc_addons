import {registry} from "@web/core/registry";

import {Component, onWillStart} from "@odoo/owl";

export class Header extends Component {
    static template = "innovix_purchase_supplier_comparison.Header";
    static components = {};
    static props={};

    setup() {
        this.companyService = this.env.services.company;
    }
}