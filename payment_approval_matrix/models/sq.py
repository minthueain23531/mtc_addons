# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.addons.payment_approval_matrix.matrix_checker import get_matrix_checker, create_to_approve_matrix
import inspect


class SaleQuotation(models.Model):
    _inherit = 'sale.order'

    approval_status = fields.Char('Level Status', default='Draft', copy=False)
    show_approval_line = fields.One2many('show.approval', 'so_id', string='Approval Lines', compute='compute_get_approval', store=True)

    @api.depends('state')
    def compute_get_approval(self):
        for rec in self:
            rec.show_approval_line = None
            create_to_approve_matrix(self, amount=rec.amount_total, currency_id=rec.currency_id, date=rec.date_order, method=inspect.currentframe().f_code.co_name)

    def action_quotation_approve(self):
        for rec in self:
            if 'Rejected' in rec.approval_status:
                raise ValidationError('Your Record is already Rejected. Please contact to the administrator.')
            result = get_matrix_checker(self, amount=rec.amount_total, currency_id=rec.currency_id, date=rec.date_order, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(SaleQuotation, self).action_quotation_approve()

    def action_approve_sale_order(self):
        for rec in self:
            if 'Rejected' in rec.approval_status:
                raise ValidationError('Your Record is already Rejected. Please contact to the administrator.')
            result = get_matrix_checker(self, amount=rec.amount_total, currency_id=rec.currency_id, date=rec.date_order, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(SaleQuotation, self).action_approve_sale_order()


class ShowApproval(models.Model):
    _inherit = "show.approval"

    so_id = fields.Many2one('sale.order', string="SO ID")

