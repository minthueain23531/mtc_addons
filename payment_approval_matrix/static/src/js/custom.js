/** @odoo-module **/
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { usePopover } from "@web/core/popover/popover_hook";
import { Component } from "@odoo/owl";
export class ShowApprovalPopOver extends Component {
   setup() {
       this.actionService = useService("action");
   }
}
ShowApprovalPopOver.template = "payment_approval_matrix.ShowApprovalPopOver";
export class ShowApprovalWidget extends Component {
   setup() {
       this.popover = usePopover(this.constructor.components.Popover, { position: "top" });
       this.calcData = {};
   }
   showPopup(ev) {
       this.popover.open(ev.currentTarget, {
           record: this.props.record,
           calcData: this.calcData,
       });
   }
}
ShowApprovalWidget.components = { Popover: ShowApprovalPopOver };
ShowApprovalWidget.template = "payment_approval_matrix.ShowApproval";
export const ShowApprovalWidgetComponent = {
   component: ShowApprovalWidget,
};
registry.category("view_widgets").add("show_approval_widget", ShowApprovalWidgetComponent);
