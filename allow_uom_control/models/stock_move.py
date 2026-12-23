from odoo import models, fields, api, _


class StockMove(models.Model):
    _inherit = "stock.move"

    allow_uom_ids = fields.Many2many('uom.uom', related='product_id.allow_uom_ids')
    product_uom = fields.Many2one(
        'uom.uom', "UoM", required=True, domain="[('category_id', '=', product_uom_category_id), ('id', 'in', allow_uom_ids)]",
        compute="_compute_product_uom", store=True, readonly=False, precompute=True,
    )
