# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
from odoo.addons.payment_approval_matrix.matrix_checker import get_matrix_checker
import inspect


class MaterialUsage(models.Model):
    _name = 'material.usage'
    _inherit = ['material.usage', 'mail.thread']

    approval_status = fields.Char('Approval Status', default='Draft', copy=False)

    def action_confirm(self):
        for rec in self:
            for line in rec.material_lines:
                if not line.account_id or not line.analytic_account_id:
                    raise UserError(
                        _('Account and Analytic Account are required for all lines.')
                    )
            if 'Rejected' in rec.approval_status:
                raise ValidationError('Your Record is already Rejected. Please contact to the administrator.')
            result = get_matrix_checker(self, amount=0.0, currency_id=None, date=rec.scheduled_date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(MaterialUsage, self).action_confirm()
