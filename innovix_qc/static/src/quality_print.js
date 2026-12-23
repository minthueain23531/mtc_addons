import {registry} from "@web/core/registry";
import {Component, useState, onWillStart} from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";


class QualityPrint extends Component {
    static template = "innovix_qc.QualityPrint";

    setup() {
        // Full action payload

        // ✅ Access context
        const ctx = this.props.action.context || {};
        this.action = useService("action");
        this.record = this.props.action.context || {};
        console.log("RECORDS===>", this.record)
        this.state = useState({
            record: {},
            datas: ctx,   // store in state if you want
        });
    }
    async executePdfAction(option) {
        console.log("Records===>", this.record)
        if (option === 'download') {
            await this.action.doActionButton({
                type: "object",
                resModel: 'quality.check',
                resId: null,
                context: {datas: this.record},
                name: "print_quality_report_template",
           });
        }
        return true;
    }
}



registry.category("actions").add("innovix_qc.QualityPrint", QualityPrint);
