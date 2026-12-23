from odoo import models, fields, api, _


class ProductTemplate(models.Model):
    _inherit = "product.template"

    sale_uom_id = fields.Many2one('uom.uom', string='Sale UOM')
    show_form_description = fields.Boolean(string='Show Form Description',default=False)
