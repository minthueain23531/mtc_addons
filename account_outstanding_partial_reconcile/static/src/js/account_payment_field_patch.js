/** @odoo-module **/

import { AccountPaymentField } from "@account/components/account_payment_field/account_payment_field";
import { patch } from "@web/core/utils/patch";

patch(AccountPaymentField.prototype, {
    async assignOutstandingCredit(moveId, id) {
        const action = await this.orm.call(
            this.props.record.resModel,
            "action_open_outstanding_partial_reconcile_wizard",
            [moveId, id],
            {}
        );
        if (action) {
            await this.action.doAction(action, {
                onClose: async () => {
                    await this.props.record.model.root.load();
                },
            });
        } else {
            await this.props.record.model.root.load();
        }
    },
});
