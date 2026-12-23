/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { FormController } from "@web/views/form/form_controller";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { _t } from "@web/core/l10n/translation";

function showConfirmation(title, body) {
    return new Promise((resolve) => {
        this.dialogService.add(ConfirmationDialog, {
            title,
            body,
            confirm: () => resolve(true),
            cancel: () => resolve(false),
        });
    });
}

patch(FormController.prototype, {
    /**
     * Confirmation before saving
     */
    async saveButtonClicked(params = {}) {
        const confirmed = await showConfirmation.call(
            this,
            _t("Are you sure?"),
            _t("Do you really want to save changes?")
        );

        if (confirmed) {
            return super.saveButtonClicked(...arguments);
        }
//        return this.discard();
        this.env.services.notification.add(
            _t("Save cancelled — changes are still here."),
            { type: "info" }
        );
    },

    /**
     * Confirmation before leaving form (back, cancel, menu change)
     */
    async beforeLeave() {
        const record = this.model.root;
        if (record.dirty === true) {
            const confirmed = await showConfirmation.call(
                this,
                _t("Unsaved Changes"),
                _t("You have unsaved changes. Do you really want to leave?")
            );

            if (!confirmed) {
                return false; // block navigation
            }
        }
        return true; // allow navigation
    },
    beforeVisibilityChange() {}
});
