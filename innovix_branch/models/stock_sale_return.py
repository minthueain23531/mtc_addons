from odoo import fields, models, api


class StockSaleReturn(models.Model):
    _inherit = 'stock.sale.return'
    _description = 'Stock Sale Return'

    branch_id = fields.Many2one('res.branch',string='Branch')
