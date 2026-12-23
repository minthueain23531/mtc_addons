from odoo import models, fields, api, _
from odoo.addons.custom_calculate_document_uom.calculate_ground_qty import calculate_ground_qty


class StockValuationLayer(models.Model):
    _inherit = "stock.valuation.layer"

    inventory_qty = fields.Float('Inventory Qty', store=True, compute='_compute_inventory_qty')
    inventory_uom = fields.Many2one('uom.uom', string='Inventory UOM', related='product_id.inventory_uom_id')

    @api.depends('product_id', 'quantity', 'uom_id')
    def _compute_inventory_qty(self):
        for rec in self:
            rec.inventory_qty = rec.uom_id._compute_quantity(rec.quantity, rec.product_id.inventory_uom_id, rounding_method='HALF-UP')