from odoo import api, fields, models

class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    innovix_dynamic_approval_line_ids = fields.Many2many('innovix.dynamic.approval.line','innovix_dynamic_approval_employees_rel','employee_id','innovix_dynamic_approval_line_id',readonly=True)