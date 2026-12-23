from odoo import models, fields, api, _


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    allow_uom_ids = fields.Many2many('uom.uom', related='product_id.allow_uom_ids')
    product_uom = fields.Many2one('uom.uom', string='Unit of Measure', domain="[('category_id', '=', product_uom_category_id), ('id', 'in', allow_uom_ids)]")
