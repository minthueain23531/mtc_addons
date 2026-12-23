from odoo import models, fields, api, _


class PurchaseRequisition(models.Model):
    _inherit = "purchase.requisition.line"

    allow_uom_ids = fields.Many2many('uom.uom', related='product_id.allow_uom_ids')
    product_uom_id = fields.Many2one(
        'uom.uom', 'Product Unit of Measure',
        compute='_compute_product_uom_id', store=True, readonly=False, precompute=True,
        domain="[('category_id', '=', product_uom_category_id), ('id', 'in', allow_uom_ids)]")