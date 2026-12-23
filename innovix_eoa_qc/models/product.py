from odoo import api, fields, models

class ProductTemplate(models.Model):
    _inherit = 'product.template'

    quality_check_step = fields.Integer(default=1)


class ProductProduct(models.Model):
    _inherit = 'product.product'

    quality_check_step = fields.Integer(default=1,related='product_tmpl_id.quality_check_step')

