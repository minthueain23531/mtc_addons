from odoo import api, fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    quality_check_step = fields.Integer(default=1)


class ProductProduct(models.Model):
    _inherit = 'product.product'

    quality_check_step = fields.Integer(default=1, related='product_tmpl_id.quality_check_step')


# class PrintCategory(models.Model):
#     _inherit = "print.product.category"
#
#     category_lines = fields.One2many('product.category', 'qc_categ_id', string="Print Lines")
#
#
# class ProductCategory(models.Model):
#     _inherit = 'product.category'
#
#     qc_categ_id = fields.Many2one('print.product.category', string="QC Category")
