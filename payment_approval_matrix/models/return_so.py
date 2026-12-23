# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.addons.payment_approval_matrix.matrix_checker import get_matrix_checker, create_to_approve_matrix
import inspect


class StockSaleReturn(models.Model):
    _inherit = 'stock.sale.return'

    approval_status = fields.Char('Approval Status', default='Draft', copy=False)
    show_approval_line = fields.One2many('show.approval', 'stock_sale_return_id', string='Approval Lines', compute='compute_get_approval', store=True)

    @api.depends('state')
    def compute_get_approval(self):
        for rec in self:
            rec.show_approval_line = None
            create_to_approve_matrix(self, amount=0.0, currency_id=None, date=fields.Date.today(), method=inspect.currentframe().f_code.co_name)

    def action_approve(self):
        for rec in self:
            if 'Rejected' in rec.approval_status:
                raise ValidationError('Your Record is already Rejected. Please contact to the administrator.')
            result = get_matrix_checker(self, amount=0.0, currency_id=None, date=fields.Date.today(), method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(StockSaleReturn, self).action_approve()


class ShowApproval(models.Model):
    _inherit = "show.approval"

    stock_sale_return_id = fields.Many2one('stock.sale.return', string="Return SO ID")

