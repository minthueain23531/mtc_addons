from odoo import models,fields,api

class MrpBomLine(models.Model):
    _inherit = 'mrp.bom.line'

    base_uom_name = fields.Char('Base UOM', compute='_compute_base_uom', store=True)
    base_qty = fields.Float('Base Qty', compute='_compute_base_qty', digits='Product Unit of Measure', default=1,
                            store=True)
    # ground_qty = fields.Float('Inventory Qty', store=True, compute='_compute_ground_qty', digits='Product Unit of Measure')
    #
    # @api.depends('product_id', 'product_qty')
    # def _compute_ground_qty(self):
    #     for rec in self:
    #         uoms = rec.product_id.product_tmpl_id.allow_uom_ids
    #         if uoms:
    #             if len(uoms) > 1:
    #                 uom = uoms[0]
    #                 rec.ground_qty = rec.product_qty * uom.ratio
    #             else:
    #                 rec.ground_qty = 0

    @api.depends('product_uom_id')
    def _compute_base_uom(self):
        for rec in self:
            rec.base_uom_name = rec.product_id.uom_id.display_name

    @api.depends('product_qty', 'product_uom_id')
    def _compute_base_qty(self):
        for rec in self:
            amount = rec.product_uom_id._compute_quantity(rec.product_qty, rec.product_id.uom_id, rounding_method='HALF-UP')
            rec.base_qty = amount
