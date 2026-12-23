/** @odoo-module **/

import {ReportAction} from "@web/webclient/actions/reports/report_action";
import {patch} from "@web/core/utils/patch";
import {loadBundle} from "@web/core/assets";


patch(ReportAction.prototype, {
    /**
     * Overriding the print method to ensure assets are loaded
     * specifically for the iframe's document before printing.
     */
        async print() {
        // Trigger printing of iframe content
        alert("💡 Tip: To see background colors, please enable 'Background graphics' in your print dialog settings.");
        this.iframe.el.contentWindow.print();
    },
});
