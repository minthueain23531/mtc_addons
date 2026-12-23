from odoo import models,fields

class StockValuationLayer(models.Model):
    _inherit = 'stock.valuation.layer'

    date = fields.Date(string='Date', default=fields.Date.context_today)