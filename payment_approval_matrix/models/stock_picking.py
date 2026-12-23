# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.addons.payment_approval_matrix.matrix_checker import get_matrix_checker, create_to_approve_matrix
import inspect


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    approval_status = fields.Char('Level Status', default='Draft', copy=False)
    show_approval_line = fields.One2many('show.approval', 'picking_id', string='Approval Lines',
                                         compute='compute_get_approval', store=True)

    @api.depends('state')
    def compute_get_approval(self):
        for rec in self:
            rec.show_approval_line = None
            create_to_approve_matrix(self, amount=0.0, currency_id=None,
                                     date=rec.scheduled_date, method=inspect.currentframe().f_code.co_name)

    def button_validate(self):
        for rec in self:
            if 'Rejected' in rec.approval_status:
                raise ValidationError('Your Record is already Rejected. Please contact to the administrator.')
            result = get_matrix_checker(self, amount=0.0, currency_id=None, date=rec.scheduled_date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(StockPicking, self).button_validate()

    # def action_tc_approve(self):
    #     for rec in self:
    #         if 'Rejected' in rec.approval_status:
    #             raise ValidationError('Your Record is already Rejected. Please contact to the administrator.')
    #         result = get_matrix_checker(self, amount=0.0, currency_id=None, date=rec.scheduled_date, method=inspect.currentframe().f_code.co_name)
    #         if result:
    #             return result
    #     return super(StockPicking, self).action_tc_approve()


class ShowApproval(models.Model):
    _inherit = "show.approval"

    picking_id = fields.Many2one('stock.picking', string="Picking ID")