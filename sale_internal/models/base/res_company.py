from odoo import api, fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    discount_sale_product_categ_id = fields.Many2one('product.category', string='Default Sale Discount Product Category')
    discount_purchase_product_categ_id = fields.Many2one('product.category', string='Default Purchase Discount Product Category')