# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.addons.payment_approval_matrix.matrix_checker import get_matrix_checker
import inspect


class AccountMove(models.Model):
    _inherit = 'account.move'

    approval_status = fields.Char('Approval Status', default='Draft', copy=False)

    def button_draft(self):
        res = super().button_draft()

        for rec in self:
            rec.approval_status = 'Draft'

            approvals = self.env['payment.approval'].search([
                ('model', '=', 'account.move'),
                ('res_id', '=', rec.id)
            ])
            approvals.unlink()

        return res

    # def action_entry_request(self):
    #     for rec in self:
    #         if rec.move_type in ['in_invoice']:
    #             if not rec.invoice_date:
    #                 raise ValidationError('Required Bill Date')
    #             val = {
    #                 'amount': rec.amount_total,
    #                 'currency_id': rec.currency_id,
    #                 'date': rec.invoice_date,
    #                 'model': 'account.move',
    #                 'method': 'action_post',
    #                 'res_id': rec.id,
    #                 'mode': 'only_status',
    #             }
    #             status = self.env['payment.approval.matrix'].check(val)
    #             if status.get('approval_id'):
    #                 status['approval_id'].send_to_approval_mail(rec.id, rec.move_type)
    #
    #     return super(AccountMove, self).action_entry_request()

    def action_post(self):
        for rec in self:
            if not rec.invoice_date and rec.move_type in ['in_invoice', 'in_refund']:
                raise ValidationError('Required Bill Date')
            result = get_matrix_checker(self, amount=rec.amount_total, currency_id=rec.currency_id, date=rec.invoice_date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(AccountMove, self).action_post()
