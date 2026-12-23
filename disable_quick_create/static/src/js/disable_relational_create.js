/** @odoo-module **/

/* =====================================================
   MANY2ONE
===================================================== */

import { Many2OneField } from "@web/views/fields/many2one/many2one_field";
import { registry } from "@web/core/registry";

/**
 * Fungsi helper untuk disable semua create
 */
function disableCreateProps(props) {
    if ('canCreateEdit' in props) props.canCreateEdit = false;
    if ('canQuickCreate' in props) props.canQuickCreate = false;
    if ('canCreate' in props) props.canCreate = false;
    return props;
}

if (Many2OneField?.prototype?.computeActiveActions) {
    const originalM2O =
        Many2OneField.prototype.computeActiveActions;

    Many2OneField.prototype.computeActiveActions = function (props) {
        // 🔥 Disable BEFORE original logic
        if (props) {
            props.canQuickCreate = false;
            props.canCreateEdit = false;
            props.canCreate = false;
        }

        originalM2O.call(this, props);

        // 🔥 Disable AFTER (UI state)
        if (this.state?.activeActions) {
            this.state.activeActions.create = false;
            this.state.activeActions.createEdit = false;
        }
    };
}

/**
 * Patch Many2many
 */
const many2manyField = registry.category("fields").get("many2many_tags");
if (many2manyField) {
    const OriginalComponent = many2manyField.component;
    const originalSetup = OriginalComponent.prototype.setup;

    OriginalComponent.prototype.setup = function(...args) {
        disableCreateProps(this.props);
        return originalSetup.apply(this, args);
    };
}

/**
 * Patch Many2many editable (color / tag editable)
 */
const many2manyEditableField = registry.category("fields").get("form.many2many_tags");
if (many2manyEditableField) {
    const OriginalComponent = many2manyEditableField.component;
    const originalSetup = OriginalComponent.prototype.setup;

    OriginalComponent.prototype.setup = function(...args) {
        disableCreateProps(this.props);
        return originalSetup.apply(this, args);
    };
}
