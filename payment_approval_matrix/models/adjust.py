# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.addons.payment_approval_matrix.matrix_checker import get_matrix_checker, get_matrix_sent, create_to_approve_matrix
import inspect


class StockInventory(models.Model):
    _inherit = 'stock.inventory'

    approval_status = fields.Char('Approval Status', default='Draft', copy=False)
    show_approval_line = fields.One2many('show.approval', 'adjust_id', string='Approval Lines', compute='compute_get_approval', store=True)

    @api.depends('state')
    def compute_get_approval(self):
        for rec in self:
            rec.show_approval_line = None
            create_to_approve_matrix(self, amount=0.0, currency_id=None, date=rec.create_date, method=inspect.currentframe().f_code.co_name)

    def action_start(self):
        for rec in self:
            result = get_matrix_sent(self, amount=0.0, currency_id=None, date=rec.create_date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(StockInventory, self).action_start()

    def action_validate(self):
        for rec in self:
            if 'Rejected' in rec.approval_status:
                raise ValidationError('Your Record is already Rejected. Please contact to the administrator.')
            result = get_matrix_checker(self, amount=0.0, currency_id=None, date=rec.create_date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(StockInventory, self).action_validate()


class ShowApproval(models.Model):
    _inherit = "show.approval"

    adjust_id = fields.Many2one('stock.inventory', string="Adjust ID")
