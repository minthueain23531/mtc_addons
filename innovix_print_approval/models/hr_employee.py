from odoo import api, fields, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    innovix_report_approval_ids = fields.Many2many(
        'innovix.report.approval',  # Related model
        'innovix_report_approval_hr_employee_rel',  # Relation table
        'employee_id',  # Column for hr.employee
        'innovix_report_approval_id',  # Column for innovix.report.approval (Must match in both models)
        string="Approval Reports"
    )