/** @odoo-module **/

import { Chatter } from "@mail/chatter/web_portal/chatter";
import { patch } from "@web/core/utils/patch";

patch(Chatter.prototype, {
    onClickAuditLog() {
        const resId = this.props.threadId;
        const resModel = this.props.threadModel;
        this.env.services.orm.call(
            "auditlog.log",
            "action_open_audit_log_view",
            [[], resModel, resId],
        ).then((action) => {
            this.env.services.action.doAction(action);
        });
    }
});