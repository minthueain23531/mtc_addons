from odoo import models,fields
from odoo.exceptions import ValidationError
from odoo.addons.payment_approval_matrix.matrix_checker import get_matrix_checker
import inspect

class QcChecksGenerate(models.TransientModel):
    _inherit = 'quality.checks.generate'

    approval_status = fields.Char('Approval Status', default='Draft', copy=False)

    def action_approved(self):
        for rec in self:
            result = get_matrix_checker(self, amount=0.0, currency_id=None, date=rec.create_date, method=inspect.currentframe().f_code.co_name)
            if result:
                return result
        return super(QcChecksGenerate, self).action_approved()