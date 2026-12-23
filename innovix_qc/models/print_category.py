from odoo import api, fields, models


class PrintCategory(models.Model):
    _name = "print.product.category"
    _description = "Printed Product Category"

    name = fields.Char('Name', required=True)
    category_ids = fields.Many2many('product.category', 'print_category_rel', 'print_categ_id', 'categ_id', string="Category (s)", domain = [('category_level', '=', 'level_3')])
