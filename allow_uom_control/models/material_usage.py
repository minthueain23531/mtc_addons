from odoo import fields, models, api


class MaterialUsageLine(models.Model):
    _inherit = 'material.usage.line'
    _description = 'Material Usage Line'

    allow_uom_ids = fields.Many2many('uom.uom', related='product_id.allow_uom_ids')
    uom_id = fields.Many2one('uom.uom', string='Unit of Measure',
                                  domain="[('category_id', '=', uom_category_id), ('id', 'in', allow_uom_ids)]")

