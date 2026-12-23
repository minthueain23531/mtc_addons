from odoo import models, fields, api


class StockSaleReturnLine(models.Model):
    _inherit = 'stock.sale.return.line'

    allow_uom_ids = fields.Many2many('uom.uom', related='product_id.allow_uom_ids')
    uom_id = fields.Many2one('uom.uom', string='UOM', domain="[('category_id', '=', product_uom_category_id), ('id', 'in', allow_uom_ids)]")
