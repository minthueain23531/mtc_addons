from odoo.exceptions import UserError, ValidationError
from odoo import models, fields, api, _


class ExpenseSheet(models.Model):
    _inherit = "hr.expense"

    department_id = fields.Many2one(
        "hr.department",
        string="Department",
        related="sheet_id.department_id",
        store=True,
        readonly=True,
    )