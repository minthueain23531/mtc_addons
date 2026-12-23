# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.addons.payment_approval_matrix.matrix_checker import get_matrix_checker, get_matrix_sent, create_to_approve_matrix,get_approved_info
import inspect


class MaterialInquiry(models.Model):
    _inherit = 'material.inquiry'

    approval_status = fields.Char('Level Status', default='Draft', copy=False)
    show_approval_line = fields.One2many('show.approval', 'mi_id', string='Approval Lines', compute='compute_get_approval', store=True)

    @api.depends('state')
    def compute_get_approval(self):
        for rec in self:
            rec.show_approval_line = None
            create_to_approve_matrix(self, amount=0.0, currency_id=None, date=rec.date, method=inspect.currentframe().f_code.co_name)

    def action_submit(self):
        for rec in self:
            result = get_matrix_sent(self, amount=0.0, currency_id=None, date=rec.date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(MaterialInquiry, self).action_submit()

    def action_confirm(self):
        for rec in self:
            if 'Rejected' in rec.approval_status:
                raise ValidationError('Your Record is already Rejected. Please contact to the administrator.')
            result = get_matrix_checker(self, amount=0.0, currency_id=None, date=rec.date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(MaterialInquiry, self).action_confirm()

    def get_requester_job_name(self):
        if self.employee_id:
            return self.employee_id.sudo().job_id.name if self.employee_id.job_id else ''
        return ''

    def get_approval_users_info(self):
        approvals = get_approved_info(self).sudo()
        if approvals:
            app = approvals[0]

            user = app.create_uid.sudo()
            employee = user.employee_id.sudo() if user.employee_id else False
            job_name = employee.job_id.sudo().name if employee and employee.job_id else ''

            return [{
                'user_name': user.name,
                'job_id': job_name,
                'approved_date': app.write_date,
            }]

        return []

class ShowApproval(models.Model):
    _inherit = "show.approval"

    mi_id = fields.Many2one('material.inquiry', string="MI ID")
