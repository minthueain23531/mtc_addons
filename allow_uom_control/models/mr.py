from odoo import models, fields, api, _


class MRLine(models.Model):
    _inherit = "material.requisition.items"

    allow_uom_ids = fields.Many2many('uom.uom', related='product_id.allow_uom_ids')
    product_uom = fields.Many2one('uom.uom', string='Unit of Measure',
                                  domain="[('category_id', '=', product_uom_category_id), ('id', 'in', allow_uom_ids)]")
    done_uom_id = fields.Many2one('uom.uom', string='Done Unit',
                                  domain="[('category_id', '=', product_uom_category_id), ('id', 'in', allow_uom_ids)]")
