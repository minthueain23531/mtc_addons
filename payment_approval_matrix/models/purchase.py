# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.addons.payment_approval_matrix.matrix_checker import get_matrix_checker, create_to_approve_matrix
import inspect


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    approval_status = fields.Char('Approval Status', default='Draft', copy=False)
    show_approval_line = fields.One2many('show.approval', 'po_id', string='Approval Lines', compute='compute_get_approval', store=True)

    @api.depends('state')
    def compute_get_approval(self):
        for rec in self:
            rec.show_approval_line = None
            create_to_approve_matrix(self, amount=rec.amount_total, currency_id=rec.currency_id, date=rec.date_order, method=inspect.currentframe().f_code.co_name)

    # def action_approve_purchase(self):
    #     for rec in self:
    #         if 'Rejected' in rec.approval_status:
    #             raise ValidationError('Your Record is already Rejected. Please contact to the administrator.')
    #         if not self._context.get('rollback') and rec.approval_status != 'Done':
    #             val = {
    #                 'amount': rec.amount_total,
    #                 'currency_id': rec.currency_id,
    #                 'date': rec.date_order,
    #                 'model': self._name,
    #                 'method': 'action_approve_purchase',
    #                 'res_id': rec.id,
    #                 'mode': 'request',
    #             }
    #             res = self.env['payment.approval.matrix'].check(val)
    #             if res:
    #                 if res.get('result') and res.get('result') == 'fail':
    #                     raise ValidationError(res['msg'])
    #                 else:
    #                     return res
    #     return super(PurchaseOrder, self).action_approve_purchase()

    def button_confirm(self):
        for rec in self:
            if 'Rejected' in rec.approval_status:
                raise ValidationError('Your Record is already Rejected. Please contact to the administrator.')
            result = get_matrix_checker(self, amount=rec.amount_total, currency_id=rec.currency_id, date=rec.date_order, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(PurchaseOrder, self).button_confirm()


class ShowApproval(models.Model):
    _inherit = "show.approval"

    po_id = fields.Many2one('purchase.order', string="PO ID")
