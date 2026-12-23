                                                                  # -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.addons.payment_approval_matrix.matrix_checker import get_matrix_checker, get_matrix_sent
import inspect


class ResPartner(models.Model):
    _inherit = 'res.partner'

    approval_status = fields.Char('Approval Status', default='Draft', copy=False)

    def action_validate(self):
        for rec in self:
            result = get_matrix_sent(self, amount=0.0, currency_id=None, date=rec.create_date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(ResPartner, self).action_validate()

    def action_approve(self):
        for rec in self:
            if 'Rejected' in rec.approval_status:
                raise ValidationError('Your Record is already Rejected. Please contact to the administrator.')
            result = get_matrix_checker(self, amount=0.0, currency_id=None, date=rec.create_date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(ResPartner, self).action_approve()
