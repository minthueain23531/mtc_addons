from odoo import models,fields,api
from datetime import date, datetime,timedelta
from bs4 import BeautifulSoup



class AccountMove(models.Model):
    _inherit = 'account.move'

    exchange_rate = fields.Float(compute='_compute_exchange_rate', string='Exchange Rate', store=True, precompute=True, readonly=False, copy=False,
                                 digits=0, help="Currency rate from company currency to document currency.",)

    @api.depends('exchange_rate')
    def _compute_invoice_currency_rate(self):
        res = super()._compute_invoice_currency_rate()
        for rec in self:
            if rec.exchange_rate > 0.0:
                rec.invoice_currency_rate = 1.0 / rec.exchange_rate
        return res

    @api.depends('currency_id', 'invoice_date', 'invoice_currency_rate')
    def _compute_exchange_rate(self):
        for rec in self:
            if rec.company_currency_id == rec.currency_id:
                rec.exchange_rate = 1
            else:
                # rec.exchange_rate = rec.currency_id._convert(1, rec.company_currency_id, rec.company_id,
                #                                               rec.invoice_date or date.today())
                if rec.invoice_currency_rate > 0.0:
                    rec.exchange_rate = 1.0 / rec.invoice_currency_rate
                else:
                    rec.exchange_rate = rec.currency_id._convert(1, rec.company_currency_id, rec.company_id,
                                                                 rec.invoice_date or date.today())
