from odoo import fields, models, api


class HrExpense(models.Model):
    _inherit = 'hr.expense'
    _description = 'Hr Expense'

    branch_id = fields.Many2one('res.branch',string='Branch')
