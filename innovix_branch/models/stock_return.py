from odoo import fields, models, api


class StockReturn(models.Model):
    _inherit = 'stock.return'
    _description = 'Stock Return'

    branch_id = fields.Many2one('res.branch',string='Branch')
