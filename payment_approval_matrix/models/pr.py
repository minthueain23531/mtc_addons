# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.addons.payment_approval_matrix.matrix_checker import get_matrix_checker, get_matrix_sent, \
    create_to_approve_matrix, get_approved_info
import inspect


class PaymentRequest(models.Model):
    _inherit = 'payment.request'

    approval_status = fields.Char('Approval Status', default='Draft', copy=False)
    show_approval_line = fields.One2many('show.approval', 'payment_request_id', string='Approval Lines',
                                         compute='compute_get_approval', store=True)

    @api.depends('state')
    def compute_get_approval(self):
        for rec in self:
            rec.show_approval_line = None
            create_to_approve_matrix(self, amount=rec.amount_base_total, currency_id=rec.currency_id,
                                     date=rec.schedule_date, method=inspect.currentframe().f_code.co_name)

    def action_submit(self):
        for rec in self:
            result = get_matrix_sent(self, amount=rec.amount_base_total, currency_id=rec.currency_id,
                                     date=rec.schedule_date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(PaymentRequest, self).action_submit()

    def action_approve(self):
        for rec in self:
            if 'Rejected' in rec.approval_status:
                raise ValidationError('Your Record is already Rejected. Please contact to the administrator.')
            result = get_matrix_checker(self, amount=rec.amount_base_total, currency_id=rec.currency_id,
                                        date=rec.schedule_date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(PaymentRequest, self).action_approve()



class ShowApproval(models.Model):
    _inherit = "show.approval"

    payment_request_id = fields.Many2one('payment.request', string="Payment Request ID")
