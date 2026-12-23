import {registry} from "@web/core/registry";
import {Component, useState, onWillStart} from "@odoo/owl";

class QualityStatus extends Component {
    static template = "innovix_qc.QualityStatus";

    setup() {
        // Full action payload

        // ✅ Access context
        const ctx = this.props.action.context.datas || {};
        this.ormService = this.env.services.orm;

        this.state = useState({
            record: {},
            datas: ctx,   // store in state if you want
        });
    }
    async generateChecks(row) {
        let result =await this.ormService.call('quality.check', "generate_quality_checks", [null, row]);
        if (result.success){
            this.removeRow(row.id);
            this.env.services.notification.add(result.msg, { type: "success" });
        }else{
            this.env.services.notification.add(result.msg, { type: "danger" });
        }

    }

    removeRow(match_id) {
        this.state.datas = this.state.datas.filter(row => row.id !== match_id);
        this.render();
    }
}

registry.category("actions").add("innovix_qc.QualityStatus", QualityStatus);
