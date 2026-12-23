from odoo import models, fields, api, _


class AccountPaymentRegister(models.TransientModel):
    _inherit = "account.payment.register"

    exchange_rate = fields.Float()

    @api.onchange('currency_id', 'payment_date')
    def _set_exchange_rate(self):
        for rec in self:
            if rec.company_currency_id == self.currency_id:
                rec.exchange_rate = 1
            else:
                rec.exchange_rate = self.currency_id._convert(1, rec.company_currency_id, rec.company_id, rec.payment_date)


    def _create_payment_vals_from_wizard(self, batch_result=None):
        res = super()._create_payment_vals_from_wizard(batch_result=batch_result)
        res.update({
            'exchange_rate': self.exchange_rate,
        })
        return res