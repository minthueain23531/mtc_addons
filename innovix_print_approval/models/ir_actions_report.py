from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class IrActionsReport(models.Model):
    _inherit = 'ir.actions.report'

    @api.model
    def _render_qweb_html(self, report_ref, docids, data=None):
        res = super()._render_qweb_html(report_ref, docids, data)
        report = self._get_report(report_ref)
        if report:
            permission_ids = self.env.user.employee_id.innovix_report_approval_ids.filtered(
                lambda x: report.id in x.report_ids.ids and x.request_count > 0
            )
            if permission_ids:
                permission_id = permission_ids[0]
                check_1_ids = permission_id.transaction_lines.filtered(
                    lambda x: x.res_id in docids
                )
                if not check_1_ids:
                    self.env['approval.report.transaction'].sudo().create({'res_id': docids[0], 'res_model': report.model, 'count': permission_id.request_count-1, 'report_approval_id': permission_id.id})
                else:
                    check_2_ids = check_1_ids.filtered(
                        lambda x: x.count > 0
                    )
                    if not check_2_ids:
                        raise ValidationError(_("Reached Limit Count."))
                    check_2_ids[0].count -= 1
                    # body = _("Printed User: %s<br/>Printed Count: %s") % (
                    #     self.env.user.name,
                    #     check_2_ids[0].count,
                    # )
                    # self.env[report.model].browse(docids).message_post(body=body, body_is_html=True)
        return res

    # @api.model
    # def _get_report_from_name(self, report_name):
    #     report = super()._get_report_from_name(report_name)
    #     # report_permissions = self.env.user.employee_id.innovix_report_approval_ids.filtered(
    #     #     lambda x: report.id in x.report_ids.ids and x.request_count > 0
    #     # )
    #     # # if report_permissions.transaction_lines.filtered(
    #     # #     lambda x: report.id in x.report_ids.ids and x.request_count > 0
    #     # # )
    #     # if not report_permissions:
    #     #     raise ValidationError(_("You have no remaining permissions for this report."))
    #     # # Deduct one from the first available permission record
    #     # report_permissions[0].request_count -= 1
    #     return report
