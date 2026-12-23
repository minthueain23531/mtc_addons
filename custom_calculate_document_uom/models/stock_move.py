from odoo import api, fields, models, _
from odoo.addons.custom_calculate_document_uom.calculate_ground_qty import calculate_ground_qty


class StockMove(models.Model):
    _inherit = 'stock.move'

    base_uom_name = fields.Char('Base UOM', compute='_compute_base_uom', store=True)
    base_qty = fields.Float('Base Qty', compute='_compute_base_qty', digits='Product Unit of Measure', default=1,
                            store=True)
    ground_qty = fields.Char('Inventory Qty', store=True, compute='_compute_ground_qty')
    sale_qty = fields.Float(string="Sale Qty", digits='Product Unit of Measure')
    sale_uom_id = fields.Many2one('uom.uom', string="Sale UOM", related='product_id.sale_uom_id')

    @api.depends('product_id', 'quantity', 'product_uom')
    def _compute_ground_qty(self):
        for rec in self:
            rec.ground_qty = calculate_ground_qty(rec, rec.product_id, rec.quantity, rec.product_uom)
            # allowed = rec.product_id.product_tmpl_id.allow_uom_ids
            # if not allowed:
            #     rec.ground_qty = 0
            #     continue
            # base_uom = allowed[0]
            # if rec.product_uom == base_uom:
            #     target_uom = rec.product_id.uom_id
            # else:
            #     target_uom = base_uom
            #
            # rec.ground_qty = rec.product_uom._compute_quantity(
            #     rec.quantity,
            #     target_uom
            # )

    @api.depends('product_uom')
    def _compute_base_uom(self):
        for rec in self:
            rec.base_uom_name = rec.product_id.uom_id.display_name

    @api.depends('quantity', 'product_uom')
    def _compute_base_qty(self):
        for rec in self:
            amount = rec.product_uom._compute_quantity(rec.quantity, rec.product_id.uom_id, rounding_method='HALF-UP')
            rec.base_qty = amount
