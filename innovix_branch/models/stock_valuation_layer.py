from odoo import models, fields

class StockValuationLayer(models.Model):
    _inherit = 'stock.valuation.layer'

    res_branch_id = fields.Many2one('res.branch', string='Branch')
