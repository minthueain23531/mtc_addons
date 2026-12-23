from odoo import models,fields,api
from datetime import date, datetime,timedelta
from bs4 import BeautifulSoup



class Currency(models.Model):
    _inherit = 'res.currency'

    @api.model
    def _get_conversion_rate(self, from_currency, to_currency, company=None, date=None):
        rate = super()._get_conversion_rate(from_currency=from_currency, to_currency=to_currency, company=company, date=date)
        if from_currency == to_currency:
            return 1
        if self._context.get('ctx_rate'):
            if self._context['ctx_rate'] > 0.0:
                rate = self._context['ctx_rate']
        return rate