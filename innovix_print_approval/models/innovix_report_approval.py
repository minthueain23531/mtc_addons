from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class InnovixApprovalReport(models.Model):
    _name = 'innovix.report.approval'
    _description = 'Innovix Approval Report'
    _inherit = ['innovix.approver.mixin', 'mail.activity.mixin', 'mail.thread']

    employee_ids = fields.Many2many(
        'hr.employee',  # Related model
        'innovix_report_approval_hr_employee_rel',  # Relation table (Same as above)
        'innovix_report_approval_id',  # Column for innovix.report.approval (Same as above)
        'employee_id',  # Column for hr.employee (Same as above)
        string="Employees"
    )

    report_ids = fields.Many2many('ir.actions.report', tracking=True, required=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('requested', 'Requested'),
        ('approved_1', 'Approved I'),
        ('approved_2', 'Approved II'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
        ('rejected', 'Rejected'),
    ], default='draft')
    request_count = fields.Integer(default=1, required=True, tracking=True)
    transaction_lines = fields.One2many('approval.report.transaction', 'report_approval_id', string="Lines")
    model_names = fields.Char(
        string='Model Names',
        compute='_compute_model_names',
        store=True,
    )

    @api.depends('report_ids', 'report_ids.model_id')
    def _compute_model_names(self):
        for record in self:
            models = record.report_ids.mapped('model_id.name')
            record.model_names = ', '.join(models)

    def action_requested(self):
        for rec in self:
            rec.state = 'requested'

    def action_approve_1(self):
        res = super(InnovixApprovalReport, self).action_approve_1()
        for rec in self:
            rec.state = 'approved_1'
        return res

    def action_approve_2(self):
        res = super(InnovixApprovalReport, self).action_approve_2()
        for rec in self:
            rec.state = 'approved_2'
        self.action_done()
        return res

    def action_done(self):
        for rec in self:
            rec.state = 'done'

    def action_cancel(self):
        for rec in self:
            rec.state = 'cancel'

    def action_rest_to_draft(self):
        for rec in self:
            rec.state = 'draft'

    def action_rejected(self):
        for rec in self:
            is_approver_1 = rec.env.user.employee_id in rec.approver_1_ids
            is_approver_2 = rec.env.user.employee_id in rec.env.company.approver_2_ids

            if (rec.state in ['requested', 'approved_1'] and not is_approver_1) or \
                    (rec.state == 'approved_2' and not is_approver_2):
                raise ValidationError("You are not authorized to reject this request.")

            rec.state = 'rejected'


class ApprovalReportTransaction(models.Model):
    _name = "approval.report.transaction"
    _description = "Approval Report Transaction"

    res_id = fields.Integer('RES ID')
    res_model = fields.Char('RES Model')
    count = fields.Integer('Count')
    report_approval_id = fields.Many2one('innovix.report.approval', string="Approval")

    @api.constrains('count')
    def set_history_count(self):
        if self.report_approval_id:
            body = _("Printed User: %s<br/>Printed Model: %s") % (
                        self.env.user.name,
                        self.res_model,
                    )
            body_2 = _("Printed User: %s<br/>Printed Count: %s") % (
                        self.env.user.name,
                        self.count,
                    )
            self.report_approval_id.message_post(body=body, body_is_html=True)
            self.env[self.res_model].browse(self.res_id).message_post(body=body_2, body_is_html=True)
