# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.addons.payment_approval_matrix.matrix_checker import get_matrix_checker, create_to_approve_matrix
import inspect


class PurchaseRequest(models.Model):
    _inherit = 'purchase.request'

    approval_status = fields.Char('Approval Status', default='Draft', copy=False)
    show_approval_line = fields.One2many('show.approval', 'purchase_request_id', string='Approval Lines', compute='compute_get_approval', store=True)

    @api.depends('state')
    def compute_get_approval(self):
        for rec in self:
            rec.show_approval_line = None
            create_to_approve_matrix(self, amount=rec.grand_total, currency_id=self.env.company.currency_id, date=rec.date, method=inspect.currentframe().f_code.co_name)

    def action_approve(self):
        for rec in self:
            if 'Rejected' in rec.approval_status:
                raise ValidationError('Your Record is already Rejected. Please contact to the administrator.')
            result = get_matrix_checker(self, amount=rec.grand_total, currency_id=self.env.company.currency_id, date=rec.date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(PurchaseRequest, self).action_approve()


class ShowApproval(models.Model):
    _inherit = "show.approval"

    purchase_request_id = fields.Many2one('purchase.request', string="Purchase Request ID")
