from odoo import models, fields, api, _
from datetime import date, datetime,timedelta

class AccountPaymentRegister(models.TransientModel):
    _inherit = "account.payment.register"

    res_branch_id = fields.Many2one('res.branch',string='Branch')

    # def _create_payments(self):
    #     """Override to set branch on created payments"""
    #     payments = super()._create_payments()
    #     if self.res_branch_id:
    #         payments.write({'res_branch_id': self.res_branch_id.id})
    #     return payments

    def _create_payment_vals_from_wizard(self, batch_result=None):
        res = super()._create_payment_vals_from_wizard(batch_result=batch_result)
        res.update({
            'res_branch_id': self.res_branch_id.id,
        })
        return res


class AccountPayment(models.Model):
    _inherit = "account.payment"

    res_branch_id = fields.Many2one('res.branch',string='Branch')


