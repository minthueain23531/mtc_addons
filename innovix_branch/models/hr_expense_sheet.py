from odoo import fields, models, api


class HrExpenseSheet(models.Model):
    _inherit = 'hr.expense.sheet'
    _description = 'Hr Expense Sheet'

    branch_id = fields.Many2one('res.branch',string='Branch')
