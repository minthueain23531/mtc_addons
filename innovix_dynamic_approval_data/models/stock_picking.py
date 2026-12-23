from odoo import api, fields, models


class StockPicking(models.Model):
    _name = 'stock.picking'
    _inherit = ['innovix.dynamic.approval.mixin','stock.picking']

    dynamic_approval_state_ids = fields.Many2many('innovix.dynamic.approval.state','innovix_dynamic_approval_picking_rel')
