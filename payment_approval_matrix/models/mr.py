# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.addons.payment_approval_matrix.matrix_checker import get_matrix_checker, get_matrix_sent, create_to_approve_matrix,get_approved_info
import inspect


class MR(models.Model):
    _inherit = 'material.requisition'

    approval_status = fields.Char('Level Status', default='Draft', copy=False)
    show_approval_line = fields.One2many('show.approval', 'mr_id', string='Approval Lines', compute='compute_get_approval', store=True)

    @api.depends('state')
    def compute_get_approval(self):
        for rec in self:
            rec.show_approval_line = None
            create_to_approve_matrix(self, amount=0.0, currency_id=None, date=rec.schedule_date, method=inspect.currentframe().f_code.co_name)

    def action_submit(self):
        for rec in self:
            result = get_matrix_sent(self, amount=0.0, currency_id=None, date=rec.schedule_date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(MR, self).action_submit()

    def action_approve(self):
        for rec in self:
            if 'Rejected' in rec.approval_status:
                raise ValidationError('Your Record is already Rejected. Please contact to the administrator.')
            result = get_matrix_checker(self, amount=0.0, currency_id=None, date=rec.schedule_date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(MR, self).action_approve()

    def get_requester_job_name(self):
        if self.employee_id:
            return self.employee_id.sudo().job_id.name if self.employee_id.job_id else ''
        return ''

    def get_approval_users_info(self):
        """
        Returns level-1 approver name only
        """
        approvals = get_approved_info(self).sudo()
        level_1 = approvals.filtered(lambda a: a.level == 1)

        if level_1:
            user = level_1[0].create_uid
            if user:
                return user.name or ''

        return ''


class ShowApproval(models.Model):
    _inherit = "show.approval"

    mr_id = fields.Many2one('material.requisition', string="MR ID")
