from odoo import models, fields, api, _


class ProductTemplate(models.Model):
    _inherit = "product.template"

    inventory_uom_id = fields.Many2one('uom.uom', string='Inventory UOM', required=True,
                                       domain="[('id', 'in', allow_uom_ids)]")
