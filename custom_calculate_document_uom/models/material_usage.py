from odoo import models, fields, api, _
from odoo.addons.custom_calculate_document_uom.calculate_ground_qty import calculate_ground_qty


class MaterialUsageLine(models.Model):
    _inherit = "material.usage.line"

    base_uom_name = fields.Char('Base UOM', compute='_compute_base_uom', store=True)
    base_qty = fields.Float('Base Qty', compute='_compute_base_qty', digits='Product Unit of Measure', default=1,
                            store=True)
    ground_qty = fields.Char('Inventory Qty', store=True, compute='_compute_ground_qty')

    @api.depends('product_id', 'usage_qty', 'uom_id')
    def _compute_ground_qty(self):
        for rec in self:
            rec.ground_qty = calculate_ground_qty(rec, rec.product_id, rec.usage_qty, rec.uom_id)

    @api.depends('uom_id')
    def _compute_base_uom(self):
        for rec in self:
            rec.base_uom_name = rec.product_id.uom_id.display_name

    @api.depends('usage_qty', 'uom_id')
    def _compute_base_qty(self):
        for rec in self:
            amount = rec.uom_id._compute_quantity(rec.usage_qty, rec.product_id.uom_id, rounding_method='HALF-UP')
            rec.base_qty = amount
