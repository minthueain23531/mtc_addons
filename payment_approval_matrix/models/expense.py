# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.addons.payment_approval_matrix.matrix_checker import get_matrix_checker, get_matrix_sent, create_to_approve_matrix
import inspect


class ExpenseSheet(models.Model):
    _inherit = 'hr.expense.sheet'

    approval_status = fields.Char('Approval Status', default='Draft', copy=False)
    show_approval_line = fields.One2many('show.approval', 'expense_id', string='Approval Lines', compute='compute_get_approval', store=True)

    @api.depends('state')
    def compute_get_approval(self):
        for rec in self:
            rec.show_approval_line = None
            create_to_approve_matrix(self, amount=rec.total_amount, currency_id=rec.currency_id, date=rec.accounting_date, method=inspect.currentframe().f_code.co_name)

    def action_submit_sheet(self):
        for rec in self:
            result = get_matrix_sent(self, amount=rec.total_amount, currency_id=rec.currency_id, date=rec.accounting_date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(ExpenseSheet, self).action_submit_sheet()

    def action_approve_expense_sheets(self):
        for rec in self:
            if 'Rejected' in rec.approval_status:
                raise ValidationError('Your Record is already Rejected. Please contact to the administrator.')
            result = get_matrix_checker(self, amount=rec.total_amount, currency_id=rec.currency_id, date=rec.accounting_date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(ExpenseSheet, self).action_approve_expense_sheets()


class ShowApproval(models.Model):
    _inherit = "show.approval"

    expense_id = fields.Many2one('hr.expense.sheet', string="Expense ID")
