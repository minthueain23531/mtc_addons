# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.addons.payment_approval_matrix.matrix_checker import get_matrix_checker, create_to_approve_matrix
import inspect


class PackingList(models.Model):
    _inherit = 'packing.lists'

    approval_status = fields.Char('Approval Status', default='Draft', copy=False)
    show_approval_line = fields.One2many('show.approval', 'packing_list_id', string='Approval Lines', compute='compute_get_approval', store=True)

    def action_draft(self):
        res = super().action_draft()

        for rec in self:
            rec.approval_status = 'Draft'

            approvals = self.env['payment.approval'].search([
                ('model', '=', 'packing.lists'),
                ('res_id', '=', rec.id)
            ])
            approvals.unlink()

        return res

    @api.depends('state')
    def compute_get_approval(self):
        for rec in self:
            rec.show_approval_line = None
            create_to_approve_matrix(self, amount=0.0, currency_id=None, date=rec.schedule_date, method=inspect.currentframe().f_code.co_name)

    def action_confirm(self):
        for rec in self:
            rec.packing_lists_line_ids.check_lot()
            if 'Rejected' in rec.approval_status:
                raise ValidationError('Your Record is already Rejected. Please contact to the administrator.')
            result = get_matrix_checker(self, amount=0.0, currency_id=None, date=rec.schedule_date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(PackingList, self).action_confirm()


class ShowApproval(models.Model):
    _inherit = "show.approval"

    packing_list_id = fields.Many2one('packing.lists', string="Packing ID")
