from odoo import models, fields

class AccountMove(models.Model):
    _inherit = 'account.move'

    stock_picking_id = fields.Many2one('stock.picking', string="Related Picking")