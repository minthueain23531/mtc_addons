from odoo import models, fields, api, _


class MILine(models.Model):
    _inherit = "material.inquiry.line"

    allow_uom_ids = fields.Many2many('uom.uom', related='product_id.allow_uom_ids')
    product_uom_id = fields.Many2one('uom.uom', string='Unit of Measure',
                                  domain="[('category_id', '=', product_uom_category_id), ('id', 'in', allow_uom_ids)]")
    # done_uom_id = fields.Many2one('uom.uom', string='Done Unit',
    #                               domain="[('category_id', '=', product_uom_category_id), ('id', 'in', allow_uom_ids)]")
