from odoo import api, fields, models


class ProductCategory(models.Model):
    _inherit = 'product.category'

    formula_type = fields.Selection([('type_1', '(Thickness_mm × Width_mm × Length_mm× Density_mm) / 1000'), ('type_2', 'Length × M per Kg (Net Weight) (Density) / 1000'), ('ton_to_nos', 'Ton To Nos')], string="Formula")
    custom_uom = fields.Many2one('custom.uom', string="Custom UOM")