from odoo import models, fields, api

class StockPicking(models.Model):
    _inherit = 'stock.picking'

    stock_return_id = fields.Many2one('stock.return', string='Stock Return')
    stock_sale_return_id = fields.Many2one('stock.sale.return', string='Stock Sale Return')