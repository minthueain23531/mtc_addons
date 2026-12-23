from odoo import fields, models, api


class MrpBomLine(models.Model):
    _inherit = 'mrp.bom.line'

    allow_uom_ids = fields.Many2many('uom.uom', related='product_id.allow_uom_ids')
    product_uom_id = fields.Many2one('uom.uom', string='Unit of Measure',
                                  domain="[('category_id', '=', product_uom_category_id), ('id', 'in', allow_uom_ids)]")

class MrpBom(models.Model):
    _inherit = 'mrp.bom'

    allow_uom_ids = fields.Many2many('uom.uom', related='product_tmpl_id.allow_uom_ids')
    product_uom_id = fields.Many2one('uom.uom', string='Unit of Measure',
                                     domain="[('category_id', '=', product_uom_category_id), ('id', 'in', allow_uom_ids)]")