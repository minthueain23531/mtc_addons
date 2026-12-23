from odoo import api, fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    approver_1_ids = fields.Many2many('hr.employee', 'rel_hr_approver_1', 'employee_id', 'approver_id', string="Approver I")
    approver_2_ids = fields.Many2many('hr.employee', 'rel_hr_approver_2', 'employee_id', 'approver_id', string="Approver II")
    approver_3_ids = fields.Many2many('hr.employee', 'rel_hr_approver_3', 'employee_id', 'approver_id', string="Approver III")
    approver_4_ids = fields.Many2many('hr.employee', 'rel_hr_approver_4', 'employee_id', 'approver_id', string="Approver IV")
    approver_5_ids = fields.Many2many('hr.employee', 'rel_hr_approver_5', 'employee_id', 'approver_id', string="Approver V")
    approver_6_ids = fields.Many2many('hr.employee', 'rel_hr_approver_6', 'employee_id', 'approver_id', string="Approver VI")
