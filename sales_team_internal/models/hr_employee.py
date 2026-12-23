from odoo import models, fields

class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    crm_team_ids = fields.Many2many(
        'crm.team',
        'crm_team_hr_employee_rel',
        'employee_id',
        'team_id',
        string="Sales Teams",
        help="Sales Teams to which this employee belongs."
    )
