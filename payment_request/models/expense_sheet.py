from odoo.exceptions import UserError, ValidationError
from odoo import models, fields, api, _


class ExpenseSheet(models.Model):
    _inherit = "hr.expense.sheet"

    payment_request_id = fields.Many2one('payment.request', string="Payment Request")
    is_payment_request = fields.Boolean(
        string='Is Payment Request',
        compute='_compute_is_payment_request',
        store=False
    )

    def _compute_is_payment_request(self):
        for rec in self:
            rec.is_payment_request = bool(rec.payment_request_id)

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        self._compute_is_payment_request()

    def action_reset_expense_sheets(self):
        for rec in self:
            have_move_id = self.env['account.move'].search([
                ('expense_sheet_id', '=', rec.id)
            ], limit=1)
            if have_move_id:
                raise ValidationError(
                    _('Not allowed to reset to draft. This expense is already linked to a journal entry.')
                )
        return super(ExpenseSheet, self).action_reset_expense_sheets()

    def action_approve_expense_sheets(self):
        """Override approval to ensure branch_id is carried"""
        res = super().action_approve_expense_sheets()

        for sheet in self:
            if sheet.branch_id and sheet.account_move_ids:
                for move in sheet.account_move_ids:
                    if not move.res_branch_id:
                        move.write({'res_branch_id': sheet.branch_id.id})

                    # Also update move lines
                    move.line_ids.filtered(lambda l: not l.res_branch_id).write({
                        'res_branch_id': sheet.branch_id.id
                    })

        return res

    # @api.constrains('state', 'payment_request_id')
    # def check_required_value(self):
    #     for rec in self:
    #         if not rec.payment_request_id:
    #             raise ValidationError('Can not Create Record Without Payment Request.')
